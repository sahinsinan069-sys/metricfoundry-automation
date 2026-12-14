"""Build a trusted shadow inventory from actual GitHub API run/artifact metadata.
This is a read-only gate diagnostic, not activation or proof of human review."""
import os,json,pathlib,urllib.request,sys
import quality_policy as qp
import check_enforce_readiness as cer
P=pathlib.Path
CONFIG=[{"topic":"rack-pinion-steering","run_id":49197500841,"artifact_id":16711346477,"render_artifact_id":16707943421,"sha":"41c7a44df346815cf20ef706836dd4ad397395faef4b666b25b70921e34550c5"},{"topic":"ball-screws","run_id":49197500788,"artifact_id":16710892661,"render_artifact_id":16708253667,"sha":"f8a19c41aec0c2611726d1ac5952a723a474c54166023bbe4304b6c24d2aa574"}]
def api(path):
    repo=os.environ["GITHUB_REPOSITORY"]
    assert repo=="sahinsinan069-sys/metricfoundry-automation"
    url="https://api.github.com/repos/"+repo+"/"+path
    headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","User-Agent":"metricfoundry-shadow-provenance","X-GitHub-Api-Version":"2022-11-28"}
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=30) as res:return json.load(res)
def main():
    root=P("trusted-shadow");out=P("readiness-evidence");out.mkdir(exist_ok=True)
    verified={};details=[]
    for c in CONFIG:
        topic=c["topic"];rid=c["run_id"];aid=c["artifact_id"];d=root/topic
        run=api(f"actions/runs/{rid}");artifact=api(f"actions/artifacts/{aid}");render=api(f"actions/artifacts/{c['render_artifact_id']}")
        assert run["id"]==rid and run["status"]=="completed" and run["conclusion"]=="success"
        assert run["head_branch"]=="main" and run["event"] in ("push","workflow_dispatch")
        assert run["path"].split("@")[0]==f".github/workflows/shadow-actual-{topic}.yml"
        assert run["name"]==f"Actual shadow {topic}"
        assert artifact["id"]==aid and not artifact["expired"] and artifact["name"]==f"actual-shadow-{topic}"
        assert artifact["workflow_run"]["id"]==rid
        assert render["id"]==c["render_artifact_id"] and render["workflow_run"]["id"]==49191726667 and not render["expired"]
        rec=json.loads((d/"quality_record.json").read_text());dec=json.loads((d/"quality_decision.json").read_text())
        origin=json.loads((d/"artifact-origin.json").read_text())
        assert origin["video_sha256"]==rec["artifact_sha256"]==rec["bindings"]["video"]==c["sha"]
        assert origin["render_artifact_id"]==render["id"] and origin["render_run"]==49191726667
        assert qp.sha256_file(d/"artifact-origin.json")==rec["bindings"]["artifact_origin"]
        assert qp.sha256_file(d/"source-capture.json")==rec["bindings"]["source_capture"]
        assert rec["video_id"]==topic and str(rec["run_context"]["GITHUB_RUN_ID"])==str(rid)
        assert dec["record_sha256"]==qp.record_digest(rec)
        verified[str(rid)]={"status":run["status"],"conclusion":run["conclusion"],"head_branch":run["head_branch"],"head_sha":run["head_sha"],"run_attempt":str(run["run_attempt"]),"workflow":run["name"],"record_sha256":qp.record_digest(rec),"artifact_id":aid}
        details.append({"topic":topic,"run_id":rid,"artifact_id":aid,"render_artifact_id":render["id"],"decision":dec["decision"],"signed":bool(rec.get("signature"))})
    key=os.environ.get("QUALITY_RECORD_KEY") or None
    ok,why,info=cer.evaluate(str(root),key,trusted_runs=verified,require_provenance=True)
    report={"ready":ok,"reasons":why,"statistics":info,"verified_runs":details,"limitations":"Only allowlisted actual runs are counted. No key or invalid signature blocks. Trust still depends on repository control and secret isolation."}
    (out/"trusted-runs.json").write_text(json.dumps(verified,indent=2))
    (out/"readiness.json").write_text(json.dumps(report,indent=2))
    print("ENFORCE READINESS",json.dumps(report,ensure_ascii=False))
    # A successful diagnostic can legitimately produce not ready.
if __name__=="__main__":main()
