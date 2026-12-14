"""One-time user-authorized release; existing publication gate remains mandatory."""
import json, os, pathlib, shutil, subprocess, sys
P=pathlib.Path
queue=P("production/editorial-queue.json")
evidence=P("release-evidence"); evidence.mkdir(exist_ok=True)
approved=[["disc-brakes",16706264602,"4603b99f79c4936d91328c61e66332c5fe9974358152a25886260821077bed4b",16706084802],["hydraulic-accumulators",16707181563,"4ca1924f56bb160add82cc9a7bbf5556dc76b66e9f4cace476af4ccae5be7555",16707102690]]
def save_queue():
    subprocess.run(["git","config","user.name","metricfoundry-publisher"],check=True)
    subprocess.run(["git","config","user.email","metricfoundry-publisher@users.noreply.github.com"],check=True)
    subprocess.run(["git","add",str(queue)],check=True)
    if subprocess.run(["git","diff","--cached","--quiet"]).returncode:
        subprocess.run(["git","commit","-m","Record API verified reviewed release"],check=True)
        subprocess.run(["git","pull","--rebase","origin","main"],check=True)
        subprocess.run(["git","push","origin","HEAD:main"],check=True)
for topic,artifact,digest,speech_artifact in approved:
    q=json.loads(queue.read_text()); item=next(i for i in q["items"] if i["id"]==topic)
    if item.get("youtube_id"):
        print("Already recorded, skip",topic); continue
    assert item["status"]=="audiovisual_review_pass"
    assert item["artifact_id"]==artifact and item["run_id"]==49187855282
    assert item["reviewed_video_sha256"]==digest
    assert item["review_evidence"]["speech_artifact"]==speech_artifact
    assert item["review_evidence"]["speech_run"]==49188402848
    assert item.get("contains_synthetic_media") is True
    media=list(P("reviewed-media").rglob(topic+".mp4"))
    assert len(media)==1,media
    out=P("output")
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(media[0].parent,out)
    result=P("publication-result.json")
    if result.exists(): result.unlink()
    try:
        subprocess.run([sys.executable,"production/publish_queue.py"],env=dict(os.environ,UPLOAD_ENABLED="true",TOPIC_ID=topic,VIDEO_FILE=str(out/media[0].name)),check=True)
    finally:
        if result.is_file():
            r=json.loads(result.read_text())
            assert r["topic"]==topic and r.get("youtube_id")
            q=json.loads(queue.read_text()); i=next(x for x in q["items"] if x["id"]==topic)
            st=r["status"];i["youtube_id"]=r["youtube_id"];i["publish_at"]=st.get("publishAt")
            i["status"]="public_verified" if st.get("privacyStatus")=="public" else "scheduled_verified" if i["publish_at"] else "private_upload_needs_review"
            queue.write_text(json.dumps(q,indent=2)+"\n")
            shutil.copy2(result,evidence/(topic+"-publication.json"))
            save_queue()
        if P("youtube-readback.json").exists(): shutil.copy2("youtube-readback.json",evidence/(topic+"-readback.json"))
