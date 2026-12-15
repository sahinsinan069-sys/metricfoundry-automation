"""Independent check of the actual transient diagnostic. Never count it twice."""
import os,json
from pathlib import Path
import quality_policy as qp
from check_enforce_readiness import replayable_allow
from verify_shadow_provenance import api
p=Path("combined-diagnostic");r=json.loads((p/"quality_record.json").read_text());d=json.loads((p/"quality_decision.json").read_text())
key=os.environ["QUALITY_RECORD_KEY"]
run=api("actions/runs/49433151202");a=api("actions/artifacts/16829973566")
assert run["status"]=="completed" and run["conclusion"]=="success" and run["head_branch"]=="main"
assert run["head_sha"]==r["run_context"]["GITHUB_SHA"]=="67330b6feada55d8e6497cf7bf1ccaa491358485"
assert str(run["id"])==r["run_context"]["GITHUB_RUN_ID"] and a["workflow_run"]["id"]==run["id"] and not a["expired"]
assert qp.verify_signature(r,key)[0] and qp.verify_decision(d,key)
assert d["record_sha256"]==qp.record_digest(r) and d["decision"]=="ALLOW" and d["mode"]=="shadow"
for name,file in {"claims":"claims.json","source_capture":"source-capture.json","artifact_origin":"artifact-origin.json","platform_policy_snapshot":"platform_policy.snapshot.json"}.items():
    assert qp.sha256_file(p/file)==r["bindings"][name]
assert not replayable_allow(r,d,p,key)
out=Path("combined-verification");out.mkdir(exist_ok=True)
report={"run_id":run["id"],"artifact_id":a["id"],"signature_and_provenance_verified":True,"actual_shadow_decision":"ALLOW","replayable_release_package":False,"activation":"BLOCK","distinct_video_count_increment":0,"reason":"Same video as prior check-valves shadow and full source/video package not retained."}
(out/"verification.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report))
