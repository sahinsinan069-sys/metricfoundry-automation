import math, subprocess, json
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from kokoro_onnx import Kokoro
out=Path("output"); out.mkdir(exist_ok=True)
model=Kokoro("/tmp/kokoro.onnx","/tmp/voices.bin")
scenes=[
("LANDING LOAD","How do aircraft tires handle the sudden loads of landing?"),
("REINFORCEMENT","Layers of reinforcing cords help the tire carry heavy loads."),
("PRESSURE","High inflation pressure supports the aircraft weight through the contact patch."),
("TOUCHDOWN","At touchdown the wheel spins up rapidly, generating heat and wear."),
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
sf.write(out/"aircraft-tires.wav",np.concatenate(parts),rate)
def stamp(t):
    ms=round(t*1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
(out/"aircraft-tires.srt").write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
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
p=subprocess.Popen(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",str(out/"aircraft-tires.wav"),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(out/"aircraft-tires.mp4")],stdin=subprocess.PIPE)
cyan="#51dce9"; steel="#b9c7d2"; dark="#101c29"
for k in range(math.ceil(total*30)):
    t=k/30; idx=next((i for i,e in enumerate(ends) if t<e),len(ends)-1)
    im=Image.new("RGB",(W,H),dark); d=ImageDraw.Draw(im)
    for x in range(0,W,30): d.line((x,0,x,H),fill="#192b3b")
    for y in range(0,H,30): d.line((0,y,W,y),fill="#192b3b")
    center(d,40,"METRICFOUNDRY",26,cyan)
    center(d,100,"AIRCRAFT TIRES",32,"white")
    center(d,165,scenes[idx][0],24,cyan)
    def label(x,y,txt):
        d.text((x,y),txt,font=fonts[16],fill="white",anchor="mm")
    cy=420; cx=270; radius=150
    d.rectangle((35,570,505,605),fill="#53616b")
    d.line((35,570,505,570),fill=steel,width=3)
    d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill="#25313b",outline=steel,width=4)
    d.ellipse((cx-92,cy-92,cx+92,cy+92),fill="#71889b",outline=steel,width=4)
    d.ellipse((cx-42,cy-42,cx+42,cy+42),fill=dark,outline=steel,width=3)
    for j in range(12):
        a=j*math.tau/12+t*(4 if idx==3 else .7)
        d.line((cx+50*math.cos(a),cy+50*math.sin(a),cx+85*math.cos(a),cy+85*math.sin(a)),fill=steel,width=5)
    if idx==1:
        for rad in (112,124,136):
            d.arc((cx-rad,cy-rad,cx+rad,cy+rad),205,335,fill=cyan,width=4)
        label(270,235,"REINFORCING CORDS")
    if idx==2:
        for j in range(8):
            a=j*math.tau/8
            d.line((cx+98*math.cos(a),cy+98*math.sin(a),cx+140*math.cos(a),cy+140*math.sin(a)),fill=cyan,width=4)
        label(270,610,"CONTACT PATCH")
    if idx==0:
        d.line((270,190,270,265),fill=cyan,width=7)
        d.polygon([(255,250),(285,250),(270,270)],fill=cyan)
        label(270,180,"LOAD")
    if idx==3:
        d.arc((90,240,450,600),200,320,fill=cyan,width=5)
        label(270,610,"RAPID SPIN-UP")
    center(d,635,"SCHEMATIC • NOT TO SCALE",16,steel)
    caption=next((s for a,b,s in cues if a<=t<b),"")
    d.rounded_rectangle((24,710,476,835),radius=12,fill="#08121c")
    for j,line in enumerate(wrap(d,caption,24,430)): center(d,725+j*28,line,24,"white")
    d.rectangle((25,905,515,910),fill="#34495b");d.rectangle((25,905,25+490*min(1,t/total),910),fill=cyan)
    center(d,695,"ENGINEERING BEHIND EVERYTHING",16,steel)
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait(): raise RuntimeError("FFmpeg failed")
meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"aircraft-tires.mp4")]))
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
assert (v["width"],v["height"],v["codec_name"],a["codec_name"])==(1080,1920,"h264","aac")
assert abs(float(meta["format"]["duration"])-total)<.3
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"aircraft-tires.mp4"),"-f","null","-"],check=True)
print("TECHNICAL QC PASS",total)
