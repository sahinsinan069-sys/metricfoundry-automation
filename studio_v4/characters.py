"""Generate original stylized reference assets and a real 2D movement preview."""
import json, math, random, subprocess, sys
from pathlib import Path
from .catalog import cast_catalog
from .control import file_hash
from .production_bridge import require_local_render

def portrait(character, t=0.0, animated=False):
    from PIL import Image, ImageDraw
    i=int(character["id"].split("C")[-1])-1
    rng=random.Random(character["seed"])
    im=Image.new("RGB",(540,540),"#142a38")
    d=ImageDraw.Draw(im)
    skin=rng.choice(("#e8b68b","#aa7151","#d39b72","#794d3b","#f1c5a7","#b78160"))
    hair=rng.choice(("#302524","#493023","#202d39","#6e5040","#8c6b48"))
    jacket=rng.choice(("#174d68","#63764e","#8b4d57","#43546f","#a66c37","#6b637c"))
    robot=character["style"]=="stylized robot"
    x=270+int(8*math.sin(t*1.5)) if animated else 270
    y=235+int(6*math.sin(t*2)) if animated else 235
    rx=92+rng.randrange(-13,14);ry=119+rng.randrange(-10,16)
    if robot:skin="#9fb5c6";hair="#455a70"
    d.ellipse((x-188,y+107,x+188,620),fill=jacket)
    d.polygon([(x-50,y+105),(x,y+178),(x+50,y+105)],fill="#e4d8ca")
    d.rounded_rectangle((x-34,y+82,x+34,y+150),radius=19,fill=skin)
    for s in (-1,1):
        d.ellipse((x+s*(rx-1)-15,y-21,x+s*(rx-1)+15,y+25),fill=skin)
    if robot:
        d.rounded_rectangle((x-rx,y-ry,x+rx,y+ry),radius=24,fill=skin,outline=hair,width=5)
        d.line((x,y-ry-23,x,y-ry),fill="#8ed8ed",width=5)
        d.ellipse((x-7,y-ry-32,x+7,y-ry-18),fill="#f5c054")
    else:
        d.ellipse((x-rx,y-ry,x+rx,y+ry),fill=skin)
        cut=i%5
        if cut==0:d.pieslice((x-rx-5,y-ry-17,x+rx+5,y+35),180,360,fill=hair)
        elif cut==1:
            d.pieslice((x-rx-5,y-ry-18,x+rx+5,y+48),180,360,fill=hair)
            d.ellipse((x-rx-8,y-ry+5,x-rx+20,y+63),fill=hair)
        elif cut==2:
            for j in range(8):
                a=math.pi+j*math.pi/7;xx=x+rx*.77*math.cos(a);yy=y-25+ry*.78*math.sin(a)
                d.ellipse((xx-27,yy-27,xx+27,yy+27),fill=hair)
        elif cut==3:
            d.pieslice((x-rx,y-ry-10,x+rx,y+2),180,355,fill=hair)
            d.polygon([(x-rx,y-75),(x-4,y-ry),(x+rx-6,y-60)],fill=hair)
        else:
            d.pieslice((x-rx,y-ry-5,x+rx,y-5),180,360,fill=hair)
    blink=animated and abs((t%2.4)-1.8)<.10
    sep=33+rng.randrange(-6,7)
    for s in (-1,1):
        ex=x+s*sep
        d.line((ex-15,y-40,ex+15,y-43),fill=hair,width=5)
        if blink:d.line((ex-15,y-15,ex+15,y-15),fill=hair,width=4)
        else:
            d.ellipse((ex-15,y-25,ex+15,y-5),fill="#f4f3eb")
            d.ellipse((ex-6,y-22,ex+6,y-8),fill="#283c45")
    d.line((x,y-7,x-7,y+21,x+6,y+23),fill=hair,width=3)
    m=5+int(4*math.sin(t*3)) if animated else 5
    d.arc((x-22,y+36-m,x+22,y+54+m),0,180,fill="#693e40",width=4)
    if i%4==0:
        for s in (-1,1):
            ex=x+s*sep
            d.rounded_rectangle((ex-22,y-32,ex+22,y+2),radius=8,outline="#d9e5ed",width=3)
        d.line((x-sep+22,y-16,x+sep-22,y-16),fill="#d9e5ed",width=3)
    if i%6==1:d.ellipse((x+rx-4,y+20,x+rx+9,y+33),fill="#efbb54")
    if i%6==2:d.rectangle((x-130,y+185,x-92,y+207),fill="#efbb54")
    return im

def generate(out):
    require_local_render()
    from PIL import Image, ImageDraw, ImageFont
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    cast=cast_catalog()
    for c in cast:
        name=c["id"]+".png";p=out/name
        portrait(c).save(p)
        c.update(reference_asset=name,reference_sha256=file_hash(p),status="stylized_reference_ready",
                 motion_asset=None,voice_asset=None,commercial_review="pending")
    (out/"cast.json").write_text(json.dumps(cast,indent=2))
    # Visual motion proof, not a speaking avatar or a publishable clip.
    first=cast[0];path=out/"motion-preview.mp4"
    font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",23)
    p=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","540x960","-r","24","-i","-","-vf","scale=1080:1920","-an","-c:v","libx264","-preset","fast","-pix_fmt","yuv420p",str(path)],stdin=subprocess.PIPE)
    try:
        for f in range(120):
            canvas=Image.new("RGB",(540,960),"#102433")
            canvas.paste(portrait(first,f/24,True),(0,180))
            d=ImageDraw.Draw(canvas)
            d.text((270,90),"MF-C001 / MOTION STUDY",font=font,fill="white",anchor="mm")
            d.text((270,780),"Stylized 2D / no lip-sync claim",font=font,fill="#b5d5e3",anchor="mm")
            p.stdin.write(canvas.tobytes())
        p.stdin.close()
        if p.wait(timeout=120):raise RuntimeError("character preview failed")
    except BaseException:
        p.kill();p.wait();raise
    first["motion_asset"]=path.name
    first["motion_sha256"]=file_hash(path)
    (out/"cast.json").write_text(json.dumps(cast,indent=2))
    print(json.dumps({"reference_count":len(cast),"unique_reference_hashes":len({c["reference_sha256"] for c in cast}),
                      "motion_previews":1,"photorealistic":0,"natural_lipsync":0,"voice_assets":0}))
if __name__=="__main__":generate(sys.argv[1] if len(sys.argv)>1 else "studio-output/characters")
