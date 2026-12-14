"""Read-only live source/claim audit for an exact existing MP4.
Do not export full copyrighted pages. Full normalized text is temporary and
used only for exact matching; report records hash, excerpt, timestamp and scope.
No HMAC ALLOW or publisher call is made.
"""
import json,hashlib,sys,tempfile,urllib.request,urllib.parse
from pathlib import Path
from datetime import datetime,timezone
from shadow_actual import Text,SameHostRedirect
from whisper_script_match import normalize_text
from factual_review import statements,check,content_tokens,negated
from quality_policy import sha256_file
p=json.loads(Path("production/claims_check_valves.json").read_text())
out=Path("output"); ev=Path("claim-evidence");ev.mkdir(exist_ok=True)
assert sha256_file(out/"check-valves.mp4")==p["video_sha256"]
script=(out/"script.txt").read_text()
assert statements(script)==[normalize_text(c["text"]) for c in p["claims"]]
with tempfile.TemporaryDirectory() as td:
    root=Path(td); captures={}; sources={}
    for ident,s in p["sources"].items():
        rec={"url":s["url"],"excerpt":s["excerpt"],"retrieved_at":datetime.now(timezone.utc).isoformat(),"status":"FETCH_FAILED"}
        try:
            u=urllib.parse.urlsplit(s["url"])
            assert u.scheme=="https" and u.hostname and not u.username and not u.password
            op=urllib.request.build_opener(SameHostRedirect())
            with op.open(urllib.request.Request(s["url"],headers={"User-Agent":"METRICFOUNDRY educational verification/1.0"}),timeout=25) as res:
                raw=res.read(5_000_001);assert len(raw)<=5_000_000
                parser=Text();parser.feed(raw.decode(res.headers.get_content_charset() or "utf-8",errors="replace"))
                text=" ".join(parser.parts)
                snap=root/(ident+".txt");snap.write_text(text)
                rec.update(response_sha256=hashlib.sha256(raw).hexdigest(),snapshot_sha256=sha256_file(snap),http_status=res.status,final_url=res.geturl(),status="VERIFIED_EXCERPT" if normalize_text(s["excerpt"]) in normalize_text(text) else "EXCERPT_NOT_FOUND")
                if rec["status"]=="VERIFIED_EXCERPT":
                    sources[ident]={"id":ident,"url":s["url"],"excerpt":s["excerpt"],"snapshot_file":snap.name,"snapshot_sha256":rec["snapshot_sha256"]}
        except Exception as e:rec["error"]=type(e).__name__
        captures[ident]=rec
    claims={"claims":[{"id":str(i+1),"text":c["text"],"risk":"normal","sources":[sources[k] for k in c["sources"] if k in sources]} for i,c in enumerate(p["claims"])]}
    result=check(claims,script,str(root))
    # Separate terminology diagnostic, not an override of factual_review.
    # Only explicit fluid-movement context permits this alias; negation remains visible.
    def terminology_tokens(s):
        x=normalize_text(s)
        x=__import__("re").sub(r"\bdisks?\b","disc",x)
        if "fluid" in x.split():
            x=__import__("re").sub(r"\b(?:move|moves|moving|flows|flowing)\b","flow",x)
        return content_tokens(x)
    diagnostics=[]
    for c in p["claims"]:
        ct=terminology_tokens(c["text"])
        for k in c["sources"]:
            if k not in sources:continue
            e=sources[k]["excerpt"]
            diagnostics.append({"claim":c["text"],"source":k,"raw_overlap":len(content_tokens(c["text"]) & content_tokens(e))/max(1,len(content_tokens(c["text"]))),"terminology_overlap":len(ct & terminology_tokens(e))/max(1,len(ct)),"polarity_conflict":negated(c["text"])!=negated(e)})
    report={"terminology_diagnostics":diagnostics,"video_sha256":p["video_sha256"],"source_captures":captures,"claim_map":p["claims"],"mapped_statements":len(p["claims"]),"total_statements":len(statements(script)),"checker_result":result,"release_decision":"BLOCK","limitations":"Full normalized source text was checked transiently, not retained. Excerpt/hash evidence only. Lexical heuristic is not semantic entailment; human review and signed full package are not supplied."}
    (ev/"claim-audit.json").write_text(json.dumps(report,indent=2))
    print("CLAIM AUDIT",result["status"],"source captures",[(k,v["status"]) for k,v in captures.items()])
