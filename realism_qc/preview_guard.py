"""Independent preview checks. Never publishes, never labels a prototype production-ready."""
import json, math, hashlib, subprocess
from pathlib import Path
def finite(x): return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)
def geometry_audit(data, expected_frames=72):
    if not isinstance(data,dict) or not isinstance(data.get("frames"),list):
        return ["missing evaluated frame records"]
    rows=data["frames"]
    if len(rows)!=expected_frames or any(not isinstance(x,dict) for x in rows):
        return ["incomplete frame records"]
    if [x.get("frame") for x in rows]!=list(range(1,expected_frames+1)):
        return ["nonconsecutive frames"]
    findings=[]
    for x in rows:
        e,c,f=(x.get(k) for k in ("endpoint_error","ring_radial_clearance","floor_clearance"))
        if not all(finite(v) for v in (e,c,f)) or e<0 or e>1e-5 or c<=0 or f<=0:
            findings.append("invalid alignment or clearance at frame "+str(x["frame"]))
    return findings
def media_audit(probe,expected_frames=72):
    rows=probe.get("streams",[])
    video=[s for s in rows if s.get("codec_type")=="video"]
    if len(video)!=1:return ["exactly one video stream required"]
    v=video[0];findings=[]
    if (v.get("width"),v.get("height"))!=(360,640):findings.append("unexpected preview size")
    if v.get("codec_name")!="h264":findings.append("unexpected video codec")
    if v.get("pix_fmt")!="yuv420p":findings.append("unexpected pixel format")
    if v.get("avg_frame_rate")!="12/1":findings.append("unexpected frame rate")
    if str(v.get("nb_read_frames"))!=str(expected_frames):findings.append("incorrect decoded frame count")
    try:
        d=float(v["duration"])
        if not math.isfinite(d) or abs(d-expected_frames/12)>.1:findings.append("unexpected duration")
    except (KeyError,ValueError,TypeError):findings.append("invalid duration")
    if any(s.get("codec_type")=="audio" for s in rows):findings.append("silent preview unexpectedly contains audio")
    return findings
def run(folder):
    p=Path(folder);v=p/"crank-slider-preview.mp4"
    geom=json.loads((p/"evaluated_geometry.json").read_text())
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-of","json",str(v)]))
    findings=geometry_audit(geom)+media_audit(probe)
    log=subprocess.run(["ffmpeg","-hide_banner","-xerror","-i",str(v),"-vf","blackdetect=d=0.25:pix_th=0.10","-f","null","-"],capture_output=True,text=True)
    if log.returncode:findings.append("full decode failure")
    if "black_start:" in log.stderr:findings.append("black interval")
    result={"video_sha256":hashlib.sha256(v.read_bytes()).hexdigest(),"technical_preview_status":"PASS" if not findings else "BLOCK","findings":findings,"scope":"file, decoded frames, reported keyed endpoints and nominal clearances; not comprehensive collision checking, physical simulation, authenticity or human visual review","release_decision":"BLOCK","release_reasons":["silent low-resolution prototype","human visual and mechanical review required","no publication approval"]}
    return result
if __name__=="__main__":
    import sys
    print(json.dumps(run(sys.argv[1]),indent=2))
