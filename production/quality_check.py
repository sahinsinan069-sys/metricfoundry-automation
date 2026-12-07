import pathlib, subprocess, json, re
def run(args):
    return subprocess.run(args,check=True,capture_output=True,text=True)
videos=list(pathlib.Path("output").rglob("*.mp4"))
assert len(videos)==1, "Expected exactly one MP4"
p=str(videos[0])
meta=json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",p]).stdout)
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
duration=float(meta["format"]["duration"])
assert (v["width"],v["height"])==(1080,1920)
assert 15<=duration<=180
assert abs(float(v.get("duration",duration))-float(a.get("duration",duration)))<0.5
log=run(["ffmpeg","-hide_banner","-i",p,"-af","volumedetect,silencedetect=n=-45dB:d=2","-vf","blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-60dB:d=4","-f","null","-"]).stderr
mean=re.search(r"mean_volume: (-?[\d.]+) dB",log)
peak=re.search(r"max_volume: (-?[\d.]+) dB",log)
assert mean and peak,"Audio measurement missing"
report={"duration":duration,"mean_dbfs":float(mean[1]),"peak_dbfs":float(peak[1]),"black_intervals":re.findall(r"black_start:.*",log),"silence_intervals":re.findall(r"silence_duration: ([\d.]+)",log),"freeze_events":re.findall(r"freeze_start:.*",log)}
report["warnings"]=[]
if report["mean_dbfs"] < -30: report["warnings"].append("Low audio level")
if report["peak_dbfs"] >= -0.1: report["warnings"].append("Near full-scale peak")
if report["black_intervals"]: report["warnings"].append("Black intervals")
if report["freeze_events"]: report["warnings"].append("Potential static scenes")
if report["silence_intervals"]: report["warnings"].append("Extended silence")
report["requires_human_review"]=True
pathlib.Path("output/quality-report.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
assert report["mean_dbfs"] >= -40,"Audio effectively silent"
