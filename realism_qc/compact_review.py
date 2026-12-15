"""V4.8 compact evidence adapter. Never grants publication permission.
Raw frames verified in render jobs but not retained: this is a diagnostic,
not replayable release evidence. No external calls, credentials or upload.
"""
import hashlib,json,math,re
from collections import Counter
from pathlib import Path

def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ishash(x):return isinstance(x,str) and re.fullmatch(r'[0-9a-f]{64}',x) is not None
def numeric(x):return type(x) in (float,int) and math.isfinite(x)
def evaluate(manifest,final,probe,geometry,model_sha,actual_video_sha):
    errors=[]
    if not all(isinstance(x,dict) for x in (manifest,final,probe,geometry)):
        return dict(technical='BLOCK',release='BLOCK',findings=['malformed input'])
    plan=manifest.get('plan',{});rows=manifest.get('frames',[])
    if not isinstance(plan,dict) or not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):
        return dict(technical='BLOCK',release='BLOCK',findings=['invalid plan or frames'])
    n=plan.get('frame_count')
    if type(n) is not int or not 480<=n<=1440:
        return dict(technical='BLOCK',release='BLOCK',findings=['invalid planned frame count'])
    if len(rows)!=n or [r.get('frame') for r in rows]!=list(range(1,n+1)):errors.append('original frame coverage')
    if any(not ishash(r.get('sha256')) or r.get('method')!='native_3d_render' or (r.get('width'),r.get('height'))!=(1080,1920) or r.get('phase')!=1+(r.get('frame',0)-1)%72 for r in rows if type(r.get('frame')) is int):errors.append('native frame metadata')
    if any(type(r.get('frame')) is not int for r in rows):errors.append('invalid frame identity')
    if len({r.get('sha256') for r in rows if ishash(r.get('sha256'))})!=n:errors.append('duplicate or invalid frame hashes')
    if not ishash(model_sha) or manifest.get('model_sha256')!=model_sha or geometry.get('geometry_status')!='PASS' or geometry.get('frames')!=72 or geometry.get('fps')!=24 or geometry.get('intersection_pairs')!=0:errors.append('geometry evidence')
    if not numeric(geometry.get('max_endpoint_error')) or not 0<=geometry['max_endpoint_error']<=1e-5:errors.append('alignment')
    if not ishash(actual_video_sha) or final.get('video_sha256')!=actual_video_sha or manifest.get('final_video_sha256')!=actual_video_sha:errors.append('final video identity')
    shots=plan.get('shots',[]);expected=1;coverage=Counter()
    if not isinstance(shots,list) or any(not isinstance(x,dict) for x in shots):shots=[]
    for s in shots:
        start,end,c=s.get('start_frame'),s.get('end_frame'),s.get('camera_id')
        if type(start) is not int or type(end) is not int or start!=expected or not start+23<=end<=n or c not in ('overview','crank_detail','piston_detail'):
            errors.append('shot coverage');break
        coverage[c]+=end-start+1
        if any(r.get('camera_id')!=c for r in rows[start-1:end]):errors.append('camera mismatch')
        expected=end+1
    if expected!=n+1 or len(coverage)!=3 or max(coverage.values(),default=n)>.60*n:errors.append('camera diversity')
    checks=manifest.get('sampled_segment_ssim',[]);chunks=plan.get('chunks',[])
    if not isinstance(chunks,list) or not chunks or any(not isinstance(c,dict) for c in chunks):chunks=[]
    if not isinstance(checks,list) or any(not isinstance(c,dict) for c in checks):checks=[]
    wanted=[];next_frame=1
    for i,c in enumerate(chunks):
        a,b=c.get('start'),c.get('end')
        if c.get('index')!=i or type(a) is not int or type(b) is not int or a!=next_frame or not a<=b<=min(n,a+35):
            errors.append('segment coverage');break
        wanted.extend([a,b]);next_frame=b+1
    if next_frame!=n+1 or [c.get('frame') for c in checks]!=wanted or any(not numeric(c.get('ssim')) or not .95<=c['ssim']<=1 for c in checks):errors.append('segment compression evidence')
    streams=probe.get('streams',[])
    if not isinstance(streams,list) or any(not isinstance(s,dict) for s in streams):streams=[]
    v=[s for s in streams if s.get('codec_type')=='video'];a=[s for s in streams if s.get('codec_type')=='audio']
    if len(v)!=1 or len(a)!=1:errors.append('stream count')
    else:
        s=v[0]
        if (s.get('width'),s.get('height'),s.get('avg_frame_rate'),s.get('codec_name'),s.get('pix_fmt'),str(s.get('nb_read_frames')))!=(1080,1920,'24/1','h264','yuv420p',str(n)):errors.append('actual video format')
        if a[0].get('codec_name')!='aac' or str(a[0].get('sample_rate'))!='48000':errors.append('actual audio format')
    try:
        d=float(probe['format']['duration'])
        if not numeric(d) or abs(d-n/24)>.15:errors.append('duration')
    except (KeyError,TypeError,ValueError):errors.append('duration missing')
    terms=final.get('critical_terms')
    if final.get('technical_diagnostic')!='PASS' or final.get('findings')!=[] or not numeric(final.get('word_error_rate')) or not 0<=final['word_error_rate']<=.10 or not isinstance(terms,dict) or any(terms.get(k) is not True for k in ('shaft','piston','crank','rod','cylinder','combustion')):errors.append('final speech or technical audit')
    if manifest.get('raw_frames_retained') is not False:errors.append('unexpected retention declaration')
    return dict(technical='BLOCK' if errors else 'PASS',release='BLOCK',findings=sorted(set(errors)),frame_count=n,camera_frame_counts=dict(coverage),release_blockers=['original native frames not retained for independent replay','human visual and listening review missing','signed source and platform release evidence missing','platform-specific approval missing'],scope='compact diagnostic only; final bytes and supplied model checked, raw frame evidence not independently replayed')

def main(folder,model,geometry):
    p=Path(folder);v=p/'candidate.mp4'
    r=evaluate(json.loads((p/'frame-manifest.json').read_text()),json.loads((p/'final-audit.json').read_text()),json.loads((p/'probe.json').read_text()),json.loads(Path(geometry).read_text()),digest(model),digest(v))
    print(json.dumps(r,indent=2));return r
if __name__=='__main__':
    import sys
    r=main(*sys.argv[1:]);sys.exit(1 if r['technical']!='PASS' else 0)
