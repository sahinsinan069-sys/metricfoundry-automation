"""Offline, source-aware plan/report CLI. Inputs stay private; no upload or network."""
import argparse,html,json
from datetime import datetime
from pathlib import Path
from .catalog import CHANNELS
from .intelligence import score,learn,allocation
from .editorial import slots,dashboard
def normalize(s):return " ".join(s.casefold().split())
def build_plan(data,now):
    previous={normalize(x) for x in data.get("used_topics",[])}
    used_sources=set(data.get("used_source_ids",[]))
    candidates=[]
    for c in data.get("candidates",[]):
        channel=c.get("channel","MetricFoundry")
        niche=c.get("niche")
        if channel not in CHANNELS or not CHANNELS[channel]["active"] or niche not in CHANNELS[channel]["niches"]:continue
        topic=normalize(c["topic"]);src=c.get("source_id")
        if topic in previous or (src and src in used_sources):continue
        s=score(c.get("evidence",{}),c.get("policy_ok"))
        if s["status"]=="rankable":candidates.append((s["score"],topic,src,c,s))
    schedule=slots(now,data.get("occupied_slots",[]))
    result=[]
    for _,topic,src,c,s in sorted(candidates,key=lambda x:(-x[0],x[1])):
        if topic in previous or (src and src in used_sources):continue
        if len(result)==len(schedule):break
        previous.add(topic)
        if src:used_sources.add(src)
        result.append({"topic":c["topic"],"source_id":src,"niche":c["niche"],"slot":schedule[len(result)],
                       "status":"planned_not_rendered","ranking":s})
    return result
def report(data):
    cohorts=learn(data.get("snapshots",[]))
    provisional=any(x["status"]=="provisional" for x in cohorts)
    return {"dashboard":dashboard(data.get("posts",[])),"cohorts":cohorts,
            "allocation_recommendation":allocation(provisional),"data_source":data.get("data_source"),
            "note":"No platform API queried; metrics not in input remain unknown."}
def write_html(out,r):
    def safe(x):return html.escape(str(x))
    counts=r["dashboard"]["counts"]; max_count=max([1,*counts.values()])
    rows="".join(f"<div class='row'><span>{safe(k)}</span><div class='bar' style='width:{100*v/max_count:.1f}%'></div><b>{v}</b></div>" for k,v in counts.items())
    cohorts="".join(f"<tr><td>{safe(c['cohort'])}</td><td>{c['posts']}</td><td>{c['views']}</td><td>{safe(c['status'])}</td></tr>" for c in r["cohorts"])
    doc="""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Studio V4 / offline report</title><style>body{background:#102433;color:#e5f3fa;font:16px system-ui;max-width:900px;margin:auto;padding:24px}.row{display:grid;grid-template-columns:160px 1fr 40px;gap:8px;align-items:center;margin:12px 0}.bar{height:13px;background:#55b5ca;border-radius:4px}table{border-collapse:collapse;width:100%}td,th{padding:8px;text-align:left;border-bottom:1px solid #456}p{color:#bcd2df}</style>"""
    doc+="<h1>METRICFOUNDRY / TikTok V4</h1><p>Offline input; delivered does not mean public verified. Unknown metrics are not zero.</p><h2>Publication states</h2>"+rows+"<h2>Cohorts</h2><table><tr><th>Cohort</th><th>Posts</th><th>Views</th><th>Status</th></tr>"+cohorts+"</table>"
    doc+="<p>Qualified views / watch time / followers / revenue: not available from this report.</p>"
    Path(out).write_text(doc)
def main():
    p=argparse.ArgumentParser();p.add_argument("input");p.add_argument("output");p.add_argument("--now")
    args=p.parse_args();data=json.loads(Path(args.input).read_text())
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    now=datetime.fromisoformat(args.now) if args.now else datetime.now().astimezone()
    r=report(data);r["plan"]=build_plan(data,now)
    (out/"report.json").write_text(json.dumps(r,indent=2));write_html(out/"dashboard.html",r)
if __name__=="__main__":main()
