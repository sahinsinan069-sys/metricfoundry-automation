import os,json,sys,urllib.request as u,urllib.parse as p
import urllib.error as ue
import time
from pathlib import Path
def request(url,data=None,headers=None,method=None):
    return u.urlopen(u.Request(url,data=data,headers=headers or {},method=method),timeout=120)
def read(url,data=None,headers=None):
    for attempt in range(4):
        try:
            with request(url,data,headers) as r: return json.load(r)
        except ue.HTTPError as exc:
            if exc.code not in (429,500,502,503,504) or attempt==3: raise
        except (TimeoutError,ue.URLError):
            if attempt==3: raise
        time.sleep(2**attempt)
cfg=json.loads(os.environ["YOUTUBE_OAUTH_JSON"])
client=cfg["client"].get("installed") or cfg["client"]["web"]
token=cfg["token"]
auth=read("https://oauth2.googleapis.com/token",p.urlencode(dict(client_id=client["client_id"],client_secret=client["client_secret"],refresh_token=token["refresh_token"],grant_type="refresh_token")).encode())
headers={"Authorization":"Bearer "+auth["access_token"]}
base="https://www.googleapis.com/youtube/v3/"
channel=read(base+"channels?part=contentDetails&mine=true",headers=headers)["items"]
assert len(channel)==1 and channel[0]["id"]=="UCu-UoTsGAN3X_ynxf1I6BrA","Wrong channel"
print("CHANNEL VERIFIED")
# General publisher; only explicitly reviewed queue items are eligible.
from datetime import datetime, timezone
from publish_slots import next_slots
q=json.loads(Path("production/editorial-queue.json").read_text())
eligible=[x for x in q["items"] if x["status"] in ("audiovisual_review_pass",) and not x.get("youtube_id")]
playlist=channel[0]["contentDetails"]["relatedPlaylists"]["uploads"]
page=""
existing={}
all_ids=set()
by_marker={}
while True:
    args=dict(part="snippet",playlistId=playlist,maxResults=50)
    if page: args["pageToken"]=page
    result=read(base+"playlistItems?"+p.urlencode(args),headers=headers)
    for x in result["items"]:
        existing[x["snippet"]["title"]]=x["snippet"]["resourceId"]["videoId"]
        all_ids.add(x["snippet"]["resourceId"]["videoId"])
    page=result.get("nextPageToken")
    if not page: break
statuses={}
occupied=set()
all_ids=sorted(all_ids)
for start in range(0,len(all_ids),50):
    ids=all_ids[start:start+50]
    for v in read(base+"videos?"+p.urlencode(dict(part="snippet,status",id=",".join(ids))),headers=headers)["items"]:
        statuses[v["id"]]=v["status"]
        for line in v["snippet"].get("description","").splitlines():
            if line.startswith("mf_id:"):
                by_marker.setdefault(line[6:],set()).add(v["id"])
        if v["status"].get("publishAt"):
            occupied.add(v["status"]["publishAt"])

# Independent API readback of every known video ID, including entries absent
# from the uploads playlist. No OAuth fields or non-project videos are exported.
known_ids=sorted({x["youtube_id"] for x in q["items"] if x.get("youtube_id")})
known={}
for start in range(0,len(known_ids),50):
    response=read(base+"videos?"+p.urlencode(dict(part="snippet,status",id=",".join(known_ids[start:start+50]))),headers=headers)
    for v in response["items"]:
        known[v["id"]]=v
# Reconcile from direct ID readback, even if uploads playlist lags.
from publication_state import reconcile_known
reconcile_known(q,known,channel[0]["id"])
Path("production/editorial-queue.json").write_text(json.dumps(q,indent=2)+"\n")
# Reserve future slots from both direct known-ID readback and the durable queue.
# The uploads playlist may lag immediately after a successful upload.
for v in known.values():
    if v["status"].get("publishAt"):
        occupied.add(v["status"]["publishAt"])
for x in q["items"]:
    if x.get("status")=="scheduled_verified" and x.get("youtube_id") and x.get("publish_at"):
        occupied.add(x["publish_at"])
audit=[]
for x in q["items"]:
    if not x.get("youtube_id"): continue
    v=known.get(x["youtube_id"])
    if not v:
        audit.append({"topic":x["id"],"youtube_id":x["youtube_id"],"result":"MISSING_FROM_API"})
        continue
    snippet,st=v["snippet"],v["status"]
    audit.append({"topic":x["id"],"youtube_id":v["id"],"title":snippet.get("title"),"channel_match":snippet.get("channelId")==channel[0]["id"],"privacy_status":st.get("privacyStatus"),"publish_at":st.get("publishAt"),"upload_status":st.get("uploadStatus"),"result":"VERIFIED_BY_API"})
Path("youtube-readback.json").write_text(json.dumps({"checked_at":datetime.now(timezone.utc).isoformat(),"channel_id":channel[0]["id"],"videos":audit},indent=2))
print("YouTube API readback:",json.dumps(audit,ensure_ascii=False))
print("Eligible reviewed items:",len(eligible))
print("Next candidate slots:",next_slots())
# Fail closed until a reviewed artifact and an unoccupied slot are supplied.
if os.environ.get("UPLOAD_ENABLED")!="true":
    print("READ ONLY TEST PASS");sys.exit(0)
ident=os.environ["TOPIC_ID"]
item=next(x for x in eligible if x["id"]==ident)
matches=by_marker.get(ident,set())
if len(matches)>1: raise RuntimeError("Multiple uploads share topic marker")
if matches or item["title"] in existing:
    vid=next(iter(matches)) if matches else existing[item["title"]]
    v=read(base+"videos?"+p.urlencode(dict(part="snippet,status",id=vid)),headers=headers)["items"][0]
    if v["snippet"].get("channelId")!=channel[0]["id"] or ("mf_id:"+ident) not in v["snippet"].get("description","").splitlines():
        raise RuntimeError("Title collision without exact project marker; no upload")
    status=v["status"]
    Path("publication-result.json").write_text(json.dumps({"topic":ident,"youtube_id":vid,"requested_slot":status.get("publishAt"),"status":status},indent=2))
    print("Existing upload reconciled",vid)
    sys.exit(0)
# Visual-quality transition: no new legacy schematic upload while the corrected
# 3D production pipeline is being independently qualified. Readback and exact
# existing-upload reconciliation above remain available. Do not remove until a
# native-resolution realistic release package and publish integration are tested.
raise RuntimeError("REALISM_TRANSITION_HOLD: new uploads blocked; existing videos unchanged")
immediate=os.environ.get("PUBLISH_IMMEDIATELY")=="true"
slot=None if immediate else next((x for x in next_slots() if x not in occupied),None)
if not immediate:
    assert slot,"No free publication slot"
    assert slot in next_slots(),"Invalid or stale slot"
    assert slot not in occupied,"Slot occupied"
file=Path(os.environ["VIDEO_FILE"])
assert file.is_file() and file.suffix==".mp4"
# Reviewed bytes must match exactly; no post-review repair.
import hashlib
with file.open("rb") as reviewed_file:
    actual_digest=hashlib.file_digest(reviewed_file,"sha256").hexdigest()
if actual_digest!=item.get("reviewed_video_sha256"):
    raise RuntimeError("Missing or mismatched reviewed video SHA-256; re-review required")
import subprocess
subprocess.run([sys.executable,"production/quality_check.py"],env=dict(os.environ,VIDEO_FORMAT=item.get("format","short")),check=True)
# Current interim editorial gate: real ASR must belong to exact reviewed MP4.
asr=Path("output/asr-report.json")
if not asr.is_file(): raise RuntimeError("Independent ASR report missing")
speech=json.loads(asr.read_text())
if speech.get("video_sha256")!=actual_digest or speech.get("status")!="PASSED":
    raise RuntimeError("Independent ASR failed or is stale")
if not item.get("review_evidence") or not item["review_evidence"].get("source_urls"):
    raise RuntimeError("Source-backed editorial review missing")
report=json.loads(Path("output/quality-report.json").read_text())
if report["warnings"]:
    item["status"]="quality_rejected"
    item["quality_warnings"]=report["warnings"]
    Path("production/editorial-queue.json").write_text(json.dumps(q,indent=2)+"\n")
    raise RuntimeError("Automatic quality gate rejected video")
meta={"snippet":{"title":item["title"],"description":item.get("description","METRICFOUNDRY — Engineering Behind Everything. #Engineering #Shorts")+"\n\nmf_id:"+ident,"categoryId":"28","defaultLanguage":"en"},"status":{"privacyStatus":"public" if immediate else "private","selfDeclaredMadeForKids":False,"containsSyntheticMedia":item.get("contains_synthetic_media") is True}}
if not immediate: meta["status"]["publishAt"]=slot
with request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",json.dumps(meta).encode(),{**headers,"Content-Type":"application/json","X-Upload-Content-Type":"video/mp4","X-Upload-Content-Length":str(file.stat().st_size)},"POST") as r:
    location=r.headers["Location"]
with request(location,file.read_bytes(),{**headers,"Content-Type":"video/mp4"},"PUT") as r:
    result=json.load(r)
verified=read(base+"videos?"+p.urlencode(dict(part="status",id=result["id"])),headers=headers)["items"][0]
Path("publication-result.json").write_text(json.dumps({"topic":ident,"youtube_id":result["id"],"requested_slot":slot,"status":verified["status"]},indent=2))
if immediate:
    assert verified["status"].get("privacyStatus")=="public","Public visibility not confirmed"
    print("PUBLIC VERIFIED",result["id"])
else:
    assert verified["status"].get("publishAt")==slot,"Scheduling not confirmed"
    print("SCHEDULE VERIFIED",result["id"],verified["status"]["publishAt"])
