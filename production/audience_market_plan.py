"""Offline organic audience pilot. No network, uploads, scheduling or paid calls."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import argparse, json, math, re
from pathlib import Path

MARKETS=("US","CA","GB","AU")
# Wednesday long first; discovery Shorts follow, each with a distinct lesson.
SLOTS=((2,"long","US","America/New_York",18),
       (3,"short","GB","Europe/London",18),
       (4,"short","US_CA","America/New_York",18),
       (6,"short","AU","Australia/Sydney",18))
ZONES={"istanbul":"Europe/Istanbul","new_york":"America/New_York",
       "los_angeles":"America/Los_Angeles","toronto":"America/Toronto",
       "london":"Europe/London","sydney":"Australia/Sydney"}

def pilot_calendar(start, weeks=4):
    if type(start) is not date or start.weekday()!=0:
        raise ValueError("start must be a Monday date")
    if type(weeks) is not int or not 1<=weeks<=12:
        raise ValueError("weeks must be 1..12")
    out=[]
    for week in range(weeks):
        for day,fmt,market,zone,hour in SLOTS:
            d=start+timedelta(days=week*7+day)
            local=datetime(d.year,d.month,d.day,hour,tzinfo=ZoneInfo(zone))
            utc=local.astimezone(timezone.utc)
            out.append(dict(week=week+1,format=fmt,market_experiment=market,
                utc=utc.isoformat(),local_times={k:utc.astimezone(ZoneInfo(v)).isoformat() for k,v in ZONES.items()},
                status="candidate_only",publish_authorized=False))
    return sorted(out,key=lambda r:r["utc"])

def geography(report):
    """Accept a local YouTube Analytics response; never persist private metrics."""
    headers=[h["name"] for h in report["columnHeaders"]]
    required=("country","views","engagedViews","estimatedMinutesWatched","subscribersGained")
    if len(set(headers))!=len(headers) or not set(required)<=set(headers):
        raise ValueError("missing or duplicate columns")
    if not isinstance(report.get("rows"),list):
        raise ValueError("missing rows")
    seen=set(); data={}
    for row in report["rows"]:
        if len(row)!=len(headers): raise ValueError("row length")
        r=dict(zip(headers,row)); c=r["country"]
        if not isinstance(c,str) or not re.fullmatch("[A-Z]{2}",c) or c in seen:
            raise ValueError("invalid or duplicate country")
        seen.add(c)
        for k in required[1:]:
            n=r[k]
            if n is not None and (type(n) not in (int,float) or not math.isfinite(n) or n<0):
                raise ValueError(k)
        data[c]={k:r[k] for k in required[1:]}
    totals={}
    for k in required[1:]:
        vals=[r[k] for r in data.values()]
        totals[k]=sum(vals) if vals and all(v is not None for v in vals) else None
    targets={}
    for c in MARKETS:
        r=data.get(c)
        targets[c]={"reported":r is not None,**{k:(r[k] if r else None) for k in required[1:]}}
        for k in ("views","estimatedMinutesWatched"):
            denom=totals[k]; value=targets[c][k]
            targets[c][k+"_share_of_reported"]=value/denom if denom and value is not None else None
    return dict(scope="reported rows only; suppressed countries and channel totals unknown",
        start=report.get("startDate"),end=report.get("endDate"),reported_totals=totals,
        target_markets=targets,unidentified_country=data.get("ZZ"),release_authorized=False)

def plan(start,weeks=4):
    p=Path(__file__).resolve().parent
    b=json.loads((p/"studio-budget.json").read_text())
    strategy=json.loads((p/"editorial-strategy-2026-12-07.json").read_text())["audience_strategy"]
    if b.get("monthly_budget_minor")!=0 or b.get("allow_paid") is not False or b.get("allow_unknown_cost") is not False or b.get("allow_auto_upgrade") is not False:
        raise ValueError("zero budget policy required")
    if strategy.get("primary_market")!="US" or set(strategy.get("secondary_markets",[]))!={"CA","GB","AU"} or strategy.get("language")!="en-US":
        raise ValueError("market policy mismatch")
    return dict(status="DRY_RUN_ONLY",publication_hold=True,
        production_capacity_goals={"shorts_per_day":b["shorts_per_day"],"long_per_week":b["long_per_week"]},
        long_runtime_enabled=b["long_enabled"],pilot_targets={"long_per_week":1,"short_per_week":3},
        language="en-US",slots=pilot_calendar(start,weeks),
        measurement_days=[7,28],notes=["Holiday weeks are confounded; do not conclude best time from them.",
        "Pilot targets do not replace capacity goals. No slot is approved or scheduled.",
        "Compare format and age; watch time from analytics is not YPP eligible watch hours."])

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--start",type=date.fromisoformat)
    a.add_argument("--weeks",type=int,default=4)
    a.add_argument("--local-geography",type=Path)
    args=a.parse_args()
    if args.local_geography:
        print(json.dumps(geography(json.loads(args.local_geography.read_text())),indent=2))
    elif args.start:
        print(json.dumps(plan(args.start,args.weeks),indent=2))
    else:
        a.error("supply --start or --local-geography")
