"""TikTok fail-closed policy; no platform API calls. Existing deliveries cannot be republished."""
import math
REVIEW_FIELDS={"naturalness":20,"pronunciation":20,"technical_terms":15,"sync":15,"captions":10,"loudness":5,"noise":5,"tempo":5,"pauses":5}
def evaluate(item,report,review=None,approval=None):
    reasons=[]
    if item.get("original_post_id") or item.get("platform_post_id") or item.get("publication_id"):reasons.append("existing delivery: repair preview only")
    if not isinstance(report,dict):report={}
    if report.get("video_sha256")!=item.get("candidate_sha256") or not item.get("candidate_sha256"):reasons.append("missing or stale media hash")
    if report.get("technical_pass") is not True or report.get("asr_pass") is not True:reasons.append("technical or independent ASR evidence missing")
    if report.get("voice_license_verified") is not True:reasons.append("voice license unresolved")
    if not isinstance(review,dict) or review.get("video_sha256")!=item.get("candidate_sha256"):reasons.append("human review missing or stale")
    else:
        scores=review.get("scores",{})
        if set(scores)!=set(REVIEW_FIELDS) or any(not isinstance(scores[k],(int,float)) or isinstance(scores[k],bool) or not math.isfinite(scores[k]) or not 0<=scores[k]<=v for k,v in REVIEW_FIELDS.items()):reasons.append("invalid score coverage")
        elif sum(scores.values())<85:reasons.append("review score below 85")
        if review.get("critical_defects")!=[] or not review.get("reviewer"):reasons.append("critical findings or reviewer unresolved")
    if not isinstance(approval,dict) or approval.get("platform")!="TIKTOK" or approval.get("video_sha256")!=item.get("candidate_sha256") or approval.get("approved") is not True:reasons.append("separate explicit publication approval missing")
    return {"decision":"BLOCK" if reasons else "ALLOW","reasons":reasons}
