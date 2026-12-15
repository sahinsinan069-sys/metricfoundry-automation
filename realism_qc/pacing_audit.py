"""Diagnostic pacing gate for actual completed authentic-footage MP4s.
No upload. Scene detector flags candidates, not semantic proof of edits.
"""
import argparse,json,re,subprocess
from pathlib import Path

def run(args):
    return subprocess.run(args,check=True,capture_output=True,text=True).stderr

def audit(video,plan):
    p=json.loads(Path(plan).read_text())
    q=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-of','json',str(video)]))
    duration=float(q['format']['duration'])
    changes=run(['ffmpeg','-hide_banner','-i',str(video),'-an','-vf',"scale=270:480,select='gt(scene,0.30)',showinfo",'-f','null','-'])
    raw=[float(x) for x in re.findall(r'pts_time:([0-9.]+)',changes)]
    cuts=[]
    for x in raw:
        if not cuts or x-cuts[-1]>.20:cuts.append(x)
    # Collapse adjacent detector hits; fades and large motion can trigger false positives.
    intervals=[b-a for a,b in zip([0]+cuts,cuts+[duration])]
    audio=run(['ffmpeg','-hide_banner','-i',str(video),'-vn','-af','silencedetect=n=-40dB:d=0.12','-f','null','-'])
    pairs=[]
    start=None
    for line in audio.splitlines():
        m=re.search(r'silence_start: ([0-9.]+)',line)
        if m:start=float(m.group(1))
        m=re.search(r'silence_end: ([0-9.]+)',line)
        if m and start is not None:
            pairs.append((start,float(m.group(1))));start=None
    if start is not None:pairs.append((start,duration))
    tail=max((b-a for a,b in pairs if abs(b-duration)<=.15),default=0)
    scenes=p['scenes']; planned=[x['frame_count']/24 for x in scenes]
    findings=[]
    if min(planned)<5.5:findings.append('planned scene shorter than 5.5 seconds')
    if min(intervals)<3:findings.append('detected visual change less than 3 seconds from adjacent change or boundary; review')
    if tail<.65:findings.append('measured final silence below 0.65 seconds')
    if scenes[-1]['source_start']<211:findings.append('finished-part closing source interval absent')
    if not 25<=duration<=40:findings.append('outside selected story-duration range')
    return dict(duration_seconds=duration,planned_scene_seconds=planned,raw_scene_change_candidates=raw,grouped_change_candidates=cuts,detected_intervals_seconds=intervals,measured_tail_silence=tail,findings=findings,diagnostic='BLOCK' if findings else 'PASS',scope='NICER editorial pacing profile; scene detection is an alert, not full visual/semantic review; -40dB silence threshold',release='BLOCK')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('plan');p.add_argument('output');a=p.parse_args()
    r=audit(a.video,a.plan);Path(a.output).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
