"""Real artifact shadow audit. Never invent claim coverage, render timing or human review."""
import argparse, hashlib, json, os, pathlib, shutil, sys, urllib.request, urllib.parse
from datetime import datetime,timezone
from html.parser import HTMLParser
from whisper_script_match import normalize_text
import quality_orchestrator as qo
P=pathlib.Path
CONFIG={"rack-pinion-steering":{"artifact_id":16707943421,"render_run":49191726667,"sha":"41c7a44df346815cf20ef706836dd4ad397395faef4b666b25b70921e34550c5"},"ball-screws":{"artifact_id":16708253667,"render_run":49191726667,"sha":"f8a19c41aec0c2611726d1ac5952a723a474c54166023bbe4304b6c24d2aa574"},"disc-brakes":{"artifact_id":16706264602,"render_run":49187855282,"sha":"4603b99f79c4936d91328c61e66332c5fe9974358152a25886260821077bed4b"},"hydraulic-accumulators":{"artifact_id":16707181563,"render_run":49187855282,"sha":"4ca1924f56bb160add82cc9a7bbf5556dc76b66e9f4cace476af4ccae5be7555"},"differential-gears":{"artifact_id":16707931111,"render_run":49189957455,"sha":"168a9fbdfb45a6e337467630853d413cb326aa06de1cff56d67c27472d9582fc"},"solenoid-valves":{"artifact_id":16708358325,"render_run":49191197118,"sha":"d430ccd8cd20b8828e9064b22d702e8f890ba7544e25a00a035d4f111309b6c5"},"universal-joints":{"artifact_id":16710349279,"render_run":49198017736,"sha":"2cc6c7fd030307cf63032a99a4f587e7211403f2784ea4de938d12d76d63770b"},"worm-gears":{"artifact_id":16710928863,"render_run":49198470050,"sha":"4226e8d32069b0dd26b7364952758611a80db28bce9854347d673258b97503b3"},"cam-followers":{"artifact_id":16711078114,"render_run":49198470050,"sha":"406bec6479b95814314baeb9c982efcbbfe13a66e6563bddfde5bd90dcc13d21"},"check-valves":{"artifact_id":16800863803,"render_run":49375977565,"sha":"62baef96801655f1c7f89f8c3dd91463c19aaa5eaa68344d6699a3bae7666906"}}
class Text(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","noscript"):self.skip+=1
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript") and self.skip:self.skip-=1
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        a,b=urllib.parse.urlsplit(req.full_url),urllib.parse.urlsplit(newurl)
        if b.scheme!="https" or a.hostname!=b.hostname or b.username or b.password:raise ValueError("cross-host redirect refused")
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def capture(src):
    url=src["url"];excerpt=src["excerpt"];u=urllib.parse.urlsplit(url)
    rec={"url":url,"retrieved_at":datetime.now(timezone.utc).isoformat(),"excerpt":excerpt,"status":"NOT_RUN","scope":"bounded excerpt; full response digest only, not a complete archived source"}
    if u.scheme!="https" or not u.hostname or u.username or u.password or len(excerpt.split())>25:raise ValueError("unsupported source")
    try:
        op=urllib.request.build_opener(SameHostRedirect())
        with op.open(urllib.request.Request(url,headers={"User-Agent":"METRICFOUNDRY educational source verification/1.0"}),timeout=25) as res:
            raw=res.read(5_000_001);assert len(raw)<=5_000_000
            rec.update(final_url=res.geturl(),http_status=res.status,response_sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
            parser=Text();parser.feed(raw.decode(res.headers.get_content_charset() or "utf-8",errors="replace"))
            normalized=normalize_text(" ".join(parser.parts));rec["status"]="VERIFIED_EXCERPT" if normalize_text(excerpt) in normalized else "EXCERPT_NOT_FOUND"
    except Exception as exc:rec.update(status="FETCH_FAILED",error=type(exc).__name__)
    return rec
def main():
    a=argparse.ArgumentParser();a.add_argument("topic",choices=CONFIG);args=a.parse_args()
    c=CONFIG[args.topic];out=P("output");vid=out/(args.topic+".mp4");sha=digest(vid)
    assert sha==c["sha"]
    item=next(x for x in json.loads(P("production/editorial-queue.json").read_text())["items"] if x["id"]==args.topic)
    assert item["artifact_id"]==c["artifact_id"] and item["run_id"]==c["render_run"]
    tech=json.loads((out/"technical_report.json").read_text());asr=json.loads((out/"asr-report.json").read_text())
    assert tech["video_sha256"]==asr["video_sha256"]==sha
    # Only allow exact original source URLs already pinned in repo catalog.
    catalog=json.loads(P("production/recovery_topics.json").read_text())["topics"][args.topic]
    sources=json.loads((out/"source-excerpts.json").read_text())
    assert sources==catalog["sources"]
    captures=[capture(s) for s in sources]
    (out/"source-capture.json").write_text(json.dumps(captures,indent=2))
    metadata={"title":item["title"],"description":item["description"],"format":"short","duration_s":tech["checks"]["duration"],"tags":[],"made_for_kids":False,"contains_realistic_synthetic":True,"synthetic_disclosure":True}
    (out/"metadata.json").write_text(json.dumps(metadata,indent=2))
    origin={"topic":args.topic,"render_run":c["render_run"],"render_artifact_id":c["artifact_id"],"video_sha256":sha,"speech_evidence":"independent fresh decoding from downloaded MP4","claims_coverage":"not completed","visual_manifest":"present, renderer declaration" if (out/"render_manifest.json").is_file() else "missing on legacy renderer"}
    (out/"artifact-origin.json").write_text(json.dumps(origin,indent=2))
    files={"video":vid.name,"subtitles":args.topic+".srt","script":"script.txt","metadata":"metadata.json","technical_report":"technical_report.json","transcript":"asr-report.json","assets":"assets.json","source_capture":"source-capture.json","artifact_origin":"artifact-origin.json","voice_model_card":"voice-model-card.txt"}
    if (out/"scenario.json").is_file() and (out/"render_manifest.json").is_file():
        files.update(scenario="scenario.json",render_manifest="render_manifest.json")
    (out/"package.json").write_text(json.dumps({"video_id":args.topic,"files":files},indent=2))
    key=os.environ.get("QUALITY_RECORD_KEY") or None
    rec,dec=qo.run(str(out),key=key,mode="shadow",out_dir="shadow-evidence")
    print("REAL SHADOW",args.topic,dec["decision"],"signed",bool(rec.get("signature")))
    print("DIMENSIONS",json.dumps({k:v["status"] for k,v in rec["dimensions"].items()}))
    print("SOURCE CAPTURES",json.dumps([x["status"] for x in captures]))
    shutil.copy2(out/"source-capture.json","shadow-evidence/source-capture.json")
    shutil.copy2(out/"artifact-origin.json","shadow-evidence/artifact-origin.json")
if __name__=="__main__":main()
