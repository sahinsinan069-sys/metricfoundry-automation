"""Separate planned, technical-only and explicitly reviewed inventory."""
import json
from pathlib import Path
def inventory(queue):
    items=[i for i in queue["items"] if i.get("format","short")=="short" and not i.get("youtube_id")]
    candidates=[i for i in items if i["status"]=="planned" and i.get("renderer") and Path(i["renderer"]).name==i["renderer"] and (Path("production")/i["renderer"]).is_file()]
    technical=[i for i in items if i["status"]=="rendered_technical_qc_pass" and i.get("artifact_id") and i.get("run_id")]
    reviewed=[i for i in items if i["status"]=="audiovisual_review_pass" and i.get("artifact_id") and i.get("run_id") and isinstance(i.get("reviewed_video_sha256"),str) and len(i["reviewed_video_sha256"])==64]
    return {"usable_stock":len(reviewed),"technical_pending_review":len(technical),"planned_renderable":len(candidates),"target_stock":9,"shortfall":max(0,9-len(reviewed))}
if __name__=="__main__":
    report=inventory(json.loads(Path("production/editorial-queue.json").read_text()))
    print(json.dumps(report))
    if report["shortfall"]:
        print("::warning::Reviewed short video stock below three-day target")
