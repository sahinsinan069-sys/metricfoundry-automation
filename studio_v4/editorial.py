"""Scene contracts and platform-specific, nonpublishing production plans."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from .catalog import CHANNELS
def slots(now,occupied=()):
    if now.tzinfo is None: raise ValueError("timezone required")
    tz=ZoneInfo("Europe/Istanbul")
    local=now.astimezone(tz)
    normalized=set()
    for value in occupied:
        dt=datetime.fromisoformat(value.replace("Z","+00:00"))
        if dt.tzinfo is None:raise ValueError("occupied slot timezone required")
        normalized.add(dt.astimezone(tz).isoformat())
    occupied=normalized
    result=[]
    for offset in range(4):
        d=local.date()+timedelta(days=offset)
        for h in (14,19,23):
            dt=datetime(d.year,d.month,d.day,h,tzinfo=tz)
            if dt>local+timedelta(minutes=30) and dt.isoformat() not in occupied: result.append(dt.isoformat())
    return result[:3]
def storyboard(topic,scenes,channel="MetricFoundry",niche="engineering",fiction=False):
    if channel not in CHANNELS or not CHANNELS[channel]["active"] or niche not in CHANNELS[channel]["niches"]:
        raise ValueError("channel/niche not active")
    if len(scenes)<3: raise ValueError("three scene beats required")
    required=("narration","visual","camera","motion","sound","source")
    for s in scenes:
        if any(not isinstance(s.get(k),str) or not s[k].strip() for k in required): raise ValueError("incomplete scene")
        if not fiction and s["source"]=="fiction": raise ValueError("source required for factual scenes")
    return {"topic":topic,"channel":channel,"niche":niche,"fiction":fiction,"scenes":scenes,
            "platform":"TIKTOK","aspect":"9:16","language":"en","status":"planned_not_rendered",
            "target_seconds":[25,45],"long_test_seconds":[65,90],"cta":"Follow for more engineering."}
def dashboard(rows):
    states=("planned","rendered","technical_pass","human_review_required","draft","scheduled","delivered","public_verified","failed")
    return {"counts":{s:sum(r.get("state")==s for r in rows) for s in states},
            "views":None,"qualified_views":None,"watch_time":None,"followers":None,"revenue":None,
            "note":"Unknown metrics are not zero; delivered is not independently public verified."}
