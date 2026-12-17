"""Image similarity diagnostic, not a photorealism score or publication approval."""
import json,re,subprocess,hashlib
from pathlib import Path
p=Path("benchmark-output");ref=Path("input/working.png")
assert hashlib.sha256(ref.read_bytes()).hexdigest()=="4d5cc066243069bcad54623a0db02ed0fd86f406e02d7c86305980f4201b5cf7"
report=json.loads((p/"render-times.json").read_text())
assert len(report["profiles"])==3
for row in report["profiles"]:
    image=p/(row["id"]+".png")
    assert hashlib.sha256(image.read_bytes()).hexdigest()==row["image_sha256"]
    cmd=["ffmpeg","-hide_banner","-i",str(image),"-i",str(ref),"-filter_complex","[0:v]scale=1080:1920:flags=lanczos,format=yuv444p[a];[1:v]format=yuv444p[b];[a][b]ssim","-f","null","-"]
    res=subprocess.run(cmd,capture_output=True,text=True,check=True)
    m=re.search(r"All:([0-9.]+)",res.stderr)
    assert m
    row["ssim_vs_reference"]=float(m.group(1))
    row["estimated_runner_hours_25s_24fps"]=row["seconds"]*600/3600
    row["estimated_runner_hours_70s_24fps"]=row["seconds"]*1680/3600
    row["native1080"]=row["native_width"]==1080 and row["native_height"]==1920
    row["manual_review_required"]=True
report.update(scope="One still per profile; SSIM after resizing to reference dimensions. Not motion flicker, image realism, temporal stability or guaranteed render throughput.",reference_sha256=hashlib.sha256(ref.read_bytes()).hexdigest(),release="BLOCK")
(p/"benchmark.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
