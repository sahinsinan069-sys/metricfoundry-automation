"""Original 12-chapter turbofan documentary, no third-party images/music.
Conceptual engineering diagrams, not an aircraft-specific simulation."""
import json, math, re, subprocess, io, wave, hashlib
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image,ImageDraw,ImageFont
from piper import PiperVoice
from bisect import bisect_right
from functools import lru_cache
W,H,FPS=960,540,24
BG="#101d2b";WHITE="#f2f6fc";BLUE="#50d4f0";HOT="#ffae57";GRAY="#9db2c3";DIM="#30485b"
@lru_cache(maxsize=64)
def font(size,b=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",size)
def text(d,xy,s,n=20,c=WHITE,b=False,anchor="mm"):
    d.text(xy,s,font=font(n,b),fill=c,anchor=anchor)
def arrow(d,a,b,c=BLUE,w=4):
    d.line((a,b),fill=c,width=w)
    t=math.atan2(b[1]-a[1],b[0]-a[0]);x,y=b
    d.polygon((b,(x-12*math.cos(t-.55),y-12*math.sin(t-.55)),(x-12*math.cos(t+.55),y-12*math.sin(t+.55))),fill=c)
def wrap(d,s,n,maxw):
    lines=[];line=""
    for w in s.split():
        p=(line+" "+w).strip()
        if line and d.textlength(p,font=font(n,True))>maxw:lines.append(line);line=w
        else:line=p
    return lines+[line]
def stamp(t):
    ms=round(t*1000);return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
def base(ch,index):
    im=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(im)
    for x in range(0,W,40): d.line((x,0,x,H),fill="#16293b")
    for y in range(0,H,40): d.line((0,y,W,y),fill="#16293b")
    text(d,(28,24),"METRICFOUNDRY   /   ENGINEERING EXPLAINED",15,BLUE,True,"lm")
    text(d,(930,24),f"CHAPTER {index+1:02d} / 12",14,GRAY,True,"rm")
    text(d,(480,66),ch["title"],29,WHITE,True)
    kind=ch["diagram"]
    if kind in ("momentum","efficiency"):
        text(d,(480,112),"CONCEPTUAL FLOW COMPARISON • NOT MEASURED DATA",15,GRAY,True)
        for y,h,a,name in [(185,34,200,"Smaller mass flow / larger velocity change"),(315,84,102,"Larger mass flow / smaller velocity change")]:
            d.rounded_rectangle((100,y-h//2,505,y+h//2),radius=10,fill="#1b4054",outline=BLUE,width=2)
            arrow(d,(540,y),(540+a,y),HOT,7)
            text(d,(100,y-h//2-20),name,18,WHITE,True,"lm")
        text(d,(480,402),"Momentum change depends on mass flow AND velocity change.",18,BLUE,True)
    else:
        # Simplified side view of separate-flow turbofan. Air travels left-to-right.
        d.line([(110,165),(185,130),(500,130),(760,170),(875,185)],fill=GRAY,width=4)
        d.line([(110,365),(185,400),(500,400),(760,360),(875,345)],fill=GRAY,width=4)
        d.line([(215,195),(330,212),(480,230),(570,222),(695,202),(850,235)],fill=GRAY,width=3)
        d.line([(215,335),(330,318),(480,300),(570,308),(695,328),(850,295)],fill=GRAY,width=3)
        d.rounded_rectangle((186,143,212,387),radius=9,fill=BLUE if kind in ("fan","bypass") else DIM,outline=GRAY,width=2)
        # Compressor rows become shorter as passage narrows.
        for j in range(7):
            x=250+j*29;v=58-j*4;c=BLUE if kind=="compressor" else GRAY
            d.line((x-6,265-v,x+6,265-9),fill=c,width=6)
            d.line((x-6,265+v,x+6,265+9),fill=c,width=6)
        d.rounded_rectangle((454,238,574,292),radius=18,fill="#9d4c20" if kind=="combustor" else "#673f2b",outline=HOT,width=3)
        for j in range(5):
            x=601+j*24;v=36+j*4;c=HOT if kind=="turbine" else GRAY
            d.line((x+6,265-v,x-6,255),fill=c,width=6)
            d.line((x+6,265+v,x-6,275),fill=c,width=6)
        d.line((200,260,714,260),fill=BLUE if kind in ("shafts","matching") else DIM,width=5)
        d.line((285,270,626,270),fill=HOT if kind in ("shafts","matching") else GRAY,width=4)
        text(d,(199,112),"FAN",15,BLUE,True)
        text(d,(355,193),"COMPRESSOR",14,BLUE,True)
        text(d,(514,214),"COMBUSTOR",14,HOT,True)
        text(d,(650,193),"TURBINE",14,HOT,True)
        text(d,(812,215),"NOZZLE",14,GRAY,True)
        text(d,(485,153),"BYPASS AIR",14,BLUE,True)
        text(d,(488,375),"BYPASS AIR",14,BLUE,True)
        if kind in ("shafts","matching"):
            arrow(d,(704,345),(220,345),HOT,4)
            text(d,(485,362),"MECHANICAL WORK RETURNED THROUGH SHAFTS",13,HOT,True)
        elif kind=="recap":text(d,(480,420),"AIRFLOW → ENERGY ADDITION → SHAFT WORK → THRUST",16,BLUE,True)
        else:text(d,(480,420),"CONCEPTUAL CUTAWAY • NOT TO SCALE",14,GRAY,True)
    return im
def animate(d,kind,t):
    if kind in ("momentum","efficiency"):
        for y,h,speed in [(185,34,94),(315,84,52)]:
            for j in range(10):
                x=110+(j*38+t*speed)%385
                yy=y+((j%3)-1)*h*.25
                d.ellipse((x-3,yy-3,x+3,yy+3),fill=BLUE)
        return
    for j in range(13):
        x=75+(j*61+t*115)%840
        for sy in (-1,1):
            y=265+sy*(100 if x>210 else 70)
            if x>740:y=265+sy*(100-(x-740)*.15)
            d.ellipse((x-3,y-3,x+3,y+3),fill=BLUE)
    for j in range(12):
        x=75+(j*70+t*100)%840
        c=BLUE if x<460 else HOT
        y=245 if j%2 else 285
        d.ellipse((x-3,y-3,x+3,y+3),fill=c)
    if kind=="combustor":
        for j in range(4):
            x=475+j*22;yy=252+math.sin(t*5+j)*9
            d.polygon(((x,yy+18),(x+9,yy-8),(x+18,yy+18)),fill=HOT)
def main():
    sc=json.loads(Path("production/jet_engine_long_scenario.json").read_text())
    out=Path("output");out.mkdir(exist_ok=True)
    mp=Path("/tmp/mf-piper/en_US-ljspeech-high.onnx")
    voice=PiperVoice.load(str(mp))
    all_audio=[];cues=[];chap_end=[];chapter_data=[];total=0;rate=None
    for ch in sc["chapters"]:
        chapter_start=total
        for sentence in re.split(r"(?<=[.!?])\s+",ch["narration"].strip()):
            buf=io.BytesIO()
            with wave.open(buf,"wb") as wav:voice.synthesize_wav(sentence,wav)
            buf.seek(0);audio,sr=sf.read(buf,dtype="float32")
            if rate is not None and sr!=rate:raise ValueError("sample rate changed")
            rate=sr;peak=float(np.max(np.abs(audio)))
            if peak<=0:raise ValueError("empty narration")
            audio=audio*.80/peak
            audio=np.concatenate((audio,np.zeros(int(sr*.10),dtype=np.float32)))
            start=total;total+=len(audio)/sr;all_audio.append(audio)
            words=sentence.split();pos=start
            for i in range(0,len(words),8):
                group=words[i:i+8];end=pos+(total-start)*len(group)/len(words)
                cues.append((pos,end," ".join(group)));pos=end
        chap_end.append(total)
        chapter_data.append(dict(ch,start=chapter_start,end=total,duration=total-chapter_start))
        print("NARRATION CHAPTER",ch["id"],round(total-chapter_start,2),flush=True)
    assert 480<=total<=720, f"Measured narration duration outside 8–12 min: {total}"
    sf.write(out/"jet-engine-long.wav",np.concatenate(all_audio),rate)
    (out/"script.txt").write_text("\n".join(x["narration"] for x in sc["chapters"])+"\n")
    (out/"jet-engine-long.srt").write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
    (out/"source-references.json").write_text(json.dumps(sc["source_urls"],indent=2))
    (out/"chapter-timing.json").write_text(json.dumps(chapter_data,indent=2))
    (out/"assets.json").write_text(json.dumps({"assets":[{"id":"diagrams","type":"animation","license":"own-created"},{"id":"narration","type":"synthetic_speech","license":"public-domain","source_url":"https://keithito.com/LJ-Speech-Dataset/","model_sha256":hashlib.sha256(mp.read_bytes()).hexdigest(),"model_card":"https://huggingface.co/rhasspy/piper-voices/blob/9f967d15e9ccdf43078586d1476ee70f314401bd/en/en_US/ljspeech/high/MODEL_CARD"}]},indent=2))
    (out/"voice-model-card.txt").write_bytes(mp.with_name("MODEL_CARD").read_bytes())
    output=out/"jet-engine-long.mp4"
    proc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-i",str(out/"jet-engine-long.wav"),"-vf","scale=1920:1080:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(output)],stdin=subprocess.PIPE)
    backgrounds=[base(ch,i) for i,ch in enumerate(sc["chapters"])]
    cue_ends=[b for _,b,_ in cues];last=-1
    try:
        for k in range(math.ceil(total*FPS)):
            t=k/FPS;i=min(bisect_right(chap_end,t),len(backgrounds)-1)
            if i!=last:print("RENDER CHAPTER",i+1,flush=True);last=i
            im=backgrounds[i].copy();d=ImageDraw.Draw(im);animate(d,sc["chapters"][i]["diagram"],t)
            d.rounded_rectangle((48,444,912,513),radius=11,fill="#07111b")
            j=min(bisect_right(cue_ends,t),len(cues)-1)
            for line,cap in enumerate(wrap(d,cues[j][2],22,820)):
                text(d,(480,461+line*26),cap,22,WHITE,True)
            d.rectangle((48,526,912,532),fill=DIM);d.rectangle((48,526,48+864*t/total,532),fill=BLUE)
            proc.stdin.write(im.tobytes())
    finally:
        proc.stdin.close();rc=proc.wait()
    if rc:raise RuntimeError("FFmpeg render failed")
    print("REAL LONG CANDIDATE",round(total,3),len(sc["chapters"]),flush=True)
if __name__=="__main__":main()
