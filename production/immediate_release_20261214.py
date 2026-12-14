"""User-requested immediate release. Preserve existing IDs and never duplicate them."""
import json, os, pathlib, shutil, subprocess, sys, urllib.request as u, urllib.parse as p, urllib.error as ue
from datetime import datetime, timezone
P=pathlib.Path
queue=P("production/editorial-queue.json")
ev=P("immediate-release-evidence");ev.mkdir(exist_ok=True)
q=json.loads(queue.read_text())
cfg=json.loads(os.environ["YOUTUBE_OAUTH_JSON"])
client=cfg["client"].get("installed") or cfg["client"]["web"]
def call(url,data=None,headers=None,method=None):
    with u.urlopen(u.Request(url,data=data,headers=headers or {},method=method),timeout=60) as res: return json.load(res)
auth=call("https://oauth2.googleapis.com/token",p.urlencode(dict(client_id=client["client_id"],client_secret=client["client_secret"],refresh_token=cfg["token"]["refresh_token"],grant_type="refresh_token")).encode())
headers={"Authorization":"Bearer "+auth["access_token"]}
base="https://www.googleapis.com/youtube/v3/"
channel=call(base+"channels?part=id&mine=true",headers=headers)["items"]
assert len(channel)==1 and channel[0]["id"]=="UCu-UoTsGAN3X_ynxf1I6BrA"
def get(vid):
    rows=call(base+"videos?"+p.urlencode(dict(part="snippet,status",id=vid)),headers=headers)["items"]
    assert len(rows)==1 and rows[0]["id"]==vid and rows[0]["snippet"]["channelId"]==channel[0]["id"]
    return rows[0]
results=[]
for topic,vid in [("disc-brakes","Hq2fup7nYME"),("hydraulic-accumulators","5LKtuLhui-8")]:
    i=next(x for x in q["items"] if x["id"]==topic)
    assert i["youtube_id"]==vid and i.get("reviewed_video_sha256")
    v=get(vid)
    assert ("mf_id:"+topic) in v["snippet"].get("description","").splitlines()
    error=None
    if v["status"]["privacyStatus"]!="public":
        st={k:v["status"][k] for k in ("license","embeddable","publicStatsViewable","selfDeclaredMadeForKids","containsSyntheticMedia") if k in v["status"]}
        st.update(privacyStatus="public",containsSyntheticMedia=True)
        try:
            call(base+"videos?part=status",json.dumps({"id":vid,"status":st}).encode(),{**headers,"Content-Type":"application/json"},"PUT")
        except ue.HTTPError as exc:
            try:
                body=json.loads(exc.read());error={"http_status":exc.code,"reasons":[x.get("reason") for x in body.get("error",{}).get("errors",[])]}
            except Exception: error={"http_status":exc.code}
    v=get(vid);st=v["status"]
    if st["privacyStatus"]=="public":
        i["status"]="public_verified";i.pop("publish_at",None);i["public_verified_at"]=datetime.now(timezone.utc).isoformat()
    elif st.get("publishAt"):
        i["status"]="scheduled_verified";i["publish_at"]=st["publishAt"]
    results.append({"topic":topic,"youtube_id":vid,"status":st,"update_error":error})
    print("EXISTING VIDEO READBACK",topic,vid,st["privacyStatus"],error)
queue.write_text(json.dumps(q,indent=2)+"\n")
(ev/"existing-readback.json").write_text(json.dumps(results,indent=2))
# New candidate only; existing publisher independently rechecks review hash and technical report.
topic="differential-gears";i=next(x for x in q["items"] if x["id"]==topic)
if not i.get("youtube_id"):
    assert i["status"]=="audiovisual_review_pass" and i["artifact_id"]==16707931111
    assert i["reviewed_video_sha256"]=="168a9fbdfb45a6e337467630853d413cb326aa06de1cff56d67c27472d9582fc"
    media=list(P("reviewed-media").rglob(topic+".mp4"));assert len(media)==1
    out=P("output")
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(media[0].parent,out)
    result=P("publication-result.json")
    if result.exists(): result.unlink()
    rc=subprocess.run([sys.executable,"production/publish_queue.py"],env=dict(os.environ,UPLOAD_ENABLED="true",PUBLISH_IMMEDIATELY="true",TOPIC_ID=topic,VIDEO_FILE=str(out/media[0].name))).returncode
    if result.is_file():
        r=json.loads(result.read_text());assert r["topic"]==topic
        verified=get(r["youtube_id"]);assert ("mf_id:"+topic) in verified["snippet"].get("description","").splitlines()
        q=json.loads(queue.read_text());i=next(x for x in q["items"] if x["id"]==topic)
        st=verified["status"];i["youtube_id"]=r["youtube_id"];i["publish_at"]=st.get("publishAt")
        i["status"]="public_verified" if st["privacyStatus"]=="public" else "scheduled_verified" if st.get("publishAt") else "private_upload_needs_review"
        queue.write_text(json.dumps(q,indent=2)+"\n")
        (ev/"differential-readback.json").write_text(json.dumps({"topic":topic,"youtube_id":i["youtube_id"],"status":st},indent=2))
        print("NEW VIDEO READBACK",i["youtube_id"],st["privacyStatus"])
    else: print("NEW VIDEO RESULT UNAVAILABLE",rc)
