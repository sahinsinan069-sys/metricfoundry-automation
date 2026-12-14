"""Render a local 2D educational prototype. No provider charges or publication."""
import math, subprocess, wave, json, shutil, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .quality import inspect_video, release_gate
from .control import file_hash
from .production_bridge import require_local_render
LINES=[
 ("Two gears can change speed.", "WHY GEARS CHANGE SPEED"),
 ("A small driving gear turns a larger gear more slowly.", "SMALL DRIVER, LARGE OUTPUT"),
 ("With a two-to-one tooth ratio, the output makes one turn for every two input turns.", "2 : 1  GEAR RATIO"),
 ("In an ideal system, lower speed means higher output torque. Real gears also lose some energy.", "SPEED DOWN, TORQUE UP"),
]
def checked(args):
    return subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=180)
def stamp(s):
    ms=round(s*1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
def gear(draw,x,y,r,teeth,angle,color):
    points=[]
    for i in range(teeth*4):
        a=angle+i*2*math.pi/(teeth*4)
        rr=r*(1.08 if i%4 in (1,2) else .92)
        points.append((x+rr*math.cos(a),y+rr*math.sin(a)))
    draw.polygon(points,fill=color,outline="#e3f2ff",width=2)
    draw.ellipse((x-r*.25,y-r*.25,x+r*.25,y+r*.25),fill="#102433",outline="#d0eaff",width=3)
def render(out):
    require_local_render()
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    tts=shutil.which("espeak-ng") or shutil.which("espeak")
    if not tts: raise RuntimeError("eSpeak not installed")
    fps=24; width,height=540,960
    wav=out/"narration.wav"; cues=[]; chunks=[]; elapsed=0; params=None
    for i,(line,headline) in enumerate(LINES):
        tmp=out/f"line{i}.wav"
        checked([tts,"-v","en-us","-s","145","-w",str(tmp),line])
        with wave.open(str(tmp),"rb") as f:
            p=f.getparams()
            if params is None: params=p
            if p[:3]!=params[:3]: raise RuntimeError("inconsistent speech format")
            data=f.readframes(f.getnframes())
            secs=f.getnframes()/f.getframerate()
        tmp.unlink()
        pad=round(.25*p.framerate);frames=math.ceil((secs+.25)*fps)
        target=round(frames/fps*p.framerate)
        chunks.append(data+b"\x00"*(max(0,target-round(secs*p.framerate))*p.sampwidth*p.nchannels))
        cues.append((elapsed,elapsed+frames/fps,line,headline));elapsed+=frames/fps
    with wave.open(str(wav),"wb") as f:
        f.setparams(params);f.writeframes(b"".join(chunks))
    srt=out/"pilot.srt"
    srt.write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{line}" for i,(a,b,line,_) in enumerate(cues))+"\n")
    font="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    regular="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    f1=ImageFont.truetype(font,28); f2=ImageFont.truetype(regular,23); f3=ImageFont.truetype(font,18)
    video=out/"pilot.mp4"
    p=subprocess.Popen(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}","-r",str(fps),"-i","-","-i",str(wav),"-vf","scale=1080:1920:flags=lanczos","-af","volume=-3dB","-c:v","libx264","-preset","fast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart","-shortest",str(video)],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        for i in range(round(elapsed*fps)):
            t=i/fps
            beat=next((j for j,c in enumerate(cues) if c[0]<=t<c[1]),len(cues)-1)
            _,_,line,heading=cues[beat]
            im=Image.new("RGB",(width,height),"#102433");d=ImageDraw.Draw(im)
            d.text((36,75),"METRICFOUNDRY / SCHEMATIC",font=f3,fill="#8ed8ed")
            d.text((270,172),heading,font=f1,fill="white",anchor="mm")
            angle=t*2.4
            gear(d,132,420,70,12,angle,"#f6b94f")
            gear(d,342,420,140,24,-angle/2+math.pi/24,"#3f9fc2")
            d.text((132,600),"12 teeth",font=f3,fill="#f6b94f",anchor="mm")
            d.text((342,600),"24 teeth",font=f3,fill="#8ed8ed",anchor="mm")
            words=line.split();rows=[];buf=""
            for w in words:
                cand=(buf+" "+w).strip()
                if d.textlength(cand,font=f2)>440 and buf: rows.append(buf);buf=w
                else: buf=cand
            if buf:rows.append(buf)
            for j,row in enumerate(rows):d.text((270,690+j*33),row,font=f2,fill="white",anchor="mm")
            d.rectangle((38,850,502,856),fill="#36505e")
            d.rectangle((38,850,38+464*t/elapsed,856),fill="#f6b94f")
            p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait(timeout=180)!=0: raise RuntimeError("render failed")
    except BaseException:
        p.kill();p.wait();raise
    report=inspect_video(video,srt)
    report.update({"sha256":file_hash(video),"release_state":release_gate(report,None),
                   "format":"2D original schematic prototype","narration":"synthetic eSpeak; not natural voice",
                   "cost":{"external_provider_cents":0,"compute_cost":None},
                   "semantic_review_performed":False})
    (out/"quality.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    return report
if __name__=="__main__":
    render(sys.argv[1] if len(sys.argv)>1 else "studio-output")
