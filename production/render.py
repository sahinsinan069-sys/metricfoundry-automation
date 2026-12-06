import math, subprocess, json
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from kokoro_onnx import Kokoro
out=Path("output"); out.mkdir(exist_ok=True)
model=Kokoro("/tmp/kokoro.onnx","/tmp/voices.bin")
scenes=[
("SHAFT SUPPORT","Inside a jet engine, bearings support shafts spinning at thousands of revolutions per minute."),
("LOW FRICTION","Rolling elements reduce friction while carefully controlled oil flow carries heat away."),
("OIL SEALS","Seals help keep oil inside the bearing chamber."),
("OIL CIRCUIT","Pumps return the oil through filters and coolers before it circulates again."),
("ENGINEERED CLEARANCE","Bearing materials, clearances and lubrication are designed together to handle changing loads and temperatures."),
("RELIABLE ROTATION","Without this system, the rotating assembly could not operate reliably."),
("METRICFOUNDRY","MetricFoundry. Engineering behind everything.")]
parts=[]; ends=[]; cues=[]; total=0
for title, sentence in scenes:
    words=sentence.split()
    chunks=[words[i:i+6] for i in range(0,len(words),6)]
    for chunk in chunks:
        phrase=" ".join(chunk)
        audio,rate=model.create(phrase,voice="am_michael",speed=1.0,lang="en-us")
        audio=np.concatenate([audio,np.zeros(int(rate*.08),dtype=np.float32)])
        start=total; total+=len(audio)/rate
        cues.append((start,total,phrase))
        parts.append(audio)
    ends.append(total)
sf.write(out/"bearings.wav",np.concatenate(parts),rate)
def stamp(t):
    ms=round(t*1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
(out/"bearings.srt").write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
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
p=subprocess.Popen(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",str(out/"bearings.wav"),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(out/"bearings.mp4")],stdin=subprocess.PIPE)
cyan="#51dce9"; steel="#b9c7d2"; dark="#101c29"
for k in range(math.ceil(total*30)):
    t=k/30; idx=next((i for i,e in enumerate(ends) if t<e),len(ends)-1)
    im=Image.new("RGB",(W,H),dark); d=ImageDraw.Draw(im)
    for x in range(0,W,30): d.line((x,0,x,H),fill="#192b3b")
    for y in range(0,H,30): d.line((0,y,W,y),fill="#192b3b")
    center(d,40,"METRICFOUNDRY",26,cyan)
    center(d,100,"JET ENGINE BEARINGS",32,"white")
    center(d,165,scenes[idx][0],24,cyan)
    cx,cy=270,440
    for r,col in [(185,steel),(169,"#536b80"),(151,dark),(100,steel),(84,"#536b80"),(70,"#243c50")]:
        d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=col,outline="#d3e0e8",width=2)
    for j in range(9):
        a=j*2*math.pi/9+t*.8
        x=cx+125*math.cos(a);y=cy+125*math.sin(a)
        d.ellipse((x-21,y-21,x+21,y+21),fill=steel,outline="white",width=2)
        d.ellipse((x-13,y-15,x-3,y-5),fill="#f2f8ff")
    a=t*2.2
    d.line((cx,cy,cx+65*math.cos(a),cy+65*math.sin(a)),fill=cyan,width=5)
    if idx in (1,2,3):
        for j in range(12):
            a=j*math.pi/6+t*1.5
            x=cx+149*math.cos(a);y=cy+149*math.sin(a)
            d.ellipse((x-4,y-4,x+4,y+4),fill=cyan)
    if idx==3:
        d.line((90,650,90,695,450,695,450,650),fill=cyan,width=4)
        for x,label in [(150,"PUMP"),(270,"FILTER"),(390,"COOLER")]:
            d.rounded_rectangle((x-47,675,x+47,715),radius=5,fill="#243c50",outline=cyan)
            d.text((x,695),label,font=fonts[16],fill="white",anchor="mm")
    center(d,635,"SCHEMATIC • NOT TO SCALE",16,steel)
    caption=next((s for a,b,s in cues if a<=t<b),"")
    d.rounded_rectangle((24,750,516,875),radius=12,fill="#08121c")
    for j,line in enumerate(wrap(d,caption,26,465)): center(d,765+j*32,line,26,"white")
    d.rectangle((25,905,515,910),fill="#34495b");d.rectangle((25,905,25+490*min(1,t/total),910),fill=cyan)
    center(d,925,"ENGINEERING BEHIND EVERYTHING",16,steel)
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait(): raise RuntimeError("FFmpeg failed")
meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"bearings.mp4")]))
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
assert (v["width"],v["height"],v["codec_name"],a["codec_name"])==(1080,1920,"h264","aac")
assert abs(float(meta["format"]["duration"])-total)<.3
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"bearings.mp4"),"-f","null","-"],check=True)
print("TECHNICAL QC PASS",total)
