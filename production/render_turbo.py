import math, subprocess, json
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from kokoro_onnx import Kokoro
out=Path("output"); out.mkdir(exist_ok=True)
model=Kokoro("/tmp/kokoro.onnx","/tmp/voices.bin")
scenes=[
("EXHAUST ENERGY","A turbocharger uses energy in the exhaust gas to compress the air entering an engine."),
("TURBINE","Hot exhaust flows through a turbine housing and spins the turbine wheel."),
("SHARED SHAFT","A shaft connects the turbine to a compressor on the intake side."),
("COMPRESSED AIR","The compressor raises intake air pressure, allowing more air into the cylinders."),
("CHARGE COOLING","An intercooler can remove heat from the compressed air before it reaches the engine."),
("BOOST CONTROL","A wastegate or variable turbine geometry helps regulate boost pressure."),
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
sf.write(out/"turbocharger.wav",np.concatenate(parts),rate)
def stamp(t):
    ms=round(t*1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
(out/"turbocharger.srt").write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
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
p=subprocess.Popen(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",str(out/"turbocharger.wav"),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(out/"turbocharger.mp4")],stdin=subprocess.PIPE)
cyan="#51dce9"; steel="#b9c7d2"; dark="#101c29"
for k in range(math.ceil(total*30)):
    t=k/30; idx=next((i for i,e in enumerate(ends) if t<e),len(ends)-1)
    im=Image.new("RGB",(W,H),dark); d=ImageDraw.Draw(im)
    for x in range(0,W,30): d.line((x,0,x,H),fill="#192b3b")
    for y in range(0,H,30): d.line((0,y,W,y),fill="#192b3b")
    center(d,40,"METRICFOUNDRY",26,cyan)
    center(d,100,"HOW TURBOS WORK",32,"white")
    center(d,165,scenes[idx][0],24,cyan)
    def label(x,y,txt):
        d.text((x,y),txt,font=fonts[16],fill="white",anchor="mm")
    def wheel(x,y,r,color,angle):
        d.ellipse((x-r-12,y-r-12,x+r+12,y+r+12),fill="#34495b",outline=steel,width=4)
        for j in range(9):
            a=angle+j*math.tau/9
            pts=[(x+q*r*math.cos(a+da),y+q*r*math.sin(a+da)) for q,da in [(.18,0),(.95,.35),(.85,.65),(.25,.35)]]
            d.polygon(pts,fill=color,outline=steel)
        d.ellipse((x-15,y-15,x+15,y+15),fill=steel)
    def flow(points,color):
        d.line(points,fill=color,width=9,joint="curve")
        for j,(x,y) in enumerate(points[:-1]):
            X,Y=points[j+1]
            for k in range(3):
                q=(t*1.1+k/3+j*.13)%1
                u=x+(X-x)*q;v=y+(Y-y)*q
                d.ellipse((u-5,v-5,u+5,v+5),fill="white")
    hot="#e98a50"
    if idx==4:
        flow([(80,280),(80,350),(410,350),(410,550),(80,550),(80,600)],cyan)
        for y in range(370,540,12):
            d.rectangle((110,y,380,y+6),fill=steel)
        for x in range(125,380,45):
            d.line((x,320,x,565),fill="#6d91a8",width=3)
        label(250,300,"CHARGE AIR COOLER")
        label(250,585,"COOLER INTAKE AIR")
    else:
        r=83
        d.rounded_rectangle((125,398,375,422),radius=8,fill=steel)
        flow([(35,280),(135,280),(135,315)],hot)
        flow([(135,505),(135,565),(35,565)],hot)
        flow([(465,280),(365,280),(365,315)],cyan)
        flow([(365,505),(365,565),(465,565)],cyan)
        wheel(135,410,r,hot,t*5)
        wheel(365,410,r,cyan,t*5)
        label(135,235,"EXHAUST")
        label(365,235,"FRESH AIR")
        label(135,600,"TURBINE")
        label(365,600,"COMPRESSOR")
        if idx==2:
            d.line((250,375,250,445),fill="white",width=3)
            label(250,355,"SHARED SHAFT")
        if idx==5:
            flow([(35,280),(35,410),(35,565)],hot)
            d.rectangle((19,395,51,425),fill=steel,outline="white")
            label(105,530,"BYPASS")
    center(d,635,"SCHEMATIC • NOT TO SCALE",16,steel)
    caption=next((s for a,b,s in cues if a<=t<b),"")
    d.rounded_rectangle((24,710,476,835),radius=12,fill="#08121c")
    for j,line in enumerate(wrap(d,caption,24,430)): center(d,725+j*28,line,24,"white")
    d.rectangle((25,905,515,910),fill="#34495b");d.rectangle((25,905,25+490*min(1,t/total),910),fill=cyan)
    center(d,695,"ENGINEERING BEHIND EVERYTHING",16,steel)
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait(): raise RuntimeError("FFmpeg failed")
meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"turbocharger.mp4")]))
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
assert (v["width"],v["height"],v["codec_name"],a["codec_name"])==(1080,1920,"h264","aac")
assert abs(float(meta["format"]["duration"])-total)<.3
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"turbocharger.mp4"),"-f","null","-"],check=True)
print("TECHNICAL QC PASS",total)
