import json, os, pathlib
from datetime import datetime, timezone
p=pathlib.Path("production/editorial-queue.json")
q=json.loads(p.read_text())
results={}
for f in pathlib.Path("batch-results").glob("*/result.json"):
    r=json.loads(f.read_text())
    results[r["id"]]=r
for item in q["items"]:
    r=results.get(item["id"])
    if r and item["status"]=="planned":
        item["status"]="rendered_technical_qc_pass" if r["outcome"]=="success" else "render_failed"
        item["run_id"]=r["run_id"]
        item["artifact_id"]=r.get("artifact_id")
        item["updated_at"]=datetime.now(timezone.utc).isoformat()
p.write_text(json.dumps(q,indent=2)+"\n")
print("Recorded",len(results),"production outcomes")
