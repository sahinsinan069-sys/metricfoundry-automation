import pathlib, subprocess, json, re, os, math
def run(args):
    return subprocess.run(args,check=True,capture_output=True,text=True)
videos=list(pathlib.Path("output").rglob("*.mp4"))
assert len(videos)==1, "Expected exactly one MP4"
p=str(videos[0])
meta=json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",p]).stdout)
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
duration=float(meta["format"]["duration"])
fmt=os.environ.get("VIDEO_FORMAT","short")
assert fmt in ("short","long"), "Unknown format"
size=(1080,1920) if fmt=="short" else (1920,1080)
lo,hi=(15,180) if fmt=="short" else (480,720)
assert (v["width"],v["height"])==size, "Wrong format dimensions"
assert math.isfinite(duration) and lo<=duration<=hi, "Duration outside format range"
assert abs(float(v.get("duration",duration))-float(a.get("duration",duration)))<0.5
log=run(["ffmpeg","-hide_banner","-i",p,"-af","volumedetect,silencedetect=n=-45dB:d=2","-vf","blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-60dB:d=4","-f","null","-"]).stderr
mean=re.search(r"mean_volume: (-?[\d.]+) dB",log)
peak=re.search(r"max_volume: (-?[\d.]+) dB",log)
assert mean and peak,"Audio measurement missing"
report={"format":fmt,"width":v["width"],"height":v["height"],"duration":duration,"mean_dbfs":float(mean[1]),"peak_dbfs":float(peak[1]),"black_intervals":re.findall(r"black_start:.*",log),"silence_intervals":re.findall(r"silence_duration: ([\d.]+)",log),"freeze_events":re.findall(r"freeze_start:.*",log)}
report["warnings"]=[]
if report["mean_dbfs"] < -30: report["warnings"].append("Low audio level")
if report["peak_dbfs"] >= -0.1: report["warnings"].append("Near full-scale peak")
if report["black_intervals"]: report["warnings"].append("Black intervals")
if report["freeze_events"]: report["warnings"].append("Potential static scenes")
if report["silence_intervals"]: report["warnings"].append("Extended silence")
# Validate subtitle timing independently of the renderer.
subs=list(pathlib.Path("output").rglob("*.srt"))
if len(subs)!=1:
    report["warnings"].append("Missing or ambiguous subtitle file")
else:
    def seconds(t):
        h,m,s=t.replace(",",".").split(":")
        return int(h)*3600+int(m)*60+float(s)
    pairs=re.findall(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})",subs[0].read_text(encoding="utf-8-sig"))
    last=0
    for start,end in pairs:
        a,b=seconds(start),seconds(end)
        if a<last-0.05 or b<=a or b>duration+0.5:
            report["warnings"].append("Invalid subtitle timing")
            break
        last=b
    if not pairs or last<duration*0.75:
        report["warnings"].append("Insufficient subtitle coverage")
    report["subtitle_cues"]=len(pairs)
    from whisper_script_match import parse_srt, subtitle_findings, DEFAULTS
    findings=subtitle_findings(parse_srt(subs[0].read_text(encoding="utf-8-sig")),duration,DEFAULTS)
    report["subtitle_readability_findings"]=findings
    report["warnings"].extend(f["code"]+": "+f["message"] for f in findings if f["severity"] in ("MAJOR","CRITICAL"))
report["requires_human_review"]=True
report["semantic_review_performed"]=False
report["automatic_technical_pass"]=not report["warnings"]
pathlib.Path("output/quality-report.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
assert report["mean_dbfs"] >= -40,"Audio effectively silent"

# V4 quality-engine compatibility report; technical evidence only.
import hashlib
with open(p, "rb") as video_stream:
    video_sha256 = hashlib.file_digest(video_stream, "sha256").hexdigest()
pathlib.Path("output/technical_report.json").write_text(json.dumps({
    "passed": report["automatic_technical_pass"],
    "video_sha256": video_sha256,
    "checks": report
}, indent=2))
