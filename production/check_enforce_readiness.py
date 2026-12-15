"""Gölge modu kayıtlarına bakıp zorunlu kapıya geçişe hazır olup olmadığımızı söyler.
Girdi: quality_record.json + quality_decision.json içeren artifact klasörleri (rekürsif aranır).
Çıkış: 0 = HAZIR, 1 = HAZIR DEĞİL. Etkinleştirmeyi otomatik yapmaz; karar insana aittir.
"""
import argparse, json, os, sys
import quality_policy as qp


def replayable_allow(record, decision, folder, key):
    """Require every signed package byte, not merely a signed diagnostic ALLOW."""
    if not key or decision.get("mode") != "shadow" or decision.get("decision") != "ALLOW":
        return False
    try:
        if not qp.verify_signature(record,key)[0] or not qp.verify_decision(decision,key):
            return False
        if decision.get("record_sha256") != qp.record_digest(record) or decision.get("video_id") != record.get("video_id"):
            return False
        boundary=os.path.join(folder,"retention-boundary.json")
        if os.path.exists(boundary):
            with open(boundary,encoding="utf-8") as f:
                if json.load(f).get("deployment_allowed") is False:
                    return False
        replay=qp.evaluate_gate(record,"shadow",folder,key)
        return replay.get("decision")=="ALLOW"
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return False


def evaluate(root, key, min_runs=10, min_videos=3, trusted_runs=None, require_provenance=False):
    recs, decs = [], []
    pair_errors = []
    replayable = 0
    for d, _, fs in os.walk(root):
        if ("quality_record.json" in fs) != ("quality_decision.json" in fs):
            pair_errors.append("missing colocated record or decision")
        if "quality_record.json" in fs:
            recs.append(json.load(open(os.path.join(d, "quality_record.json"), encoding="utf-8")))
        if "quality_decision.json" in fs:
            decs.append(json.load(open(os.path.join(d, "quality_decision.json"), encoding="utf-8")))
        if "quality_record.json" in fs and "quality_decision.json" in fs:
            record, decision = recs[-1], decs[-1]
            if not qp.verify_decision(decision, key):
                pair_errors.append("invalid decision signature")
            if decision.get("record_sha256") != qp.record_digest(record):
                pair_errors.append("decision record digest mismatch")
            if record.get("video_id") != decision.get("video_id"):
                pair_errors.append("record/decision video identity mismatch")
            if decision.get("decision") not in ("ALLOW", "BLOCK") or decision.get("would_block") is not (decision.get("decision") == "BLOCK"):
                pair_errors.append("invalid decision state")
            # JSON persistence sorts object keys. Compare exact findings as a
            # multiset, retaining duplicates but ignoring dimension iteration order.
            want = sorted(json.dumps(f, sort_keys=True, ensure_ascii=False) for f in qp.collect_findings(record))
            got = sorted(json.dumps(f, sort_keys=True, ensure_ascii=False) for f in decision.get("findings", []))
            if got != want:
                pair_errors.append("record/decision findings mismatch")
            if decision.get("decision") == "ALLOW":
                if require_provenance and replayable_allow(record, decision, d, key):
                    replayable += 1
                allowed, reasons = qp.can_publish(record, key=key, require_signature=True, strict=True)
                if not allowed:
                    pair_errors.append("ALLOW contradicts recomputed signed record: " + "; ".join(reasons))
                if "platform_policy_snapshot" not in record.get("bindings", {}):
                    pair_errors.append("ALLOW missing signed policy snapshot")
    why = list(pair_errors)
    run_ids = [str((r.get("run_context") or {}).get("GITHUB_RUN_ID") or "") for r in recs]
    if not all(run_ids) or len(set(run_ids)) != len(run_ids):
        why.append("missing or duplicate independent GitHub run IDs")
    # Do not trust run IDs merely because the record contains an HMAC.
    # A production CLI requires an independently collected GitHub API inventory.
    if require_provenance:
        for r in recs:
            ctx = r.get("run_context") or {}
            rid = str(ctx.get("GITHUB_RUN_ID") or "")
            p = (trusted_runs or {}).get(rid)
            if not p or p.get("status") != "completed" or p.get("conclusion") != "success" or p.get("head_branch") != "main" or p.get("head_sha") != ctx.get("GITHUB_SHA") or p.get("run_attempt") != ctx.get("GITHUB_RUN_ATTEMPT") or p.get("workflow") != ctx.get("GITHUB_WORKFLOW") or p.get("record_sha256") != qp.record_digest(r):
                why.append("unverified external run provenance: " + rid)
        if replayable < 1:
            why.append("no independently proven replayable ALLOW with every signed package byte retained")
        if not any(d.get("decision")=="BLOCK" for d in decs):
            why.append("no real BLOCK example in independent shadow inventory")
        if not trusted_runs:
            why.append("trusted external GitHub run inventory missing")
        if len({r.get("artifact_sha256") for r in recs}) != len(recs):
            why.append("duplicate actual video bytes across shadow runs")
    fingerprints = [json.dumps(r, sort_keys=True) for r in recs]
    if len(set(fingerprints)) != len(fingerprints):
        why.append("duplicate quality records")
    if len(recs) != len(decs):
        why.append("record/decision count mismatch")
    if any(d.get("mode") != "shadow" for d in decs):
        why.append("non-shadow decision present")
    if len(decs) < min_runs:
        why.append(f"yetersiz gölge koşusu: {len(decs)}/{min_runs}")
    if len({r.get("video_id") for r in recs}) < min_videos:
        why.append(f"yetersiz farklı video: {len({r.get('video_id') for r in recs})}/{min_videos}")
    if any(d.get("decision") == "ERROR" for d in decs):
        why.append("kapı ERROR üreten koşu var")
    crashes = [f for r in recs for f in qp.collect_findings(r) if f["code"] == "CHECKER_CRASH"]
    if crashes:
        why.append(f"{len(crashes)} denetçi çökmesi")
    if not key:
        why.append("imza anahtarı verilmedi: imzalar doğrulanamadı")
    else:
        bad = [r.get("video_id") for r in recs if not qp.verify_signature(r, key)[0]]
        if bad:
            why.append(f"imzası geçersiz kayıtlar: {bad}")
    for dim in qp.DIMENSIONS:
        if not any(r.get("dimensions", {}).get(dim, {}).get("status") == qp.PASSED for r in recs):
            why.append(f"{dim} boyutu hiçbir kayıtta PASSED olmadı (denetçi doğrulanmadı)")
    info = {"replayable_allow": replayable if require_provenance else None, "runs": len(decs), "would_block": sum(1 for d in decs if d.get("would_block")),
            "blocking_findings": sum(1 for r in recs for f in qp.collect_findings(r) if f["severity"] in qp.BLOCKING)}
    return (not why), why, info


def main(argv=None):
    p = argparse.ArgumentParser(); p.add_argument("root"); p.add_argument("--min-runs", type=int, default=10)
    p.add_argument("--min-videos", type=int, default=3)
    p.add_argument("--trusted-runs", required=True, help="independently collected GitHub API run and artifact inventory")
    a = p.parse_args(argv)
    with open(a.trusted_runs, encoding="utf-8") as f:
        trusted = json.load(f)
    ok, why, info = evaluate(a.root, os.environ.get("QUALITY_RECORD_KEY"), a.min_runs, a.min_videos, trusted_runs=trusted, require_provenance=True)
    print("HAZIR" if ok else "HAZIR DEĞİL", json.dumps(info, ensure_ascii=False))
    for w in why:
        print(" -", w)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
