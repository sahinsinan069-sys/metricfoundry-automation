"""Evidence-aware scoring and cohort learning. Missing is not zero."""
import math
from statistics import median
WEIGHTS = {"demand":15,"trend_growth":12,"interest":10,"competition_opportunity":10,
           "originality":13,"follow_conversion":10,"share_potential":10,"shelf_life":8,
           "cost_efficiency":7,"advertiser_suitability":5}
WINDOWS = (1,6,24,48,72,168,720)
def unit(v):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0 <= v <= 100:
        raise ValueError("Expected finite score in 0..100")
    return v
def score(evidence, policy_ok, minimum_coverage=.7):
    if policy_ok is not True:
        return {"status":"blocked","score":None,"coverage":0,"missing":list(WEIGHTS)}
    used={}
    for key, weight in WEIGHTS.items():
        item=evidence.get(key)
        if item is None: continue
        if not isinstance(item,dict) or not item.get("source") or not item.get("observed_at"):
            raise ValueError("Evidence must carry source and observation timestamp")
        if item.get("kind") not in ("observed","editorial_estimate"):
            raise ValueError("Evidence kind required")
        used[key]=(unit(item["value"]),weight,item["kind"])
    w=sum(x[1] for x in used.values())
    coverage=w/100
    return {"status":"rankable" if coverage>=minimum_coverage else "insufficient_evidence",
            "score":round(sum(v*weight for v,weight,_ in used.values())/w,2) if w and coverage>=minimum_coverage else None,
            "coverage":coverage,"observed_weight":sum(weight for _,weight,k in used.values() if k=="observed")/100,
            "missing":[k for k in WEIGHTS if k not in used]}
def learn(rows, min_posts=5, min_views=1000):
    """Same platform, channel, format and elapsed window only; no causal claim."""
    cohorts={}
    seen=set()
    for r in rows:
        if not r.get("video_id") or r.get("window_hours") not in WINDOWS: continue
        identity=(r.get("platform"),r["video_id"],r["window_hours"])
        if identity in seen: raise ValueError("duplicate snapshot")
        seen.add(identity)
        vals=(r.get("views"),r.get("shares"),r.get("follows"))
        if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or x<0 for x in vals): continue
        views,shares,follows=vals
        if views<=0 or shares>views or follows>views: continue
        key=(r.get("platform"),r.get("channel"),r.get("format"),r["window_hours"],r.get("variant"))
        cohorts.setdefault(key,[]).append((views,(shares+follows)/views))
    return [{"cohort":list(k),"posts":len(v),"views":sum(x[0] for x in v),
            "median_share_follow_rate":median(x[1] for x in v),
            "status":"provisional" if len(v)>=min_posts and sum(x[0] for x in v)>=min_views else "insufficient_sample"}
            for k,v in sorted(cohorts.items(),key=lambda x:str(x[0]))]
def allocation(qualified):
    return {"proven":70,"promising":20,"experimental":10} if qualified else {"proven":0,"promising":50,"experimental":50}
