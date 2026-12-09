"""Technical diagnostics are not semantic or copyright clearance."""
import json, math, re, subprocess
from pathlib import Path
def run(args):
    return subprocess.run(args,check=True,capture_output=True,text=True,timeout=180)
def inspect_video(path):
    path=str(Path(path))
    meta=json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",path]).stdout)
    v=next((s for s in meta["streams"] if s["codec_type"]=="video"),{})
    a=next((s for s in meta["streams"] if s["codec_type"]=="audio"),{})
    duration=float(meta["format"]["duration"])
    log=run(["ffmpeg","-nostdin","-hide_banner","-i",path,"-vf","blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-60dB:d=4","-af","volumedetect,silencedetect=n=-45dB:d=2","-f","null","-"]).stderr
    mean=re.search(r"mean_volume: (-?[\d.]+) dB",log)
    peak=re.search(r"max_volume: (-?[\d.]+) dB",log)
    checks={"1080p":(v.get("width"),v.get("height"))==(1080,1920),
            "codec":v.get("codec_name")=="h264" and a.get("codec_name")=="aac",
            "duration":math.isfinite(duration) and 15<=duration<=600,
            "sync_duration":abs(float(v.get("duration",duration))-float(a.get("duration",duration)))<.5,
            "black":not bool(re.search(r"black_start:",log)),
            "freeze":not bool(re.search(r"freeze_start:",log)),
            "silence":not bool(re.search(r"silence_start:",log)),
            "mean":bool(mean and -30<=float(mean[1])<=-12),
            "peak":bool(peak and float(peak[1])<=-1)}
    return {"checks":checks,"technical_pass":all(checks.values()),"duration":duration,
            "mean_dbfs":float(mean[1]) if mean else None,"peak_dbfs":float(peak[1]) if peak else None,
            "semantic_review":None}
def release_gate(technical,review):
    if technical.get("technical_pass") is not True: return "blocked_technical"
    if not review or any(review.get(k) is not True for k in ("facts","rights","originality","policy","caption_accuracy","visual_audio","ai_disclosure")):
        return "human_review_required"
    for k in ("technical","story","originality_score","publication"):
        x=review.get(k)
        if isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x) or not 85<=x<=100:
            return "blocked_score"
    if not review.get("review_receipt"): return "human_review_required"
    return "eligible_for_creator_approval"
