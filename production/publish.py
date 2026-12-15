import os,json,sys,urllib.request as u,urllib.parse as p
from pathlib import Path
def request(url,data=None,headers=None,method=None):
    return u.urlopen(u.Request(url,data=data,headers=headers or {},method=method),timeout=120)
def read(url,data=None,headers=None):
    with request(url,data,headers) as r: return json.load(r)
cfg=json.loads(os.environ["YOUTUBE_OAUTH_JSON"])
client=cfg["client"].get("installed") or cfg["client"]["web"]
token=cfg["token"]
auth=read("https://oauth2.googleapis.com/token",p.urlencode(dict(client_id=client["client_id"],client_secret=client["client_secret"],refresh_token=token["refresh_token"],grant_type="refresh_token")).encode())
headers={"Authorization":"Bearer "+auth["access_token"]}
base="https://www.googleapis.com/youtube/v3/"
channel=read(base+"channels?part=contentDetails&mine=true",headers=headers)["items"]
assert len(channel)==1 and channel[0]["id"]=="UCu-UoTsGAN3X_ynxf1I6BrA","Wrong channel"
print("CHANNEL VERIFIED")
if os.environ.get("UPLOAD_ENABLED")!="true":
    print("READ ONLY TEST PASS");sys.exit(0)
title="How Jet Engine Bearings Survive"
playlist=channel[0]["contentDetails"]["relatedPlaylists"]["uploads"]
page=""
while True:
    result=read(base+"playlistItems?"+p.urlencode(dict(part="snippet",playlistId=playlist,maxResults=50,pageToken=page)),headers=headers)
    if any(x["snippet"]["title"]==title for x in result["items"]):
        print("Duplicate title: upload skipped");sys.exit(0)
    page=result.get("nextPageToken")
    if not page: break
raise RuntimeError("REALISM_TRANSITION_HOLD: legacy bearings uploader disabled for new uploads")
file=Path("output/bearings.mp4")
assert file.stat().st_size>100000
meta={"snippet":{"title":title,"description":"How bearings support rotating jet engine shafts, and how oil circulation removes heat. Original simplified engineering schematics. METRICFOUNDRY — Engineering Behind Everything. #Engineering #JetEngine #Shorts","categoryId":"28","defaultLanguage":"en","tags":["engineering","jet engine","bearings"]},"status":{"privacyStatus":"private","selfDeclaredMadeForKids":False}}
with request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",json.dumps(meta).encode(),{**headers,"Content-Type":"application/json","X-Upload-Content-Type":"video/mp4","X-Upload-Content-Length":str(file.stat().st_size)},"POST") as r:
    location=r.headers["Location"]
with request(location,file.read_bytes(),{**headers,"Content-Type":"video/mp4"},"PUT") as r:
    result=json.load(r)
print("UPLOAD ID",result["id"])
print("PRIVACY",result["status"]["privacyStatus"])
