import math, subprocess, json
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from kokoro_onnx import Kokoro
out=Path("output"); out.mkdir(exist_ok=True)
model=Kokoro("/tmp/kokoro.onnx","/tmp/voices.bin")
scenes=[
("SILICON WAFER","Microchips begin with polished silicon wafers, the foundation for billions of tiny electronic components."),
("PHOTORESIST","A light sensitive coating called photoresist is applied to the wafer."),
("LITHOGRAPHY","Precisely controlled light transfers circuit patterns into the photoresist."),
("ETCHING","Etching removes selected material, while deposition adds new thin films."),
("INTERCONNECTS","Repeated processing builds transistors and layers of metal connections."),
("TEST AND PACKAGE","Individual chips are tested, separated and packaged for use in electronic devices."),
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
sf.write(out/"microchips.wav",np.concatenate(parts),rate)
def stamp(t):
    ms=round(t*1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
(out/"microchips.srt").write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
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
p=subprocess.Popen(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",str(out/"microchips.wav"),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(out/"microchips.mp4")],stdin=subprocess.PIPE)
cyan="#51dce9"; steel="#b9c7d2"; dark="#101c29"
for k in range(math.ceil(total*30)):
    t=k/30; idx=next((i for i,e in enumerate(ends) if t<e),len(ends)-1)
    im=Image.new("RGB",(W,H),dark); d=ImageDraw.Draw(im)
    for x in range(0,W,30): d.line((x,0,x,H),fill="#192b3b")
    for y in range(0,H,30): d.line((0,y,W,y),fill="#192b3b")
    center(d,40,"METRICFOUNDRY",26,cyan)
    center(d,100,"HOW CHIPS ARE MADE",32,"white")
    center(d,165,scenes[idx][0],24,cyan)
    def label(x,y,txt):
        d.text((x,y),txt,font=fonts[16],fill="white",anchor="mm")
    if idx in (0,5,6):
        d.ellipse((65,235,435,605),fill="#526b86",outline=steel,width=4)
        for x in range(85,430,32):
            for y in range(255,600,32):
                if (x+14-250)**2+(y+14-420)**2<155**2:
                    v=int(100+65*math.sin(x*.04+y*.03+t))
                    d.rectangle((x,y,x+28,y+28),fill=(v,155,185),outline="#d4e5ef")
        if idx==5:
            x=234;y=404
            d.rectangle((x,y,x+28,y+28),outline=cyan,width=4)
            d.line((x+28,y,420,260),fill=cyan,width=2)
            d.rectangle((380,215,470,275),fill="#263d50",outline=steel,width=3)
            for j in range(6):
                d.line((390+j*13,205,390+j*13,215),fill=steel,width=3)
            label(420,295,"DIE")
    else:
        d.rectangle((55,490,445,565),fill="#647e99",outline=steel,width=2)
        label(250,530,"SILICON")
        if idx in (1,2):
            d.rectangle((55,465,445,489),fill="#c78d48")
            label(250,450,"PHOTORESIST")
        if idx==1:
            for j in range(8):
                x=75+j*48;y=290+(t*90+j*17)%140
                d.ellipse((x-5,y-8,x+5,y+8),fill="#f5b75f")
        if idx==2:
            for x in range(75,440,60):
                d.rectangle((x,300,x+30,320),fill=steel)
                d.line((x+15,240,x+15,295),fill=cyan,width=4)
                d.line((x+45,325,x+45,460),fill=cyan,width=4)
            label(250,220,"PATTERNED EXPOSURE")
        if idx==3:
            for x in range(65,440,70):
                d.rectangle((x,465,x+35,489),fill="#c78d48")
                d.rectangle((x+35,490,x+65,515),fill=dark)
                y=330+(t*80+x)%110
                d.ellipse((x+45,y,x+53,y+8),fill=cyan)
            label(250,290,"SELECTIVE MATERIAL REMOVAL")
        if idx==4:
            for x in range(80,430,80):
                d.rectangle((x,465,x+38,489),fill="#c78d48")
                d.rectangle((x+12,385,x+24,465),fill=steel)
            for y in (360,400,440):
                d.rectangle((65,y,435,y+10),fill="#d7a66c")
            label(250,300,"METAL INTERCONNECT LAYERS")
    center(d,635,"SCHEMATIC • NOT TO SCALE",16,steel)
    caption=next((s for a,b,s in cues if a<=t<b),"")
    d.rounded_rectangle((24,710,476,835),radius=12,fill="#08121c")
    for j,line in enumerate(wrap(d,caption,24,430)): center(d,725+j*28,line,24,"white")
    d.rectangle((25,905,515,910),fill="#34495b");d.rectangle((25,905,25+490*min(1,t/total),910),fill=cyan)
    center(d,695,"ENGINEERING BEHIND EVERYTHING",16,steel)
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait(): raise RuntimeError("FFmpeg failed")
meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"microchips.mp4")]))
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
assert (v["width"],v["height"],v["codec_name"],a["codec_name"])==(1080,1920,"h264","aac")
assert abs(float(meta["format"]["duration"])-total)<.3
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"microchips.mp4"),"-f","null","-"],check=True)
print("TECHNICAL QC PASS",total)
