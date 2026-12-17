"""Bounded segment encoder with all-frame fidelity and diagnostic retention.
Run after native render validation, before discarding source PNGs. No publish.
The 6 MB limit and .95 SSIM are retained from V4.8; a profile that does
not satisfy both is rejected, not silently downscaled.
"""
import argparse,hashlib,json,re,subprocess,shutil
from pathlib import Path

PROFILES=[
    ('crf18_capped',['-crf','18','-maxrate','16M','-bufsize','24M']),
    ('crf16_slow',['-preset','slow','-crf','16']),
    ('crf14_slow',['-preset','slow','-crf','14']),
    ('crf12_uncapped',['-crf','12']),
    ('crf8_uncapped',['-crf','8']),
    ('lossless420',['-crf','0']),
]
MIN_SSIM=.95
MAX_BYTES=6_000_000

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def command(args):
    return subprocess.run(args,check=True,capture_output=True,text=True)

def encode(folder,start,end,out,profiles=PROFILES):
    src=Path(folder).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    if not 1<=start<=end<=1440 or end-start+1>36:raise ValueError('invalid bounded frame range')
    n=end-start+1
    originals=[src/f'frame_{i:04d}.png' for i in range(start,end+1)]
    if any(not f.is_file() for f in originals):raise ValueError('missing original frames')
    hashes=[sha(f) for f in originals]
    if len(set(hashes))!=n:raise ValueError('identical original frame bytes')
    for f in originals:
        s=json.loads(command(['ffprobe','-v','error','-show_streams','-of','json',str(f)]).stdout)['streams'][0]
        if (s['width'],s['height'])!=(1080,1920):raise ValueError('not native dimensions')
    report={'start':start,'end':end,'source_sha256':hashes,'attempts':[],'status':'BLOCK','release':'BLOCK'}
    accepted=out/'clip.mp4';accepted.unlink(missing_ok=True)
    trial=out/'trial.mp4'
    worst=None
    for name,opts in profiles:
        trial.unlink(missing_ok=True)
        row={'profile':name,'status':'BLOCK'}
        try:
            command(['ffmpeg','-v','error','-y','-framerate','24','-start_number',str(start),'-i',str(src/'frame_%04d.png'),'-frames:v',str(n),'-c:v','libx264','-preset','fast','-g','24','-pix_fmt','yuv420p',*opts,str(trial)])
            row['bytes']=trial.stat().st_size
            probe=json.loads(command(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(trial)]).stdout)
            v=probe['streams'][0]
            if (v['width'],v['height'],v['avg_frame_rate'],v['pix_fmt'],v['codec_name'],int(v['nb_read_frames']))!=(1080,1920,'24/1','yuv420p','h264',n):raise ValueError('encoded format mismatch')
            dec=out/'decoded';dec.mkdir(exist_ok=True)
            command(['ffmpeg','-v','error','-y','-xerror','-i',str(trial),'-frames:v',str(n),str(dec/'frame_%04d.png')])
            if len(list(dec.glob('frame_*.png')))!=n:raise ValueError('decoded count mismatch')
            scores=[]
            for i,f in enumerate(originals,1):
                r=command(['ffmpeg','-hide_banner','-i',str(f),'-i',str(dec/f'frame_{i:04d}.png'),'-lavfi','ssim','-f','null','-'])
                m=re.search(r'All:([0-9.]+)',r.stderr)
                if not m:raise ValueError('SSIM absent')
                scores.append({'frame':start+i-1,'ssim':float(m.group(1))})
            row['scores']=scores;row['minimum_ssim']=min(x['ssim'] for x in scores)
            bad=min(scores,key=lambda x:x['ssim'])
            if worst is None or bad['ssim']<worst['ssim']:
                worst=bad.copy()
                shutil.copy2(originals[bad['frame']-start],out/'worst-original.png')
                shutil.copy2(dec/f"frame_{bad['frame']-start+1:04d}.png",out/'worst-decoded.png')
            shutil.rmtree(dec)
            if row['minimum_ssim']>=MIN_SSIM and row['bytes']<=MAX_BYTES:
                row['status']='PASS';trial.rename(accepted);report.update(status='PASS',chosen_profile=name,clip_sha256=sha(accepted))
            else:row['reason']='SSIM or byte limit failed'
        except (subprocess.CalledProcessError,ValueError,KeyError,IndexError,OSError) as e:
            row['reason']=str(e)[:500]
            if (out/'decoded').exists():shutil.rmtree(out/'decoded')
        report['attempts'].append(row)
        trial.unlink(missing_ok=True)
        (out/'encoding-audit.json').write_text(json.dumps(report,indent=2))
        if report['status']=='PASS':break
    # Keep a bounded diagnostic even after failure; original source folder is
    # intentionally untouched. The caller must decide archival policy.
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('frames');p.add_argument('start',type=int);p.add_argument('end',type=int);p.add_argument('output')
    a=p.parse_args();r=encode(a.frames,a.start,a.end,a.output);print(json.dumps(r,indent=2));raise SystemExit(0 if r['status']=='PASS' else 1)
