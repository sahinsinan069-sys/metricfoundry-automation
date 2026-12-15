"""Real check-valve combined shadow audit.
Capture full normalized sources transiently; sign exact file bindings and retain
bounded claim/excerpt evidence only. Not a distributable publication package.
"""
import json,os,sys,hashlib,urllib.request,urllib.parse,shutil
from pathlib import Path
from datetime import datetime,timezone
from shadow_actual import Text,SameHostRedirect,CONFIG
from whisper_script_match import normalize_text
from factual_review import statements
import quality_policy as qp
import quality_orchestrator as qo
O=Path("output"); E=Path("combined-shadow-evidence")
def load(p):return json.loads(p.read_text())
def save(p,obj):p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n")
def identity():
    plan=load(Path("production/claims_check_valves.json")); c=CONFIG["check-valves"]
    v=O/"check-valves.mp4";sha=qp.sha256_file(v)
    assert sha==plan["video_sha256"]==c["sha"]
    q=load(Path("production/editorial-queue.json"))
    item=next(i for i in q["items"] if i["id"]=="check-valves")
    assert item["artifact_id"]==c["artifact_id"] and item["run_id"]==c["render_run"]
    script=(O/"script.txt").read_text()
    assert statements(script)==[normalize_text(c["text"]) for c in plan["claims"]]
    return plan,c,item,sha
def capture():
    plan,c,item,sha=identity()
    root=O/"source-snapshots";root.mkdir(exist_ok=False)
    verified={};records={}
    for ident,s in plan["sources"].items():
        assert ident.isalnum()
        url=s["url"];u=urllib.parse.urlsplit(url);assert u.scheme=="https" and u.hostname and not u.username and not u.password
        rec={"url":url,"excerpt":s["excerpt"],"retrieved_at":datetime.now(timezone.utc).isoformat(),"status":"FETCH_FAILED"}
        try:
            op=urllib.request.build_opener(SameHostRedirect())
            with op.open(urllib.request.Request(url,headers={"User-Agent":"METRICFOUNDRY educational verification/1.0"}),timeout=25) as res:
                raw=res.read(5_000_001);assert len(raw)<=5_000_000
                parser=Text();parser.feed(raw.decode(res.headers.get_content_charset() or "utf-8",errors="replace"))
                txt=" ".join(parser.parts)
                file=root/(ident+".txt");file.write_text(txt)
                rec.update(final_url=res.geturl(),response_sha256=hashlib.sha256(raw).hexdigest(),snapshot_sha256=qp.sha256_file(file),http_status=res.status,status="VERIFIED_EXCERPT" if normalize_text(s["excerpt"]) in normalize_text(txt) else "EXCERPT_NOT_FOUND")
                if rec["status"]=="VERIFIED_EXCERPT":
                    verified[ident]={"id":ident,"url":url,"excerpt":s["excerpt"],"snapshot_file":str(file.relative_to(O)),"snapshot_sha256":rec["snapshot_sha256"]}
        except Exception as exc:rec["error"]=type(exc).__name__
        records[ident]=rec
    claims={"claims":[{"id":str(i+1),"text":c["text"],"risk":"normal","sources":[verified[k] for k in c["sources"] if k in verified]} for i,c in enumerate(plan["claims"])]}
    save(O/"claims.json",claims)
    save(O/"source-capture.json",{"captures":records,"scope":"full normalized snapshots checked live and signed by digest, not retained or distributed; independent byte-level replay requires permission to archive or new fetch","video_sha256":sha})
def sign():
    plan,c,item,sha=identity()
    key=os.environ.get("QUALITY_RECORD_KEY");assert key,"missing signing key"
    tech=load(O/"technical_report.json");asr=load(O/"asr-report.json")
    assert tech["video_sha256"]==asr["video_sha256"]==sha
    save(O/"metadata.json",{"title":item["title"],"description":item["description"],"format":"short","duration_s":tech["checks"]["duration"],"tags":[],"made_for_kids":False,"contains_realistic_synthetic":True,"synthetic_disclosure":True})
    save(O/"artifact-origin.json",{"topic":"check-valves","render_run":c["render_run"],"render_artifact_id":c["artifact_id"],"video_sha256":sha,"speech_evidence":"fresh ASR from exact downloaded MP4","claims_coverage":"live transient snapshots; no archival license verified"})
    files={"video":"check-valves.mp4","subtitles":"check-valves.srt","script":"script.txt","metadata":"metadata.json","technical_report":"technical_report.json","transcript":"asr-report.json","assets":"assets.json","source_capture":"source-capture.json","artifact_origin":"artifact-origin.json","voice_model_card":"voice-model-card.txt","scenario":"scenario.json","render_manifest":"render_manifest.json","claims":"claims.json"}
    save(O/"package.json",{"video_id":"check-valves","files":files})
    rec,dec=qo.run(str(O),key=key,mode="shadow",out_dir=str(E))
    assert qp.verify_signature(rec,key)[0] and qp.verify_decision(dec,key)
    for name in ("claims.json","source-capture.json","artifact-origin.json","package.json","platform_policy.snapshot.json"):
        shutil.copy2(O/name,E/name)
    save(E/"retention-boundary.json",{"deployment_allowed":False,"source_snapshots_retained":False,"scope":"shadow evaluation while snapshots existed; not a replayable release package; no publication API called","actual_gate_decision":dec["decision"],"dimensions":{k:v["status"] for k,v in rec["dimensions"].items()},"signature_verified_in_run":True})
    print("COMBINED SHADOW",dec["decision"],{k:v["status"] for k,v in rec["dimensions"].items()},flush=True)
if __name__=="__main__":
    if sys.argv[1]=="capture":capture()
    elif sys.argv[1]=="sign":sign()
    else:raise ValueError("unknown phase")
