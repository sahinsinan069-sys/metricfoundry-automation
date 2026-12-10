"""Report actionable short-video inventory without paid services."""
import json
from pathlib import Path

def inventory(queue):
    active={"planned","rendered_technical_qc_pass","audiovisual_review_pass","auto_review_pass"}
    items=[i for i in queue["items"] if i.get("format","short")=="short" and not i.get("youtube_id") and i["status"] in active]
    usable=[i for i in items if (i["status"]!="planned" and i.get("artifact_id") and i.get("run_id")) or (i["status"]=="planned" and i.get("renderer") and Path(i["renderer"]).name==i["renderer"] and (Path("production")/i["renderer"]).is_file())]
    return {"usable_stock":len(usable),"target_stock":9,"shortfall":max(0,9-len(usable))}

if __name__=="__main__":
    report=inventory(json.loads(Path("production/editorial-queue.json").read_text()))
    print(json.dumps(report))
    if report["shortfall"]:
        print("::warning::Short video stock below three-day target")
