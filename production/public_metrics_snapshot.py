"""Archive only public YouTube Data API counts, never private Studio analytics."""
import json, os, urllib.request as u, urllib.parse as p
from pathlib import Path
from datetime import datetime, timezone
def read(url,data=None,headers=None):
    with u.urlopen(u.Request(url,data=data,headers=headers or {}),timeout=60) as response:
        return json.load(response)
def number(d,k):
    v=d.get(k)
    return int(v) if v is not None and str(v).isdigit() else None
cfg=json.loads(os.environ["YOUTUBE_OAUTH_JSON"])
client=cfg["client"].get("installed") or cfg["client"]["web"]
auth=read("https://oauth2.googleapis.com/token",p.urlencode(dict(client_id=client["client_id"],client_secret=client["client_secret"],refresh_token=cfg["token"]["refresh_token"],grant_type="refresh_token")).encode())
headers={"Authorization":"Bearer "+auth["access_token"]}
base="https://www.googleapis.com/youtube/v3/"
channel=read(base+"channels?part=statistics&mine=true",headers=headers)["items"]
assert len(channel)==1 and channel[0]["id"]=="UCu-UoTsGAN3X_ynxf1I6BrA"
q=json.loads(Path("production/editorial-queue.json").read_text())
by_id={i["youtube_id"]:i for i in q["items"] if i.get("youtube_id")}
ids=sorted(by_id);now=datetime.now(timezone.utc);rows=[]
for start in range(0,len(ids),50):
    result=read(base+"videos?"+p.urlencode(dict(part="snippet,status,statistics",id=",".join(ids[start:start+50]))),headers=headers)
    for v in result["items"]:
        if v["status"]["privacyStatus"]!="public" or v["snippet"]["channelId"]!=channel[0]["id"]: continue
        st=v.get("statistics",{});item=by_id[v["id"]]
        published=v["snippet"].get("publishedAt")
        age=(now-datetime.fromisoformat(published.replace("Z","+00:00"))).total_seconds()/3600 if published else None
        rows.append({"topic":item["id"],"video_id":v["id"],"format":item.get("format","short"),"published_at":published,"age_hours":round(age,3) if age is not None else None,"view_count":number(st,"viewCount"),"like_count":number(st,"likeCount"),"comment_count":number(st,"commentCount"),"engaged_views":None,"average_view_percentage":None,"stayed_to_watch":None,"subscriber_conversion":None})
st=channel[0]["statistics"]
report={"observed_at":now.isoformat(),"source":"YouTube Data API public counters","channel_id":channel[0]["id"],"channel":{"view_count":number(st,"viewCount"),"subscriber_count":None if st.get("hiddenSubscriberCount") else number(st,"subscriberCount"),"public_video_count":number(st,"videoCount")},"review_windows_hours":[1,6,24,48,72,168,720],"videos":rows,"limitations":"Hourly observations are not exact historical age-window measurements; missing prior windows cannot be reconstructed. Private Studio retention and engaged views deliberately excluded from public repository artifacts."}
Path("public-metrics.json").write_text(json.dumps(report,indent=2)+"\n")
print("Public snapshot collected:",len(rows),"project videos")
