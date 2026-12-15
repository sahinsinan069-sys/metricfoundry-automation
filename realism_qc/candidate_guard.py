"""V4.7 candidate evidence contract. Diagnostic only; never publishes.
Native frame manifest and exact decoded final file must match. Human/editorial
and signed release policy remain separate, mandatory boundaries.
"""
import hashlib,json,math,re,subprocess,sys
from pathlib import Path

def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def hash_ok(v):return isinstance(v,str) and re.fullmatch(r'[0-9a-f]{64}',v) is not None
def finite(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)

def contract(m,probe,asr,geometry):
    errors=[]
    if not all(isinstance(x,dict) for x in (m,probe,asr,geometry)):return ['malformed evidence']
    v=[s for s in probe.get('streams',[]) if s.get('codec_type')=='video']
    a=[s for s in probe.get('streams',[]) if s.get('codec_type')=='audio']
    if len(v)!=1 or len(a)!=1:return ['one video and one audio stream required']
    v=v[0];a=a[0]
    if (v.get('width'),v.get('height'),v.get('codec_name'),v.get('pix_fmt'),v.get('avg_frame_rate'))!=(1080,1920,'h264','yuv420p','24/1'):errors.append('native format mismatch')
    if a.get('codec_name')!='aac' or str(a.get('sample_rate'))!='48000':errors.append('audio format mismatch')
    try:duration=float(probe['format']['duration']);count=int(v['nb_read_frames'])
    except (KeyError,ValueError,TypeError):return errors+['missing decoded duration or frame count']
    if not finite(duration) or not 20<=duration<=60 or abs(count/24-duration)>.12:errors.append('duration/count mismatch')
    frames=m.get('frames')
    if not isinstance(frames,list) or len(frames)!=count or any(not isinstance(r,dict) for r in frames):return errors+['incomplete original frame manifest']
    if [r.get('frame') for r in frames]!=list(range(1,count+1)):errors.append('nonconsecutive original frames')
    if any((r.get('width'),r.get('height'))!=(1080,1920) or not hash_ok(r.get('sha256')) or r.get('method')!='native_3d_render' for r in frames):errors.append('non-native or invalid frame evidence')
    if len({r.get('sha256') for r in frames})!=count:errors.append('reused identical render frames')
    if not hash_ok(m.get('model_sha256')) or m.get('model_sha256')!=geometry.get('output_model_sha256') or geometry.get('geometry_status')!='PASS' or geometry.get('fps')!=24:errors.append('geometry identity or status mismatch')
    shots=m.get('shots')
    if not isinstance(shots,list) or len(shots)<3 or any(not isinstance(x,dict) for x in shots):return errors+['insufficient shot diversity']
    if len({r.get('camera_id') for r in shots if isinstance(r.get('camera_id'),str) and r['camera_id']})<3:errors.append('fewer than three cameras')
    expected=1
    for shot in shots:
        start,end=shot.get('start_frame'),shot.get('end_frame')
        if type(start) is not int or type(end) is not int or start!=expected or end<start or end-start+1<24:
            errors.append('invalid shot coverage');break
        if end-start+1>count*.60:errors.append('one shot dominates')
        if any(r.get('camera_id')!=shot.get('camera_id') for r in frames[start-1:end]):errors.append('shot/frame camera mismatch')
        expected=end+1
    if expected!=count+1:errors.append('incomplete shot coverage')
    if not hash_ok(m.get('final_video_sha256')) or asr.get('video_sha256')!=m.get('final_video_sha256') or asr.get('status')!='PASSED':errors.append('ASR not bound to final MP4')
    if not finite(asr.get('word_error_rate')) or not 0<=asr['word_error_rate']<=.10:errors.append('ASR error threshold')
    if not finite(asr.get('max_caption_cps')) or not 0<asr['max_caption_cps']<=20:errors.append('caption readability threshold')
    return errors

def run(folder):
    p=Path(folder);m=json.loads((p/'frame-manifest.json').read_text());a=json.loads((p/'asr-report.json').read_text());g=json.loads((p/'geometry-report.json').read_text())
    v=p/'candidate.mp4';err=[]
    if digest(v)!=m.get('final_video_sha256'):err.append('actual MP4 hash mismatch')
    if digest(p/'model.blend')!=m.get('model_sha256'):err.append('actual model hash mismatch')
    for r in m.get('frames',[]):
        n=r.get('frame')
        if type(n) is not int or not 1<=n<=1440:err.append('invalid frame identity');break
        f=p/'frames'/f'frame_{n:04d}.png'
        if not f.is_file() or digest(f)!=r.get('sha256'):err.append('original frame missing or changed');break
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-show_format','-of','json',str(v)]))
    log=subprocess.run(['ffmpeg','-hide_banner','-xerror','-i',str(v),'-vf','blackdetect=d=0.25:pix_th=0.10,freezedetect=n=-60dB:d=0.25','-f','null','-'],capture_output=True,text=True)
    if log.returncode:err.append('full decode failed')
    if 'black_start:' in log.stderr or 'freeze_start:' in log.stderr:err.append('black or freeze interval')
    err+=contract(m,probe,a,g)
    return dict(technical_candidate='BLOCK' if err else 'PASS',findings=err,release='BLOCK',scope='no human visual or listening review, policy signature, platform authorization or upload')

if __name__=='__main__':
    result=run(sys.argv[1]);print(json.dumps(result,indent=2));sys.exit(1 if result['findings'] else 0)
