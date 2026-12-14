"""Original engineering schematics + local Kokoro narration. Output is NOT an editorial approval."""
import json, math, subprocess, io, wave, hashlib
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from piper import PiperVoice

W,H=540,960
BG="#101c29"; WHITE="#eff6ff"; CYAN="#51dce9"; STEEL="#aabccc"; ORANGE="#ffae57"
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(n,b=False): return ImageFont.truetype(BOLD if b else FONT,n)
def txt(d,x,y,s,n=20,c=WHITE,b=False): d.text((x,y),s,font=font(n,b),fill=c,anchor="mm")
def arrow(d,a,b,c=CYAN):
    d.line([a,b],fill=c,width=5)
    t=math.atan2(b[1]-a[1],b[0]-a[0])
    d.polygon([b,(b[0]-16*math.cos(t-.5),b[1]-16*math.sin(t-.5)),(b[0]-16*math.cos(t+.5),b[1]-16*math.sin(t+.5))],fill=c)
def diagram(d,topic,i,t,p):
    if topic=="disc-brakes":
        # Front view of the rotor above, separate side section below.
        cx,cy=270,343
        d.ellipse((cx-100,cy-100,cx+100,cy+100),fill="#42586a",outline=STEEL,width=5)
        d.ellipse((cx-35,cy-35,cx+35,cy+35),fill=BG,outline=STEEL,width=4)
        a=t*(4 if i<2 else 1.1)
        for j in range(8):
            k=a+j*math.pi/4;x=cx+70*math.cos(k);y=cy+70*math.sin(k)
            d.ellipse((x-7,y-7,x+7,y+7),fill=ORANGE if i==3 else BG)
        txt(d,270,220,"ROTOR • FRONT VIEW",18,CYAN)
        txt(d,270,482,"CALIPER • SIDE SECTION",18,CYAN)
        d.rounded_rectangle((95,510,445,655),radius=25,outline=STEEL,width=7)
        d.rectangle((258,520,282,665),fill=ORANGE if i==3 else STEEL)
        shift=28*min(1,p*3) if i==1 else 28 if i>=2 else 0
        d.rectangle((205+shift,540,230+shift,625),fill=ORANGE)
        d.rectangle((310-shift,540,335-shift,625),fill=ORANGE)
        arrow(d,(137,583),(200+shift,583));arrow(d,(403,583),(340-shift,583))
        txt(d,270,690,"PADS  →  DISC  ←  PADS",18)
    elif topic=="differential-gears":
        txt(d,270,225,"AXLE SPEED SCHEMATIC",20,CYAN)
        d.line((110,430,430,430),fill=STEEL,width=15)
        d.ellipse((207,367,333,493),outline=CYAN,width=6)
        # Schematic bevel gear teeth and carrier: conceptual, not a kinematic simulation.
        for x,y in ((238,430),(302,430),(270,397),(270,463)):
            d.ellipse((x-19,y-19,x+19,y+19),fill=BG,outline=STEEL,width=3)
            for j in range(8):
                a=j*math.pi/4+t*(1 if i==1 else 2)
                d.line((x+12*math.cos(a),y+12*math.sin(a),x+19*math.cos(a),y+19*math.sin(a)),fill=STEEL,width=3)
        d.line((270,300,270,365),fill=STEEL,width=14)
        txt(d,270,283,"INPUT / CARRIER",18)
        speeds=(1,1) if i==1 else (.65,1.35)
        for x,speed in zip((110,430),speeds):
            d.rounded_rectangle((x-42,365,x+42,495),radius=18,fill="#35495c",outline=STEEL,width=4)
            for j in range(5):
                yy=373+((j*25+t*80*speed)%105);d.line((x-32,yy,x+32,yy),fill=CYAN,width=4)
            txt(d,x,520,"SAME" if i==1 else ("SLOWER" if x==110 else "FASTER"),18,WHITE,True)
            arrow(d,(x,610),(x,610-65*speed))
        txt(d,270,560,"GEARSET",19,CYAN,True)
        if i==3: txt(d,270,670,"LOW GRIP CAN LIMIT DRIVE",19,ORANGE)
        else: txt(d,270,670,"WHEEL SPEEDS (ILLUSTRATIVE)",17)
    else:
        txt(d,270,225,"GAS / FLUID SEPARATOR",20,CYAN)
        top,bot=285,620
        level=450 if i==0 else 500-120*p if i==1 else 380+120*p if i==2 else 450
        d.rounded_rectangle((160,top,380,bot),radius=38,fill="#35495c",outline=STEEL,width=6)
        d.rectangle((167,int(level),373,bot-40),fill="#197d9a")
        d.line((170,int(level),370,int(level)),fill=ORANGE,width=7)
        txt(d,270,(top+level)/2,"NITROGEN",20,WHITE,True)
        txt(d,270,(level+bot-35)/2,"FLUID",20,WHITE,True)
        d.line((270,bot-20,270,665),fill=CYAN,width=16)
        if i==1: arrow(d,(420,665),(420,590));txt(d,420,690,"IN",18,CYAN)
        elif i==2: arrow(d,(420,590),(420,665));txt(d,420,690,"OUT",18,CYAN)
        else: txt(d,270,690,"HYDRAULIC CIRCUIT",18)
def stamp(t):
    ms=round(t*1000);return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
def wrap(d,s,n=24):
    lines=[];line=""
    for w in s.split():
        trial=(line+" "+w).strip()
        if line and d.textlength(trial,font=font(n))>425: lines.append(line);line=w
        else: line=trial
    return lines+[line]
def render(topic):
    catalog=json.loads(Path(__file__).with_name("recovery_topics.json").read_text())
    data=catalog["topics"][topic];out=Path("output");out.mkdir(exist_ok=True)
    model_path=Path("/tmp/mf-piper/en_US-ljspeech-high.onnx")
    model=PiperVoice.load(str(model_path))
    parts=[];cues=[];ends=[];total=0;rate=None
    for title,sentence in data["scenes"]:
        buf=io.BytesIO()
        with wave.open(buf,"wb") as wav: model.synthesize_wav(sentence,wav)
        buf.seek(0);audio,sr=sf.read(buf,dtype="float32")
        peak=float(np.max(np.abs(audio)))
        if peak<=0: raise ValueError("Empty synthesized speech")
        audio=audio*(0.80/peak)
        if rate is not None and sr!=rate: raise ValueError("Sample rate mismatch")
        rate=sr
        audio=np.concatenate([audio,np.zeros(int(rate*.12),dtype=np.float32)])
        start=total;total+=len(audio)/rate;parts.append(audio);ends.append(total)
        words=sentence.split();cursor=start
        for j in range(0,len(words),5):
            group=words[j:j+5];end=cursor+(total-start)*len(group)/len(words)
            cues.append((cursor,end," ".join(group)));cursor=end
    if not 15<=total<=180: raise ValueError("Short duration outside limits")
    sf.write(out/(topic+".wav"),np.concatenate(parts),rate)
    (out/(topic+".srt")).write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}" for i,(a,b,s) in enumerate(cues))+"\n")
    (out/"script.txt").write_text("\n".join(s for _,s in data["scenes"])+"\n")
    (out/"source-excerpts.json").write_text(json.dumps(data["sources"],indent=2)+"\n")
    (out/"assets.json").write_text(json.dumps({"assets":[{"id":"visual","type":"animation","license":"own-created"},{"id":"narration","type":"synthetic_speech","license":"public-domain","source_url":"https://keithito.com/LJ-Speech-Dataset/","model_card":"https://huggingface.co/rhasspy/piper-voices/blob/9f967d15e9ccdf43078586d1476ee70f314401bd/en/en_US/ljspeech/high/MODEL_CARD","model_sha256":hashlib.sha256(model_path.read_bytes()).hexdigest(),"note":"public-domain training dataset; no third-party music or footage"}]},indent=2)+"\n")
    (out/"voice-model-card.txt").write_bytes(model_path.with_name("MODEL_CARD").read_bytes())
    path=out/(topic+".mp4")
    proc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",str(out/(topic+".wav")),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(path)],stdin=subprocess.PIPE)
    try:
        for k in range(math.ceil(total*30)):
            t=k/30;i=next((i for i,e in enumerate(ends) if t<e),len(ends)-1)
            start=ends[i-1] if i else 0;p=min(1,(t-start)/(ends[i]-start))
            im=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(im)
            for x in range(0,W,36): d.line((x,0,x,H),fill="#192b3b")
            for y in range(0,H,36): d.line((0,y,W,y),fill="#192b3b")
            txt(d,270,52,"METRICFOUNDRY",26,CYAN,True)
            txt(d,270,108,data["heading"],26,WHITE,True)
            txt(d,270,169,data["scenes"][i][0],22,ORANGE,True)
            diagram(d,topic,i,t,p)
            txt(d,270,720,"CONCEPTUAL SCHEMATIC • NOT TO SCALE",15,STEEL)
            d.rounded_rectangle((28,755,480,859),radius=12,fill="#08121c")
            cap=next((s for a,b,s in cues if a<=t<b),"")
            for j,line in enumerate(wrap(d,cap)): txt(d,254,780+j*29,line,24,WHITE,True)
            d.rectangle((25,905,480,911),fill="#34495b");d.rectangle((25,905,25+455*min(1,t/total),911),fill=CYAN)
            proc.stdin.write(im.tobytes())
    finally:
        proc.stdin.close()
        rc=proc.wait()
    if rc: raise RuntimeError("FFmpeg encoding failed")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(path),"-f","null","-"],check=True)
    print("Rendered candidate, editorial review required",topic,total)
