"""Original engineering schematics + local Piper narration. Output is NOT an editorial approval."""
import json, math, subprocess, io, wave, hashlib
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from piper import PiperVoice
from caption_timing import groups, allocate, fit_audio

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
    elif topic=="rack-pinion-steering":
        txt(d,270,225,"ROTARY INPUT",19,CYAN)
        a=math.sin(t*1.15)*.6
        cx,cy=270,335
        d.ellipse((cx-54,cy-54,cx+54,cy+54),fill="#42586a",outline=STEEL,width=4)
        for j in range(12):
            angle=a+j*math.pi/6
            d.line((cx+48*math.cos(angle),cy+48*math.sin(angle),cx+62*math.cos(angle),cy+62*math.sin(angle)),fill=STEEL,width=9)
        d.line((cx,cy,cx+42*math.cos(a),cy+42*math.sin(a)),fill=CYAN,width=5)
        d.line((270,254,270,281),fill=STEEL,width=12)
        shift=int(-a*58)
        x=95+shift
        d.rectangle((x,399,x+350,430),fill="#42586a",outline=STEEL,width=3)
        for k in range(16): d.rectangle((x+k*22,389,x+k*22+10,401),fill=STEEL)
        txt(d,270,460,"TOOTHED RACK",19,WHITE,True)
        arrow(d,(270,490),(270-80 if math.cos(t*1.15)>0 else 350,490),ORANGE)
        for side,wx in ((-1,100),(1,440)):
            end=(wx,592)
            turn=-a*.65
            arm=(wx+int(26*math.cos(turn)),592+int(26*math.sin(turn)))
            d.line((x if side<0 else x+350,420,*arm),fill=STEEL,width=8)
            # Fixed wheel pivot; angle changes with rack travel.
            corners=[(wx+dx*math.cos(turn)-dy*math.sin(turn),592+dx*math.sin(turn)+dy*math.cos(turn)) for dx,dy in ((-25,-38),(25,-38),(25,38),(-25,38))]
            d.polygon(corners,fill="#35495c",outline=CYAN,width=3)
            d.ellipse((wx-4,588,wx+4,596),fill=ORANGE)
        txt(d,270,665,"STEERING LINKS / ROAD WHEELS",17)
    elif topic=="ball-screws":
        txt(d,270,225,"SCREW AND NON-ROTATING NUT",18,CYAN)
        d.rounded_rectangle((65,362,475,425),radius=20,fill="#42586a",outline=STEEL,width=3)
        phase=int(75*math.sin(t*.8))%35
        for x in range(43+phase,475,35):
            if 65<=x<=442: d.line((x,420,x+30,368),fill=STEEL,width=4)
        nx=270+int(75*math.sin(t*.8))
        d.rounded_rectangle((nx-90,330,nx+90,462),radius=13,outline=CYAN,width=5)
        for j in range(5):
            x=nx-70+int((j*28+t*45)%140)
            d.ellipse((x-7,355,x+7,369),fill=ORANGE)
            d.ellipse((x-7,418,x+7,432),fill=ORANGE)
        txt(d,270,300,"NUT TRAVELS ALONG SHAFT",17)
        arrow(d,(270,482),(350 if math.cos(t*.8)>0 else 190,482),ORANGE)
        txt(d,270,530,"BALL RETURN • SIMPLIFIED",18,CYAN)
        d.rounded_rectangle((145,560,395,650),radius=45,outline=STEEL,width=5)
        for j in range(8):
            a=t*2+j*math.pi/4
            x=270+110*math.cos(a);y=605+40*math.sin(a)
            d.ellipse((x-8,y-8,x+8,y+8),fill=ORANGE)
        txt(d,270,685,"ROLLING BALLS RECIRCULATE",18)
    elif topic=="solenoid-valves":
        txt(d,270,220,"NORMALLY CLOSED • DIRECT ACTING",17,CYAN)
        energized=i==2
        lift=48*min(1,p*3) if energized else 0
        d.rounded_rectangle((145,260,395,452),radius=20,outline=STEEL,width=4)
        for x in (168,335):
            for y in range(290,421,17):
                d.rounded_rectangle((x,y,x+37,y+10),radius=4,fill=ORANGE if energized else "#526779")
        txt(d,270,275,"COIL",17)
        spring=[(270,294)]
        for j in range(8): spring.append((250 if j%2==0 else 290,305+j*(10-lift/16)))
        spring.append((270,390-lift))
        d.line(spring,fill=STEEL,width=4)
        d.rectangle((250,390-lift,290,506-lift),fill=STEEL)
        d.rounded_rectangle((230,500-lift,310,516-lift),radius=6,fill=ORANGE)
        d.rectangle((60,516,480,610),fill="#25384a",outline=STEEL,width=4)
        d.line((65,555,230,555,230,516),fill=CYAN,width=24)
        d.line((310,516,310,580,475,580),fill=CYAN if energized else "#42586a",width=24)
        if energized:
            d.line((230,516,230,490,310,490,310,516),fill=CYAN,width=10)
            arrow(d,(350,580),(460,580))
        else: d.line((230,516,310,516),fill=ORANGE,width=7)
        txt(d,105,635,"INLET",17);txt(d,435,635,"OUTLET",17)
        txt(d,270,683,"OPEN / COIL ON" if energized else "CLOSED / COIL OFF",20,ORANGE if energized else WHITE,True)
    elif topic=="worm-gears":
        txt(d,270,221,"CROSSED AXES • SIDE VIEW",18,CYAN)
        cx,cy=270,485;radius=98
        ang=t*.16
        d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill="#42586a",outline=STEEL,width=4)
        for j in range(32):
            a=j*math.pi/16+ang
            d.line((cx+radius*.94*math.cos(a),cy+radius*.94*math.sin(a),cx+(radius+8)*math.cos(a),cy+(radius+8)*math.sin(a)),fill=STEEL,width=7)
        d.ellipse((cx-26,cy-26,cx+26,cy+26),fill=BG,outline=CYAN,width=4)
        d.line((cx,cy,cx+68*math.cos(ang),cy+68*math.sin(ang)),fill=ORANGE,width=4)
        d.rounded_rectangle((83,337,457,391),radius=14,fill="#41586b",outline=STEEL,width=4)
        offset=int(t*55)%25
        for x in range(68+offset,440,25):
            if x>=83:d.line((x,387,x+17,341),fill=CYAN,width=5)
        txt(d,270,307,"WORM / INPUT SHAFT",18)
        txt(d,270,609,"WORM WHEEL / OUTPUT",18)
        txt(d,270,660,"CONDITIONAL BACKDRIVE RESISTANCE" if i==3 else "SLOWER OUTPUT (ILLUSTRATIVE)",16,ORANGE)
    elif topic=="cam-followers":
        txt(d,270,220,"ECCENTRIC CAM • FLAT FOLLOWER",18,CYAN)
        # A circular eccentric cam with a flat translating follower. Tangency
        # remains exact for every angle, unlike an arbitrary moving lobe.
        a=(math.pi/2+math.pi*p) if i==1 else (3*math.pi/2+math.pi*p) if i==2 else t*2
        cx,cy=270,530
        ex=cx+36*math.cos(a);ey=cy+36*math.sin(a);R=87
        d.ellipse((ex-R,ey-R,ex+R,ey+R),fill="#42586a",outline=CYAN,width=5)
        d.ellipse((cx-12,cy-12,cx+12,cy+12),fill=BG,outline=STEEL,width=3)
        d.line((cx,cy,ex,ey),fill=ORANGE,width=4)
        y=ey-R
        d.rectangle((200,y-12,340,y),fill=ORANGE)
        d.rectangle((261,295,279,y-12),fill=STEEL)
        d.line((230,280,310,280),fill=STEEL,width=6)
        spring=[(270,280)]
        span=max(15,y-12-280)
        for j in range(1,11): spring.append((248 if j%2 else 292,280+j*span/11))
        spring.append((270,y-12));d.line(spring,fill=STEEL,width=3)
        arrow(d,(390,420),(390,370 if math.cos(a)<0 else 470),ORANGE)
        txt(d,270,255,"SPRING KEEPS CONTACT",17)
        txt(d,270,671,"PROFILE CONTROLS LIFT",18)
    elif topic=="universal-joints":
        if i==3:
            txt(d,270,224,"MATCHED DOUBLE CARDAN",20,CYAN)
            d.line((55,410,155,410),fill=STEEL,width=20)
            d.line((174,400,345,309),fill=STEEL,width=20)
            d.line((365,299,485,299),fill=STEEL,width=20)
            for x,y in [(164,405),(355,304)]:
                d.ellipse((x-19,y-19,x+19,y+19),fill=BG,outline=CYAN,width=5)
                d.line((x-12,y,x+12,y),fill=ORANGE,width=5)
                d.line((x,y-12,x,y+12),fill=ORANGE,width=5)
            txt(d,110,450,"INPUT",16)
            txt(d,430,263,"OUTPUT",16)
            txt(d,270,475,"EQUAL ANGLES / CORRECT PHASING",16,CYAN)
            left,right,mid=76,465,565
            d.line((left,mid,right,mid),fill=CYAN,width=4)
            x=left+(right-left)*((t*2)%(2*math.pi))/(2*math.pi)
            d.ellipse((x-6,mid-6,x+6,mid+6),fill=ORANGE)
            txt(d,270,638,"CONSTANT FINAL OUTPUT SPEED",17)
            txt(d,270,680,"IDEAL MATCHED GEOMETRY",16,ORANGE)
            return
        txt(d,270,224,"CONCEPTUAL CARDAN JOINT",20,CYAN)
        angle=math.radians(28)
        center=(270,392)
        d.line((78,392,236,392),fill=STEEL,width=23)
        end=(455,392-185*math.tan(angle))
        d.line((304,374,*end),fill=STEEL,width=23)
        d.line((230,392,250,362),fill=CYAN,width=9);d.line((230,392,250,422),fill=CYAN,width=9)
        d.line((310,370,291,350),fill=ORANGE,width=9);d.line((310,370,291,409),fill=ORANGE,width=9)
        d.line((250,362,291,409),fill=STEEL,width=9);d.line((250,422,291,350),fill=STEEL,width=9)
        d.ellipse((261,378,279,396),fill=ORANGE)
        txt(d,112,345,"INPUT",17,CYAN);txt(d,440,268,"OUTPUT",17,ORANGE)
        txt(d,270,470,"SPEED RATIO DURING A TURN",17)
        left,right=76,465;mid=565
        d.line((left,mid,right,mid),fill=STEEL,width=2)
        pts=[]
        c=math.cos(angle)
        for k in range(121):
            phase=k*2*math.pi/120
            ratio=c/(1-math.sin(angle)**2*math.cos(phase)**2)
            pts.append((left+(right-left)*k/120,mid-(ratio-1)*190))
        d.line(pts,fill=ORANGE,width=4)
        phase=(t*2)%(2*math.pi);x=left+(right-left)*phase/(2*math.pi);ratio=c/(1-math.sin(angle)**2*math.cos(phase)**2);y=mid-(ratio-1)*190
        d.ellipse((x-6,y-6,x+6,y+6),fill=CYAN)
        txt(d,270,637,"CONSTANT INPUT / VARYING OUTPUT",16)
        txt(d,270,680,"MATCHED DOUBLE JOINTS CAN CANCEL" if i==3 else "SINGLE JOINT AT AN ANGLE",15,ORANGE)
    elif topic=="check-valves":
        txt(d,270,220,"SPRING LOADED DISC VALVE",18,CYAN)
        lift=0 if i==0 else 54*min(1,p*2) if i==1 else 54 if i==2 else 54*max(0,1-p*2)
        d.rounded_rectangle((55,335,485,570),radius=26,outline=STEEL,width=7)
        d.line((60,385,182,385,215,430),fill=STEEL,width=8)
        d.line((60,520,182,520,215,475),fill=STEEL,width=8)
        d.line((215,430,215,475),fill=ORANGE,width=6)
        dx=215+lift
        d.rounded_rectangle((dx-5,408,dx+14,497),radius=5,fill=ORANGE,outline=STEEL,width=2)
        d.line((dx+14,453,420,453),fill=STEEL,width=5)
        spring=[(dx+17,453)]
        for j in range(1,13):spring.append((dx+17+(420-dx-17)*j/13,435 if j%2 else 471))
        spring.append((420,453));d.line(spring,fill=STEEL,width=4)
        if lift>18:
            for y in (405,502):arrow(d,(72,y),(160,y));arrow(d,(326,y),(465,y))
            txt(d,270,615,"OPEN • FORWARD FLOW",19,CYAN,True)
        else:
            arrow(d,(450,453),(380,453),ORANGE);txt(d,270,615,"CLOSED • REVERSE FLOW BLOCKED",17,ORANGE,True)
        txt(d,110,310,"INLET",17);txt(d,430,310,"OUTLET",17)
        txt(d,270,675,"SCHEMATIC • NOT TO SCALE",17)
    elif topic=="ratchet-mechanisms":
        txt(d,270,220,"DRIVE AND HOLDING PAWLS",18,CYAN)
        cycle=t%2.4;step=math.floor(t/2.4)
        if i==1: cycle=1.2*p;step=0
        elif i==2: cycle=1.2+1.2*p;step=0
        a=(step+min(1,cycle/1.2))*math.pi/6
        cx,cy=270,510;pts=[]
        for k in range(12):
            theta=a+k*math.pi/6
            for r,off in [(88,0),(110,.36),(88,.50)]:
                pts.append((cx+r*math.cos(theta+off),cy+r*math.sin(theta+off)))
        d.polygon(pts,fill="#42586a",outline=STEEL,width=3)
        d.ellipse((cx-25,cy-25,cx+25,cy+25),fill=BG,outline=CYAN,width=4)
        d.line((cx,cy,cx+60*math.cos(a),cy+60*math.sin(a)),fill=CYAN,width=4)
        armangle=-math.pi/2+.48*(min(1,cycle/1.2) if cycle<1.2 else max(0,2-cycle/1.2))
        px=cx+155*math.cos(armangle);py=cy+155*math.sin(armangle)
        tx=cx+108*math.cos(armangle);ty=cy+108*math.sin(armangle)
        d.line((cx,cy,px,py),fill=STEEL,width=8)
        d.polygon([(px-11,py-9),(px+12,py-9),(tx,ty)],fill=ORANGE)
        d.polygon([(408,520),(408,547),(cx+105,cy+16)],fill=CYAN)
        txt(d,270,285,"DRIVING LEVER / PAWL",17,ORANGE,True)
        txt(d,270,320,"DRIVE STROKE" if i==1 else "WHEEL HELD / LEVER RETURNS" if i==2 else "STEP-BY-STEP MOTION",16,CYAN)
        txt(d,270,660,"HOLDING PAWL LIMITS REVERSE MOTION",16,CYAN)
    elif topic=="geneva-drive":
        txt(d,270,220,"EXTERNAL FOUR-SLOT GENEVA",18,CYAN)
        # Four-slot external Geneva: pin radius = centre distance / sqrt(2).
        # Output orientation follows pin bearing during engagement; dwell otherwise.
        x1,x2,y=145,345,470;cd=x2-x1;rad=cd/math.sqrt(2)
        phase=(t*1.7+math.pi)%(2*math.pi)-math.pi
        rev=math.floor((t*1.7+math.pi)/(2*math.pi))
        # Keep each teaching scene synchronized with the narrated event.
        if i==1: phase=-math.pi/4-.35+.35*p;rev=0
        elif i==2: phase=-math.pi/4+(math.pi/2)*p;rev=0
        elif i==3: phase=math.pi/4+.02+(math.pi-math.pi/4-.04)*p;rev=0
        clamp=max(-math.pi/4,min(math.pi/4,phase))
        bearing=math.atan2(rad*math.sin(clamp),rad*math.cos(clamp)-cd)
        if bearing<0:bearing+=2*math.pi
        wheel_angle=bearing-rev*math.pi/2
        d.ellipse((x1-50,y-50,x1+50,y+50),fill="#42586a",outline=STEEL,width=4)
        px=x1+rad*math.cos(phase);py=y+rad*math.sin(phase)
        d.line((x1,y,px,py),fill=ORANGE,width=9)
        d.ellipse((x2-137,y-137,x2+137,y+137),fill="#42586a",outline=STEEL,width=4)
        for k in range(4):
            a=wheel_angle+k*math.pi/2
            d.line((x2+27*math.cos(a),y+27*math.sin(a),x2+142*math.cos(a),y+142*math.sin(a)),fill=BG,width=18)
        d.ellipse((x2-22,y-22,x2+22,y+22),fill=BG,outline=CYAN,width=4)
        d.ellipse((px-7,py-7,px+7,py+7),fill=ORANGE)
        txt(d,125,286,"DRIVER",17,ORANGE,True);txt(d,395,286,"SLOTTED WHEEL",17,CYAN,True)
        txt(d,270,651,"INDEXING" if abs(phase)<=math.pi/4 else "DWELL",21,CYAN,True)
        txt(d,270,685,"LOCKING SURFACE OMITTED IN DIAGRAM",15)
    elif topic=="spur-gears":
        txt(d,270,230,"EXTERNAL GEAR PAIR",19,CYAN)
        # Conceptual tooth profiles, correct pitch-radius / angular speed ratio.
        cy=455
        for cx,r,n,a,col in [(150,60,12,t*2.0,ORANGE),(330,120,24,-t+math.pi/24,CYAN)]:
            pts=[]
            for j in range(n):
                for frac,rr in [(0,r-7),(.15,r+6),(.55,r+6),(.72,r-7)]:
                    th=a+(j+frac)*2*math.pi/n
                    pts.append((cx+rr*math.cos(th),cy+rr*math.sin(th)))
            d.polygon(pts,fill="#42586a",outline=STEEL,width=3)
            d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=col,width=2)
            d.ellipse((cx-15,cy-15,cx+15,cy+15),fill=BG,outline=STEEL,width=4)
            d.line((cx,cy,cx+(r-12)*math.cos(a),cy+(r-12)*math.sin(a)),fill=col,width=6)
        txt(d,150,310,"DRIVER",18,ORANGE,True);txt(d,350,285,"DRIVEN",18,CYAN,True)
        txt(d,150,600,"12 TEETH",18,ORANGE);txt(d,330,600,"24 TEETH",18,CYAN)
        txt(d,270,650,"OPPOSITE ROTATION • 2:1 REDUCTION",16,WHITE,True)
        txt(d,270,682,"IDEAL PITCH RATIO • SCHEMATIC",15,STEEL)
    elif topic=="belt-drives":
        txt(d,270,225,"OPEN FRICTION BELT",19,CYAN)
        c1,c2,y=125,365,455;r1,r2=60,100
        # External common tangent normals and arcs, no-crossing belt.
        nx=(r1-r2)/(c2-c1);ny=math.sqrt(1-nx*nx);theta=math.atan2(ny,nx)
        top=-theta;bottom=theta
        p1=(c1+r1*nx,y-r1*ny);p2=(c2+r2*nx,y-r2*ny)
        p3=(c2+r2*nx,y+r2*ny);p4=(c1+r1*nx,y+r1*ny)
        path=[p1,p2]+[(c2+r2*math.cos(top+(bottom-top)*j/80),y+r2*math.sin(top+(bottom-top)*j/80)) for j in range(1,81)]+[p4]+[(c1+r1*math.cos(bottom+(2*math.pi+top-bottom)*j/60),y+r1*math.sin(bottom+(2*math.pi+top-bottom)*j/60)) for j in range(1,61)]
        path.append(p1)
        for cx,r,col in [(c1,r1,ORANGE),(c2,r2,CYAN)]:
            d.ellipse((cx-r,y-r,cx+r,y+r),fill="#42586a",outline=STEEL,width=4)
            a=t*140/r
            d.line((cx,y,cx+(r-12)*math.cos(a),y+(r-12)*math.sin(a)),fill=col,width=7)
            d.ellipse((cx-12,y-12,cx+12,y+12),fill=BG,outline=STEEL,width=3)
        d.line(path,fill=ORANGE if i==3 else STEEL,width=11,joint="curve")
        lens=[0.0]
        for a,b in zip(path,path[1:]):lens.append(lens[-1]+math.dist(a,b))
        for k in range(12):
            dist=(k*lens[-1]/12+t*140)%lens[-1]
            j=next(j for j in range(1,len(lens)) if lens[j]>=dist)
            a,b=path[j-1],path[j];f=(dist-lens[j-1])/max(.00001,lens[j]-lens[j-1])
            x=a[0]+f*(b[0]-a[0]);yy=a[1]+f*(b[1]-a[1])
            d.ellipse((x-4,yy-4,x+4,yy+4),fill=CYAN)
        txt(d,c1,320,"DRIVER",18,ORANGE,True);txt(d,c2,300,"DRIVEN",18,CYAN,True)
        txt(d,c1,600,"FASTER",18,ORANGE);txt(d,c2,600,"SLOWER",18,CYAN)
        txt(d,270,650,"SAME ROTATION DIRECTION",18,WHITE,True)
        txt(d,270,685,"IDEAL NO-SLIP MOTION",16,STEEL)
    elif topic=="lead-screws":
        txt(d,270,225,"ROTATING SHAFT / GUIDED NUT",17,CYAN)
        # Travel and rotation reverse together; cyclic movement is illustrative.
        pos=[180,180+150*p,330-150*p,180+150*p][i]
        phase=(pos-180)*math.pi/18
        d.rounded_rectangle((62,392,478,443),radius=18,fill="#42586a",outline=STEEL,width=4)
        for j in range(25):
            x=70+18*j+(phase*18/(2*math.pi))%18
            if x<460:d.line((x,438,x+13,397),fill=STEEL,width=3)
        d.rounded_rectangle((int(pos)-39,365,int(pos)+39,470),radius=8,fill="#34495b",outline=CYAN,width=5)
        d.line((90,520,450,520),fill=STEEL,width=8)
        d.line((pos,470,pos,520),fill=CYAN,width=10)
        txt(d,270,550,"ANTI-ROTATION GUIDE",17)
        txt(d,270,312,"THREADED SHAFT",19,WHITE,True)
        txt(d,pos,487,"NUT",17,ORANGE,True)
        if i in (1,2,3):
            arrow(d,(270,606),(185 if i==2 else 355,606),ORANGE)
            txt(d,270,650,"REVERSE TRAVEL" if i==2 else "LINEAR TRAVEL",20,CYAN,True)
        else:txt(d,270,640,"SCREW + NUT",21,CYAN,True)
        if i==3:txt(d,270,685,"LEAD = TRAVEL PER TURN",17)
    elif topic=="pneumatic-cylinders":
        txt(d,270,225,"DOUBLE ACTING AIR CYLINDER",18,CYAN)
        x=int([170,170+110*p,280-110*p,170+110*p][i])
        d.rounded_rectangle((65,360,365,520),radius=20,fill="#35495c",outline=STEEL,width=5)
        d.rectangle((75,375,x-9,505),fill="#197d9a" if i in (1,3) else "#27394b")
        d.rectangle((x+9,375,355,505),fill="#197d9a" if i==2 else "#27394b")
        d.rectangle((x-9,375,x+9,505),fill=ORANGE)
        d.rectangle((359,417,371,461),fill=STEEL)
        # Fixed rod length crosses the end seal at every piston position.
        d.rectangle((x+9,428,x+230,449),fill=STEEL)
        d.rectangle((x+224,425,x+230,452),fill=WHITE)
        d.line((110,520,110,595),fill=CYAN,width=10)
        d.line((335,520,335,595),fill=CYAN,width=10)
        txt(d,110,620,"PORT A",18);txt(d,335,620,"PORT B",18)
        if i in (1,3):
            arrow(d,(110,578),(110,532));arrow(d,(335,532),(335,578),ORANGE);arrow(d,(260,300),(340,300))
        elif i==2:
            arrow(d,(335,578),(335,532));arrow(d,(110,532),(110,578),ORANGE);arrow(d,(340,300),(260,300))
        txt(d,270,665,["PISTON / ROD","AIR IN A • EXHAUST B","AIR IN B • EXHAUST A","VALVE DIRECTS THE AIR"][i],17,CYAN,True)
    elif topic=="hydraulic-accumulators":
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
    else:
        raise ValueError("No diagram registered for "+topic)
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
        captions=groups(sentence,max_words=5,max_chars=42)
        audio=fit_audio(audio,rate,captions)
        audio=np.concatenate([audio,np.zeros(int(rate*.12),dtype=np.float32)])
        start=total;total+=len(audio)/rate;parts.append(audio);ends.append(total)
        cues.extend(allocate(captions,start,total-start))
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
    scenes=[]
    for i,(title,narration) in enumerate(data["scenes"]):
        start=ends[i-1] if i else 0
        scenes.append({"id":f"s{i+1}","duration":ends[i]-start,"narration":narration,"type":"topic_diagram","data":{"label":title,"topic":topic}})
    (out/"scenario.json").write_text(json.dumps({"video_id":topic,"format":"short","scenes":scenes},indent=2))
    (out/"render_manifest.json").write_text(json.dumps({"video_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"scope":"renderer declaration; not pixel-level semantic proof","scenes":[{"id":sc["id"],"start":ends[i-1] if i else 0,"end":ends[i],"elements":[{"type":"diagram","topic":topic,"label":data["scenes"][i][0]}]} for i,sc in enumerate(scenes)]},indent=2))
    print("Rendered candidate, editorial review required",topic,total)
