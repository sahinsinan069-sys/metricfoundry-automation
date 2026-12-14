"""Strict, read-only TikTok release preflight. No credentials or upload action.
This supplements the legacy scoring gate; only authenticated publishing code may
ever consume ALLOW. In repair mode every candidate remains blocked.
"""
import re, math
from datetime import datetime, timezone, timedelta
from tiktok_v4.gate import evaluate
def hexsha(v):return isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) is not None
def canon_topic(v):return re.sub(r"[^a-z0-9]+","-",v.lower()).strip("-") if isinstance(v,str) else ""
def decision(item,report,ledger,review=None,approval=None,now=None):
    if not all(isinstance(x,dict) for x in (item,report,ledger)):return {"decision":"BLOCK","reasons":["malformed evidence"]}
    reasons=[]
    if ledger.get("automatic_publish") is not True:reasons.append("automatic publication disabled")
    if ledger.get("platform")!="TIKTOK":reasons.append("wrong platform ledger")
    sha=item.get("candidate_sha256")
    if not hexsha(sha):reasons.append("invalid candidate hash")
    topic=canon_topic(item.get("topic"))
    if not topic:reasons.append("missing canonical topic")
    history=ledger.get("history")
    if not isinstance(history,list) or any(not isinstance(x,dict) for x in history):
        reasons.append("malformed delivery ledger");history=[]
    else:
        ids=[x.get("platform_post_id") for x in history]
        if any(not isinstance(x,str) or not x.isdecimal() for x in ids) or len(ids)!=len(set(ids)):reasons.append("invalid or duplicate ledger ID")
    for old in history:
        if canon_topic(old.get("topic"))==topic or old.get("candidate_sha256")==sha or old.get("platform_post_id")==item.get("original_post_id"):
            reasons.append("existing delivery lock")
    if not isinstance(review,dict):review={}
    if not isinstance(review.get("scores"),dict):review={}
    if not isinstance(approval,dict):approval={}
    try:
        base=evaluate(item,report,review,approval)
        reasons.extend(base["reasons"])
    except (ValueError,TypeError,KeyError,AttributeError):
        reasons.append("malformed review")
    if not item.get("account_id") or approval.get("account_id")!=item.get("account_id"):reasons.append("approval account mismatch")
    if not item.get("draft_revision") or approval.get("draft_revision")!=item.get("draft_revision"):reasons.append("approval revision mismatch")
    if approval.get("topic")!=topic:reasons.append("approval topic mismatch")
    if not hexsha(report.get("evidence_sha256")) or approval.get("evidence_sha256")!=report.get("evidence_sha256"):reasons.append("approval evidence mismatch")
    if review.get("evidence_sha256")!=report.get("evidence_sha256"):reasons.append("review evidence mismatch")
    try:
        stamp=datetime.fromisoformat(approval["approved_at"])
        age=(now or datetime.now(timezone.utc))-stamp
        if age<timedelta(0) or age>timedelta(hours=24):reasons.append("approval expired or future dated")
    except (ValueError,TypeError,KeyError):reasons.append("invalid approval time")
    return {"decision":"BLOCK" if reasons else "ALLOW","reasons":sorted(set(reasons)),"scope":"read-only policy; authentic external approval and atomic publication reservation still required"}
