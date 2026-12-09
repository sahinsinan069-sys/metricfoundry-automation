"""Offline scoring; no fabricated trends or paid requests."""
import math
WEIGHTS={"demand":25,"growth":15,"competition_opportunity":15,"originality":15,"audience_fit":20,"longevity":10}
def score_idea(idea):
    if idea.get("policy_pass") is not True or idea.get("cost_minor") != 0:
        return {"eligible":False,"score":None}
    observed={}
    for key,weight in WEIGHTS.items():
        item=idea.get("evidence",{}).get(key)
        if not item or not item.get("source") or not item.get("observed_at"):
            continue
        v=item.get("value")
        if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=100:
            raise ValueError(key)
        observed[key]=(v,weight)
    coverage=sum(w for v,w in observed.values())
    return {"eligible":True,"score":round(sum(v*w for v,w in observed.values())/coverage,2) if coverage else None,"coverage_percent":coverage,"missing":sorted(set(WEIGHTS)-set(observed))}
def learn(rows):
    groups={}
    for r in rows:
        if r.get("age_hours")!=72 or r.get("engaged_views",0)<100: continue
        retention=r.get("average_view_percentage")
        if type(retention) not in (int,float) or not math.isfinite(retention) or retention<0: continue
        groups.setdefault((r["channel"],r["format"],r["niche"]),[]).append(retention)
    return [{"channel":k[0],"format":k[1],"niche":k[2],"samples":len(v),"mean_retention":round(sum(v)/len(v),2),"decision":"candidate_for_controlled_test" if len(v)>=5 else "insufficient_data"} for k,v in sorted(groups.items())]
