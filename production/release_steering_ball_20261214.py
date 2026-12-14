"""Release only explicitly reviewed exact candidates. Reuse the existing channel and byte-hash gate."""
import json, os, pathlib, hashlib, shutil, subprocess, sys
P=pathlib.Path
queue=P("production/editorial-queue.json")
evidence=P("stock-release-evidence");evidence.mkdir(exist_ok=True)
approved=[{"topic":"rack-pinion-steering","artifact":16707943421,"sha":"41c7a44df346815cf20ef706836dd4ad397395faef4b666b25b70921e34550c5","words":72},{"topic":"ball-screws","artifact":16708253667,"sha":"f8a19c41aec0c2611726d1ac5952a723a474c54166023bbe4304b6c24d2aa574","words":75}]
for a in approved:
    topic=a["topic"];q=json.loads(queue.read_text());item=next(i for i in q["items"] if i["id"]==topic)
    if item.get("youtube_id"):
        print("Already recorded; skip",topic,item["youtube_id"]);continue
    assert item["status"] in ("rendered_technical_qc_pass","audiovisual_review_pass")
    assert item["artifact_id"]==a["artifact"] and item["run_id"]==49191726667
    media=list(P("reviewed-media").rglob(topic+".mp4"));assert len(media)==1
    out=P("output")
    if out.exists():shutil.rmtree(out)
    shutil.copytree(media[0].parent,out)
    video=out/media[0].name;digest=hashlib.sha256(video.read_bytes()).hexdigest()
    assert digest==a["sha"]
    tech=json.loads((out/"technical_report.json").read_text());asr=json.loads((out/"asr-report.json").read_text())
    assert tech["video_sha256"]==asr["video_sha256"]==digest
    assert tech["passed"] is True and not tech["checks"]["warnings"] and asr["status"]=="PASSED" and asr["word_error_rate"]==0 and asr["reference_words"]==a["words"]
    sources=[s["url"] for s in json.loads((out/"source-excerpts.json").read_text())]
    item.update(status="audiovisual_review_pass",reviewed_video_sha256=digest,contains_synthetic_media=True,review_evidence={"scope":"AI-assisted review of six actual video frames, independent full decode, actual ASR and source cross-check; not human listening or full signed V4 gate","render_run":49191726667,"speech_run":49191726667,"speech_artifact":a["artifact"],"word_error_rate":0,"reference_words":a["words"],"visual_sample_count":6,"source_urls":sources,"synthetic_disclosure":True})
    queue.write_text(json.dumps(q,indent=2)+"\n")
    result=P("publication-result.json")
    if result.exists():result.unlink()
    rc=subprocess.run([sys.executable,"production/publish_queue.py"],env=dict(os.environ,UPLOAD_ENABLED="true",PUBLISH_IMMEDIATELY="true",TOPIC_ID=topic,VIDEO_FILE=str(video))).returncode
    if result.exists():
        r=json.loads(result.read_text());assert r["topic"]==topic and r["youtube_id"]
        q=json.loads(queue.read_text());item=next(i for i in q["items"] if i["id"]==topic);st=r["status"]
        item["youtube_id"]=r["youtube_id"];item["publish_at"]=st.get("publishAt")
        item["status"]="public_verified" if st.get("privacyStatus")=="public" else "scheduled_verified" if st.get("publishAt") else "private_upload_needs_review"
        queue.write_text(json.dumps(q,indent=2)+"\n")
        shutil.copy2(result,evidence/(topic+"-publication.json"))
        print("RELEASE READBACK",topic,r["youtube_id"],st.get("privacyStatus"))
    if P("youtube-readback.json").exists():shutil.copy2("youtube-readback.json",evidence/(topic+"-readback.json"))
    if rc:sys.exit(rc)
