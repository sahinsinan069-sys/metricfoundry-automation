"""Reschedule existing verified ID only. Never upload or create a video."""
import os,json,urllib.request as u,urllib.parse as p
from datetime import datetime,timezone
from pathlib import Path
qpath=Path("production/editorial-queue.json")
q=json.loads(qpath.read_text())
topic="hydraulic-accumulators"
vid="5LKtuLhui-8"
old="2026-12-14T11:00:00Z"
target="2026-12-14T16:00:00Z"
item=next(i for i in q["items"] if i["id"]==topic)
assert item["youtube_id"]==vid and item["status"]=="scheduled_verified"
assert item["publish_at"] in (old,target)
assert datetime.fromisoformat(target.replace("Z","+00:00"))>datetime.now(timezone.utc)
assert not any(i.get("youtube_id")!=vid and i.get("status")=="scheduled_verified" and i.get("publish_at")==target for i in q["items"])
cfg=json.loads(os.environ["YOUTUBE_OAUTH_JSON"])
client=cfg["client"].get("installed") or cfg["client"]["web"]
def call(url,data=None,headers=None,method=None):
    with u.urlopen(u.Request(url,data=data,headers=headers or {},method=method),timeout=60) as res: return json.load(res)
auth=call("https://oauth2.googleapis.com/token",p.urlencode(dict(client_id=client["client_id"],client_secret=client["client_secret"],refresh_token=cfg["token"]["refresh_token"],grant_type="refresh_token")).encode())
headers={"Authorization":"Bearer "+auth["access_token"]}
base="https://www.googleapis.com/youtube/v3/"
channel=call(base+"channels?part=contentDetails&mine=true",headers=headers)["items"]
assert len(channel)==1 and channel[0]["id"]=="UCu-UoTsGAN3X_ynxf1I6BrA"
ids={i["youtube_id"] for i in q["items"] if i.get("youtube_id")}
page=""
while True:
    params=dict(part="snippet",playlistId=channel[0]["contentDetails"]["relatedPlaylists"]["uploads"],maxResults=50)
    if page: params["pageToken"]=page
    result=call(base+"playlistItems?"+p.urlencode(params),headers=headers)
    ids.update(x["snippet"]["resourceId"]["videoId"] for x in result["items"])
    page=result.get("nextPageToken")
    if not page: break
videos={}
ids=sorted(ids)
for n in range(0,len(ids),50):
    result=call(base+"videos?"+p.urlencode(dict(part="snippet,status",id=",".join(ids[n:n+50]))),headers=headers)
    videos.update({x["id"]:x for x in result["items"]})
v=videos[vid]
assert v["snippet"]["channelId"]==channel[0]["id"] and ("mf_id:"+topic) in v["snippet"].get("description","").splitlines()
assert v["status"]["privacyStatus"]=="private" and v["status"]["publishAt"] in (old,target)
assert not any(k!=vid and x["status"].get("publishAt")==target for k,x in videos.items())
if v["status"]["publishAt"]!=target:
    st={k:v["status"][k] for k in ("license","embeddable","publicStatsViewable","selfDeclaredMadeForKids") if k in v["status"]}
    st.update(privacyStatus="private",publishAt=target,containsSyntheticMedia=True)
    call(base+"videos?part=status",json.dumps({"id":vid,"status":st}).encode(),{**headers,"Content-Type":"application/json"},"PUT")
verified=call(base+"videos?"+p.urlencode(dict(part="snippet,status",id=vid)),headers=headers)["items"][0]
assert verified["id"]==vid and verified["status"]["publishAt"]==target and verified["status"]["privacyStatus"]=="private"
item["publish_at"]=target
qpath.write_text(json.dumps(q,indent=2)+"\n")
Path("schedule-repair.json").write_text(json.dumps({"youtube_id":vid,"old_slot":old,"status":verified["status"],"checked_at":datetime.now(timezone.utc).isoformat()},indent=2))
print("RESCHEDULE VERIFIED",vid,target)
