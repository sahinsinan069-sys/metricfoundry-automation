"""Build a trusted shadow inventory from actual GitHub API run/artifact metadata.
This is a read-only gate diagnostic, not activation or proof of human review."""
import os,json,pathlib,urllib.request,sys
import quality_policy as qp
import check_enforce_readiness as cer
P=pathlib.Path
CONFIG=[{"topic":"rack-pinion-steering","run_id":49197500841,"artifact_id":16711346477,"render_artifact_id":16707943421,"render_run":49191726667,"sha":"41c7a44df346815cf20ef706836dd4ad397395faef4b666b25b70921e34550c5"},{"topic":"ball-screws","run_id":49197500788,"artifact_id":16710892661,"render_artifact_id":16708253667,"render_run":49191726667,"sha":"f8a19c41aec0c2611726d1ac5952a723a474c54166023bbe4304b6c24d2aa574"},{"topic":"universal-joints","run_id":49376090019,"artifact_id":16802341606,"render_artifact_id":16710349279,"render_run":49198017736,"sha":"2cc6c7fd030307cf63032a99a4f587e7211403f2784ea4de938d12d76d63770b"},{"topic":"worm-gears","run_id":49376090145,"artifact_id":16801452825,"render_artifact_id":16710928863,"render_run":49198470050,"sha":"4226e8d32069b0dd26b7364952758611a80db28bce9854347d673258b97503b3"},{"topic":"hydraulic-accumulators","run_id":49376089975,"artifact_id":16800769532,"render_artifact_id":16707181563,"render_run":49187855282,"sha":"4ca1924f56bb160add82cc9a7bbf5556dc76b66e9f4cace476af4ccae5be7555"},{"topic":"solenoid-valves","run_id":49376089999,"artifact_id":16802107199,"render_artifact_id":16708358325,"render_run":49191197118,"sha":"d430ccd8cd20b8828e9064b22d702e8f890ba7544e25a00a035d4f111309b6c5"},{"topic":"differential-gears","run_id":49376089945,"artifact_id":16801932513,"render_artifact_id":16707931111,"render_run":49189957455,"sha":"168a9fbdfb45a6e337467630853d413cb326aa06de1cff56d67c27472d9582fc"},{"topic":"cam-followers","run_id":49376089966,"artifact_id":16801208291,"render_artifact_id":16711078114,"render_run":49198470050,"sha":"406bec6479b95814314baeb9c982efcbbfe13a66e6563bddfde5bd90dcc13d21"},{"topic":"disc-brakes","run_id":49376090000,"artifact_id":16802705073,"render_artifact_id":16706264602,"render_run":49187855282,"sha":"4603b99f79c4936d91328c61e66332c5fe9974358152a25886260821077bed4b"},{"topic":"check-valves","run_id":49376783027,"artifact_id":16800954289,"render_artifact_id":16800863803,"render_run":49375977565,"sha":"62baef96801655f1c7f89f8c3dd91463c19aaa5eaa68344d6699a3bae7666906"}]
def api(path):
    repo=os.environ["GITHUB_REPOSITORY"]
    assert repo=="sahinsinan069-sys/metricfoundry-automation"
    url="https://api.github.com/repos/"+repo+"/"+path
    headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","User-Agent":"metricfoundry-shadow-provenance","X-GitHub-Api-Version":"2022-11-28"}
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=30) as res:return json.load(res)
def main():
    root=P("trusted-shadow");out=P("readiness-evidence");out.mkdir(exist_ok=True)
    verified={};details=[]
    assert len({c["run_id"] for c in CONFIG})==len(CONFIG)==len({c["sha"] for c in CONFIG})==len({c["artifact_id"] for c in CONFIG})
    for c in CONFIG:
        topic=c["topic"];rid=c["run_id"];aid=c["artifact_id"];d=root/topic
        run=api(f"actions/runs/{rid}");artifact=api(f"actions/artifacts/{aid}");render=api(f"actions/artifacts/{c['render_artifact_id']}")
        assert run["id"]==rid and run["status"]=="completed" and run["conclusion"]=="success"
        assert run["head_branch"]=="main" and run["event"] in ("push","workflow_dispatch")
        assert run["path"].split("@")[0]==f".github/workflows/shadow-actual-{topic}.yml"
        assert run["name"]==f"Actual shadow {topic}"
        assert artifact["id"]==aid and not artifact["expired"] and artifact["name"]==f"actual-shadow-{topic}"
        assert artifact["workflow_run"]["id"]==rid
        assert render["id"]==c["render_artifact_id"] and render["workflow_run"]["id"]==c["render_run"] and not render["expired"]
        rec=json.loads((d/"quality_record.json").read_text());dec=json.loads((d/"quality_decision.json").read_text())
        origin=json.loads((d/"artifact-origin.json").read_text())
        assert origin["video_sha256"]==rec["artifact_sha256"]==rec["bindings"]["video"]==c["sha"]
        assert origin["render_artifact_id"]==render["id"] and origin["render_run"]==c["render_run"]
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
