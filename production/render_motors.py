import math, subprocess, json
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from kokoro_onnx import Kokoro
out=Path("output"); out.mkdir(exist_ok=True)
model=Kokoro("/tmp/kokoro.onnx","/tmp/voices.bin")
scenes=[
("ELECTRICITY TO MOTION","An electric motor converts electrical energy into mechanical motion through electromagnetic forces."),
("STATOR","In a three phase motor, alternating currents in stator windings create a rotating magnetic field."),
("ROTOR","In a permanent magnet motor, the rotor magnets interact with that rotating field."),
("TORQUE","The interaction produces torque, turning the shaft and driving a mechanical load."),
("SPEED CONTROL","An electronic inverter controls the frequency and current supplied to the motor."),
("ENERGY LOSSES","Electrical resistance, magnetic losses and friction generate heat that must be managed."),
("METRICFOUNDRY","MetricFoundry. Engineering behind everything.")]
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
sf.write(out/"motors.wav",np.concatenate(parts),rate)
def stamp(t):
    ms=round(t*1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
(out/"motors.srt").write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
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
p=subprocess.Popen(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",str(out/"motors.wav"),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(out/"motors.mp4")],stdin=subprocess.PIPE)
cyan="#51dce9"; steel="#b9c7d2"; dark="#101c29"
for k in range(math.ceil(total*30)):
    t=k/30; idx=next((i for i,e in enumerate(ends) if t<e),len(ends)-1)
    im=Image.new("RGB",(W,H),dark); d=ImageDraw.Draw(im)
    for x in range(0,W,30): d.line((x,0,x,H),fill="#192b3b")
    for y in range(0,H,30): d.line((0,y,W,y),fill="#192b3b")
    center(d,40,"METRICFOUNDRY",26,cyan)
    center(d,100,"HOW MOTORS WORK",32,"white")
    center(d,165,scenes[idx][0],24,cyan)
    def label(x,y,txt):
        d.text((x,y),txt,font=fonts[16],fill="white",anchor="mm")
    cx,cy=250,420
    angle=t*2.5
    if idx==4:
        d.rounded_rectangle((65,255,435,345),radius=12,fill="#263d50",outline=steel,width=3)
        label(250,275,"INVERTER")
        for j,col in enumerate(("#f49b59",cyan,"#b9a0e8")):
            pts=[(80+x,310+15*math.sin(x*.06-angle+j*math.tau/3)) for x in range(340)]
            d.line(pts,fill=col,width=3)
        for x in (160,250,340): d.line((x,345,x,390),fill=cyan,width=3)
        d.ellipse((155,390,345,580),fill="#34495b",outline=steel,width=5)
        d.line((250,485,250+75*math.cos(angle),485+75*math.sin(angle)),fill=cyan,width=9)
        label(250,605,"VARIABLE FREQUENCY")
    else:
        d.ellipse((cx-180,cy-180,cx+180,cy+180),fill="#465d70",outline=steel,width=4)
        d.ellipse((cx-138,cy-138,cx+138,cy+138),fill=dark,outline=steel,width=3)
        for j in range(12):
            a=j*math.tau/12
            x=cx+151*math.cos(a);y=cy+151*math.sin(a)
            v=int(130+90*(.5+.5*math.cos(angle-a)))
            d.ellipse((x-20,y-20,x+20,y+20),fill=(v,100,55),outline="#f2b775",width=2)
        d.ellipse((cx-96,cy-96,cx+96,cy+96),fill="#34495b",outline=steel,width=3)
        d.pieslice((cx-88,cy-88,cx+88,cy+88),math.degrees(angle),math.degrees(angle)+180,fill="#b75d50")
        d.pieslice((cx-88,cy-88,cx+88,cy+88),math.degrees(angle)+180,math.degrees(angle)+360,fill="#4c91b8")
        for sign,txt in [(1,"N"),(-1,"S")]:
            a=angle+math.pi/2
            label(cx+sign*55*math.cos(a),cy+sign*55*math.sin(a),txt)
        d.ellipse((cx-25,cy-25,cx+25,cy+25),fill=steel)
        if idx in (1,2,3):
            d.arc((cx-120,cy-120,cx+120,cy+120),math.degrees(angle),math.degrees(angle)+260,fill=cyan,width=5)
        if idx==5:
            for j in range(10):
                x=85+j*36;y=235-((t*45+j*11)%30)
                d.line((x,y,x+8,y-12),fill="#f49b59",width=3)
        label(250,620,"STATOR  /  ROTOR  /  SHAFT")
    center(d,635,"SCHEMATIC • NOT TO SCALE",16,steel)
    caption=next((s for a,b,s in cues if a<=t<b),"")
    d.rounded_rectangle((24,710,476,835),radius=12,fill="#08121c")
    for j,line in enumerate(wrap(d,caption,24,430)): center(d,725+j*28,line,24,"white")
    d.rectangle((25,905,515,910),fill="#34495b");d.rectangle((25,905,25+490*min(1,t/total),910),fill=cyan)
    center(d,695,"ENGINEERING BEHIND EVERYTHING",16,steel)
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait(): raise RuntimeError("FFmpeg failed")
meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"motors.mp4")]))
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
assert (v["width"],v["height"],v["codec_name"],a["codec_name"])==(1080,1920,"h264","aac")
assert abs(float(meta["format"]["duration"])-total)<.3
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"motors.mp4"),"-f","null","-"],check=True)
print("TECHNICAL QC PASS",total)
