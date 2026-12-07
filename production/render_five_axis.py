import math, subprocess, json
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from kokoro_onnx import Kokoro
out=Path("output"); out.mkdir(exist_ok=True)
model=Kokoro("/tmp/kokoro.onnx","/tmp/voices.bin")
scenes=[
("FIVE AXES","How does a cutting tool reach around a complex metal part?"),
("LINEAR MOTION","Three linear axes move the tool along X, Y and Z."),
("ROTARY MOTION","Two rotary axes change the angle between the tool and workpiece."),
("COMPLEX SURFACES","Coordinated motion can machine curved surfaces with fewer setups."),
("METRICFOUNDRY","Discover the engineering behind everything.")]
parts=[]; ends=[]; cues=[]; total=0
for title, sentence in scenes:
    words=sentence.split()
    chunks=[words]
    for chunk in chunks:
        phrase=" ".join(chunk)
        audio,rate=model.create(phrase,voice="am_michael",speed=1.0,lang="en-us")
        audio=np.concatenate([audio,np.zeros(int(rate*.08),dtype=np.float32)])
        start=total; total+=len(audio)/rate
        # Keep sentence-level speech natural; distribute short caption phrases by word weight.
        groups=[chunk[i:i+5] for i in range(0,len(chunk),5)]
        cursor=start
        for group in groups:
            end=cursor+(total-start)*len(group)/len(chunk)
            cues.append((cursor,end," ".join(group)))
            cursor=end
        parts.append(audio)
    ends.append(total)
sf.write(out/"five-axis-cnc.wav",np.concatenate(parts),rate)
def stamp(t):
    ms=round(t*1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
(out/"five-axis-cnc.srt").write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
W,H=540,960
font="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
bold="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def F(n,b=False): return ImageFont.truetype(bold if b else font,n)
fonts={n:F(n,n in (26,32,38)) for n in (16,20,24,26,32,38)}
def center(d,y,s,n,fill):
    d.text((W/2,y),s,font=fonts[n],fill=fill,anchor="mt")
def wrap(d,s,n,width):
    lines=[]; line=""
    for w in s.split():
        trial=(line+" "+w).strip()
        if d.textlength(trial,font=fonts[n])>width and line: lines.append(line);line=w
        else: line=trial
    return lines+[line]
p=subprocess.Popen(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",str(out/"five-axis-cnc.wav"),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(out/"five-axis-cnc.mp4")],stdin=subprocess.PIPE)
cyan="#51dce9"; steel="#b9c7d2"; dark="#101c29"
for k in range(math.ceil(total*30)):
    t=k/30; idx=next((i for i,e in enumerate(ends) if t<e),len(ends)-1)
    im=Image.new("RGB",(W,H),dark); d=ImageDraw.Draw(im)
    for x in range(0,W,30): d.line((x,0,x,H),fill="#192b3b")
    for y in range(0,H,30): d.line((0,y,W,y),fill="#192b3b")
    center(d,40,"METRICFOUNDRY",26,cyan)
    center(d,100,"5-AXIS CNC MACHINING",32,"white")
    center(d,165,scenes[idx][0],24,cyan)
    def label(x,y,txt):
        d.text((x,y),txt,font=fonts[16],fill="white",anchor="mm")
    angle=0 if idx==1 else .65*math.sin(t*1.7)
    spin=t*1.4 if idx in (0,2,3,4) else 0
    def project(x,y,z):
        u=x*math.cos(spin)-y*math.sin(spin)
        v=x*math.sin(spin)+y*math.cos(spin)
        return (260+u*.85+v*.35,475+v*.38*math.cos(angle)-z*.9+u*math.sin(angle)*.45)
    d.rounded_rectangle((65,535,455,590),radius=10,fill="#42596b",outline=steel,width=3)
    d.arc((95,350,425,620),10,170,fill=cyan,width=5)
    for z in (0,20,40,60):
        pts=[project(105*math.cos(j*math.tau/64),105*math.sin(j*math.tau/64),z) for j in range(64)]
        d.polygon(pts,fill="#657f94" if z<60 else "#a9bdcb",outline=steel)
    for j in range(7):
        theta=j*math.tau/7
        pts=[project(r*math.cos(theta+q),r*math.sin(theta+q),70) for r,q in [(20,0),(100,.5),(100,.8),(20,.3)]]
        d.polygon(pts,fill="#d4e1e8",outline="#526779")
    tx=260+55*math.sin(t*2)
    ty=390+18*math.cos(t*2)
    d.rounded_rectangle((tx-28,225,tx+28,310),radius=6,fill="#71889b",outline=steel,width=3)
    d.rectangle((tx-10,310,tx+10,ty),fill=steel)
    for j in range(4):
        yy=ty-8-j*10
        d.line((tx-10,yy,tx+10,yy-8),fill="#42596b",width=3)
    if idx==1:
        for x,y,txt in [(95,325,"X"),(145,290,"Y"),(95,250,"Z")]:
            d.line((95,325,x,y),fill=cyan,width=4)
            label(x+12,y,txt)
        d.line((95,325,175,325),fill=cyan,width=4)
        label(185,325,"X")
    if idx==2:
        label(260,610,"TILT + ROTATION")
    if idx==3:
        for j in range(12):
            x=tx+((j*23+t*80)%80)-40
            y=ty+((j*13+t*55)%45)
            d.line((x,y,x+4,y-3),fill="#d9b477",width=2)
    center(d,635,"SCHEMATIC • NOT TO SCALE",16,steel)
    caption=next((s for a,b,s in cues if a<=t<b),"")
    d.rounded_rectangle((24,710,476,835),radius=12,fill="#08121c")
    for j,line in enumerate(wrap(d,caption,24,430)): center(d,725+j*28,line,24,"white")
    d.rectangle((25,905,515,910),fill="#34495b");d.rectangle((25,905,25+490*min(1,t/total),910),fill=cyan)
    center(d,695,"ENGINEERING BEHIND EVERYTHING",16,steel)
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait(): raise RuntimeError("FFmpeg failed")
meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"five-axis-cnc.mp4")]))
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
assert (v["width"],v["height"],v["codec_name"],a["codec_name"])==(1080,1920,"h264","aac")
assert abs(float(meta["format"]["duration"])-total)<.3
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"five-axis-cnc.mp4"),"-f","null","-"],check=True)
print("TECHNICAL QC PASS",total)
