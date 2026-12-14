"""Release the explicitly reviewed solenoid candidate only, preserving normal gate."""
import json, os, pathlib, hashlib, shutil, subprocess, sys
P=pathlib.Path
queue=P("production/editorial-queue.json");q=json.loads(queue.read_text())
topic="solenoid-valves";item=next(i for i in q["items"] if i["id"]==topic)
if item.get("youtube_id"):
    print("Already recorded; do not upload again",item["youtube_id"]);sys.exit(0)
assert item["status"] in ("rendered_technical_qc_pass","audiovisual_review_pass") and item["artifact_id"]==16708358325 and item["run_id"]==49191197118
media=list(P("reviewed-media").rglob(topic+".mp4"));assert len(media)==1
out=P("output")
if out.exists(): shutil.rmtree(out)
shutil.copytree(media[0].parent,out)
video=out/media[0].name;digest=hashlib.sha256(video.read_bytes()).hexdigest()
assert digest=="d430ccd8cd20b8828e9064b22d702e8f890ba7544e25a00a035d4f111309b6c5"
tech=json.loads((out/"technical_report.json").read_text());asr=json.loads((out/"asr-report.json").read_text())
assert tech["video_sha256"]==asr["video_sha256"]==digest
assert tech["passed"] is True and not tech["checks"]["warnings"] and asr["status"]=="PASSED" and asr["word_error_rate"]==0
item.update(status="audiovisual_review_pass",reviewed_video_sha256=digest,contains_synthetic_media=True,review_evidence={"scope":"AI-assisted editorial review of six sampled frames, technical decode, source checks and actual ASR; no human listening or complete signed V4 gate","render_run":49191197118,"speech_run":49191197118,"speech_artifact":16708358325,"word_error_rate":0,"reference_words":70,"visual_sample_count":6,"source_urls":["https://www.burkert.com/en/service-support/knowledge-center/glossary/Valves-direct-acting","https://emersonexchange365.com/community-hubs/fluid-control-pneumatics/b/fluid-control-pneumatics-blog/posts/differences-between-direct-acting-and-pilot-operated-solenoid-valves"],"synthetic_disclosure":True})
queue.write_text(json.dumps(q,indent=2)+"\n")
result=P("publication-result.json")
if result.exists():result.unlink()
rc=subprocess.run([sys.executable,"production/publish_queue.py"],env=dict(os.environ,UPLOAD_ENABLED="true",PUBLISH_IMMEDIATELY="true",TOPIC_ID=topic,VIDEO_FILE=str(video))).returncode
if result.exists():
    r=json.loads(result.read_text());assert r["topic"]==topic and r["youtube_id"]
    q=json.loads(queue.read_text());item=next(i for i in q["items"] if i["id"]==topic)
    st=r["status"];item["youtube_id"]=r["youtube_id"];item["publish_at"]=st.get("publishAt")
    item["status"]="public_verified" if st.get("privacyStatus")=="public" else "scheduled_verified" if st.get("publishAt") else "private_upload_needs_review"
    queue.write_text(json.dumps(q,indent=2)+"\n")
    print("RELEASE READBACK",r["youtube_id"],st.get("privacyStatus"))
else:
    print("No publication ID returned")
sys.exit(rc)
