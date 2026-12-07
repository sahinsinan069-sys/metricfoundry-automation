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
    cx,cy=250,410
    def label(x,y,txt):
        d.text((x,y),txt,font=fonts[16],fill="white",anchor="mm")
    def metal(x0,y0,x1,y1):
        for y in range(y0,y1):
            q=(y-y0)/max(1,y1-y0)
            v=int(90+130*math.sin(math.pi*q))
            d.line((x0,y,x1,y),fill=(v,min(255,v+12),min(255,v+23)))
    if idx in (0,5):
        # Longitudinal shaft section, two bearing stations.
        metal(42,385,458,435)
        for x in (130,370):
            for y in (350,470):
                d.rounded_rectangle((x-35,y-28,x+35,y+28),radius=6,fill="#536b80",outline=steel,width=3)
                for j in range(3):
                    d.ellipse((x-28+j*20,y-10,x-8+j*20,y+10),fill=steel,outline="white")
            d.line((x,300,x,320),fill=cyan,width=2)
            label(x,285,"BEARING")
        for j in range(6):
            x=55+(j*70+t*100)%390
            d.line((x,393,x+12,426),fill="#40576b",width=3)
        label(250,510,"ROTATING SHAFT")
        d.arc((200,345,300,475),30,300,fill=cyan,width=4)
    elif idx==3:
        nodes=[(250,270,"OIL TANK"),(105,400,"PUMP"),(250,400,"FILTER"),(395,400,"COOLER"),(395,550,"BEARING"),(105,550,"SCAVENGE")]
        route=[(250,270),(105,270),(105,400),(250,400),(395,400),(395,550),(105,550),(105,270),(250,270)]
        d.line(route,fill=cyan,width=5)
        for j,(x,y) in enumerate(route[:-1]):
            X,Y=route[j+1];q=(t*.8+j*.23)%1
            u=x+(X-x)*q;v=y+(Y-y)*q
            d.ellipse((u-5,v-5,u+5,v+5),fill="white")
        for x,y,name in nodes:
            d.rounded_rectangle((x-61,y-24,x+61,y+24),radius=8,fill="#243c50",outline=steel,width=2)
            label(x,y,name)
    elif idx==2:
        metal(55,395,445,445)
        for x in (135,365):
            d.rectangle((x-18,280,x+18,395),fill=steel)
            d.rectangle((x-18,445,x+18,560),fill=steel)
            for j in range(3):
                d.rectangle((x-25+j*17,377,x-16+j*17,391),fill="#d9a45a")
                d.rectangle((x-25+j*17,449,x-16+j*17,463),fill="#d9a45a")
            label(x,260,"SEAL")
        for j in range(14):
            x=165+(j*29+t*45)%170;y=320+(j*19)%65
            d.ellipse((x-4,y-4,x+4,y+4),fill=cyan)
        label(250,590,"BEARING CHAMBER")
    else:
        # Radial view and close-up of rolling contact.
        for r,col in [(180,steel),(163,"#536b80"),(148,dark),(100,steel),(82,"#536b80"),(70,"#243c50")]:
            d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=col,outline="#d3e0e8",width=2)
        for j in range(9):
            ang=j*2*math.pi/9+t*.8
            x=cx+124*math.cos(ang);y=cy+124*math.sin(ang)
            for rr in range(22,0,-2):
                v=int(110+125*(1-rr/22))
                d.ellipse((x-rr,y-rr,x+rr,y+rr),fill=(v,min(255,v+10),min(255,v+20)))
        if idx==4:
            d.line((250,230,250,260),fill=cyan,width=3)
            label(250,210,"RACEWAY / CLEARANCE")
        elif idx==1:
            for j in range(12):
                ang=j*math.pi/6+t*1.5
                x=cx+149*math.cos(ang);y=cy+149*math.sin(ang)
                d.ellipse((x-4,y-4,x+4,y+4),fill=cyan)
        else:
            label(250,610,"ROLLING ELEMENTS")
    center(d,635,"SCHEMATIC • NOT TO SCALE",16,steel)
    caption=next((s for a,b,s in cues if a<=t<b),"")
    d.rounded_rectangle((24,710,476,835),radius=12,fill="#08121c")
    for j,line in enumerate(wrap(d,caption,24,430)): center(d,725+j*28,line,24,"white")
    d.rectangle((25,905,515,910),fill="#34495b");d.rectangle((25,905,25+490*min(1,t/total),910),fill=cyan)
    center(d,695,"ENGINEERING BEHIND EVERYTHING",16,steel)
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
