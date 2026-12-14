"""Validate repair sidecar against exact independently decoded narration.
No platform API calls. A subtitle pass never grants publish permission.
"""
import re,math,hashlib
from pathlib import Path
PIN={"package_version":"1.3.0","voice":"en_US-ljspeech-high","model_sha256":"5d4f08ba6a2a48c44592eed3ce56bf85e9de3dd4e20df90541ae68a8310c029a","model_card_sha256":"289f7421072d689a3d91f6c632f486af46f9b8b04417536104a4ea667b8a394b","config_sha256":"7e1f4634af596d83cca997fb7a931ba80b70f8a316a2655ee69c55365e0ace14"}
def words(s):return re.findall(r"[a-z0-9]+",s.casefold())
def millis(s):
    h,m,sec,ms=map(int,re.fullmatch(r"(\d{2}):(\d{2}):(\d{2}),(\d{3})",s).groups())
    if m>=60 or sec>=60:raise ValueError("invalid timestamp")
    return ((h*60+m)*60+sec)*1000+ms
def audit(srt,plan,asr):
    findings=[];cues=[];last=0;number=1
    if any(asr.get("provenance",{}).get(k)!=v for k,v in PIN.items()):findings.append("voice provenance mismatch")
    if asr.get("source_video_sha256")!=plan.get("source_sha256"):findings.append("wrong source")
    scenes=asr.get("scenes",[]);narr=plan.get("narration",[]);ends=plan.get("scene_ends",[])
    if len(scenes)!=4 or len(narr)!=4 or len(ends)!=4:findings.append("incomplete scene coverage")
    else:
        start=0
        for j,(r,n,end) in enumerate(zip(scenes,narr,ends),1):
            if r.get("scene")!=j or r.get("start")!=start or r.get("end")!=end:findings.append(f"scene {j} timeline mismatch")
            if words(r.get("expected",""))!=words(n) or words(r.get("actual",""))!=words(n):findings.append(f"scene {j} transcript mismatch")
            start=end
    for block in re.split(r"\n\s*\n",srt.replace("\r\n","\n").strip()):
        try:
            index,timing,*lines=block.splitlines()
            if int(index)!=number:raise ValueError("cue index")
            a,b=map(millis,timing.split(" --> "))
            text=" ".join(x.strip() for x in lines).strip()
            if not text or a<last or b-a<300 or b>round(plan["duration"]*1000):raise ValueError("cue timeline")
            if len(text)*1000>20*(b-a):findings.append(f"cue {number} exceeds 20 cps")
            cues.append(text);last=b;number+=1
        except (ValueError,TypeError,AttributeError,KeyError):findings.append(f"invalid cue {number}");break
    if words(" ".join(cues))!=words(" ".join(narr)):findings.append("subtitle text differs from approved script")
    return {"status":"PASS" if not findings else "BLOCK","findings":findings,"cue_count":len(cues),"srt_sha256":hashlib.sha256(srt.encode()).hexdigest(),"publish_allowed":False,"scope":"technical sidecar and exact scene transcript consistency only"}
