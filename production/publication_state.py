"""Reconcile known YouTube video IDs with authoritative direct API responses."""
from datetime import datetime,timezone
def reconcile_known(queue,known,channel_id):
    for item in queue["items"]:
        if not item.get("youtube_id"):continue
        v=known.get(item["youtube_id"])
        if not v:continue
        if v.get("id")!=item["youtube_id"] or v.get("snippet",{}).get("channelId")!=channel_id:continue
        st=v.get("status",{});privacy=st.get("privacyStatus")
        if st.get("uploadStatus") in ("failed","rejected","deleted"):
            item["status"]="private_upload_needs_review"
        elif privacy=="public" and st.get("uploadStatus")=="processed":
            item["status"]="public_verified"
            item.pop("publish_at",None)
        elif privacy=="private" and st.get("publishAt"):
            item["status"]="scheduled_verified";item["publish_at"]=st["publishAt"]
        elif privacy in ("private","unlisted"):
            item["status"]="private_upload_needs_review"
            item.pop("publish_at",None)
