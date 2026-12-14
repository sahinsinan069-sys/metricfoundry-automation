"""Bütün denetçileri çalıştırır, sonuçları dosya özetlerine bağlar, kaydı imzalar, kapı kararını yazar.

Teknik denetim mevcut quality_check.py'den gelir: paketteki technical_report.json
({"passed": bool, "video_sha256": "...", "checks": {...}}) okunur. Rapor başka bir videoya aitse
(ör. ses düzeltmesinden sonra video değişti) FAILED olur -> yeniden denetim zorunlu.
"""
import argparse, json, os, sys
import quality_policy as qp
import whisper_script_match as wsm
import visual_sampling as vs
import factual_review as fr
import policy_check as pc
from quality_policy import make_result, finding, PASSED, FAILED, NOT_RUN, CRITICAL, MAJOR, MINOR

DEFAULT_POLICY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "platform_policy.json")


def _json(path):
    return json.load(open(path, encoding="utf-8")) if path and os.path.isfile(path) else None


def _text(path):
    return open(path, encoding="utf-8").read() if path and os.path.isfile(path) else None


def _guard(checker, fn):
    try:
        return fn()
    except Exception as exc:
        return make_result(checker, NOT_RUN, {"error": repr(exc)}, [finding(MAJOR, "CHECKER_CRASH", f"{checker}: {exc!r}")])


def technical_from_report(report, video_sha):
    if report is None:
        return make_result("quality_check", NOT_RUN, {"reason": "technical_report.json yok"},
                           [finding(MINOR, "NO_TECHNICAL_REPORT", "mevcut quality_check çıktısı pakete eklenmeli")])
    if report.get("video_sha256") != video_sha:
        return make_result("quality_check", FAILED, {"reason": "rapor başka bir videoya ait"},
                           [finding(CRITICAL, "TECHNICAL_REPORT_STALE", "video denetimden sonra değişmiş; yeniden denetim gerekli")])
    if report.get("passed") is not True:
        return make_result("quality_check", FAILED, {"checks": report.get("checks", {})},
                           [finding(CRITICAL, "TECHNICAL_FAILED", "teknik kontrol başarısız")])
    return make_result("quality_check", PASSED, {"checks": report.get("checks", {}), "report_video_sha256": video_sha})


def semantic_composite(w, f):
    comps = {"whisper_script_match": w["status"], "factual_review": f["status"]}
    fl = [dict(x, component="whisper_script_match") for x in w["evidence"].get("findings", [])] + \
         [dict(x, component="factual_review") for x in f["evidence"].get("findings", [])]
    st = FAILED if FAILED in comps.values() else PASSED if all(v == PASSED for v in comps.values()) else NOT_RUN
    ev = {"components": comps, "whisper": {k: v for k, v in w["evidence"].items() if k not in ("findings", "limitations")},
          "factual": {k: v for k, v in f["evidence"].items() if k not in ("findings", "limitations")},
          "note": "Whisper eşleşmesi bilimsel doğruluk kanıtı değildir; her iki bileşen PASSED olmalıdır."}
    return make_result("semantic_composite", st, ev, fl)


def run(package_dir, key=None, mode="shadow", policy_path=None, frame_provider=None, duration_provider=None,
        transcribe=False, run_context=None, out_dir=None):
    pkg = qp.load_package(package_dir)
    paths = pkg["paths"]
    for n in qp.REQUIRED_BINDINGS:
        if n not in paths or not os.path.isfile(paths[n]):
            raise ValueError(f"zorunlu paket dosyası yok: {n}")
    policy = _json(policy_path or DEFAULT_POLICY)
    if policy is not None:
        # Persist exactly the policy object used in this audit. The subsequent
        # gate rehashes it rather than trusting mutable external configuration.
        qp.save_json(policy, os.path.join(package_dir, "platform_policy.snapshot.json"))
    pkg = qp.load_package(package_dir)
    paths = pkg["paths"]
    bindings = {n: qp.sha256_file(p) for n, p in paths.items() if os.path.isfile(p)}
    vid = pkg["video_id"] or "unknown"
    video = paths["video"]
    scenario, manifest = _json(paths.get("scenario")), _json(paths.get("render_manifest"))
    script, srt = _text(paths["script"]), _text(paths["subtitles"])
    dp = duration_provider or vs.probe_duration
    d = _guard("duration", lambda: dp(video))
    dur = d if isinstance(d, (int, float)) else None

    tech = _guard("quality_check", lambda: technical_from_report(_json(paths.get("technical_report")), bindings["video"]))
    transcript = _text(paths.get("transcript"))
    if transcript is None and transcribe:
        try:
            tr = wsm.transcribe(video); transcript = tr["text"]
        except wsm.BackendUnavailable:
            transcript = None
    elif transcript is not None:
        transcript = wsm.load_transcript(paths["transcript"])[0]
    w = _guard("whisper_script_match", lambda: wsm.check(script, srt, transcript, dur))
    # Legacy test fixtures are not independent speech evidence. If a supplied
    # transcript advertises a video hash, that hash must match the actual bytes.
    if paths.get("transcript") and os.path.isfile(paths["transcript"]):
        try:
            td = _json(paths["transcript"])
        except (ValueError, TypeError):
            td = None
        if isinstance(td, dict) and "video_sha256" in td:
            if td.get("video_sha256") != bindings["video"] or td.get("status") != "PASSED":
                w = make_result("whisper_script_match", FAILED, {}, [finding(CRITICAL, "TRANSCRIPT_PROVENANCE_MISMATCH", "ASR report failed or belongs to different video bytes")])
    f = _guard("factual_review", lambda: fr.check(_json(paths.get("claims")), script, os.path.dirname(paths["claims"]) if "claims" in paths else package_dir))
    vis = _guard("visual_sampling", lambda: vs.check(video, scenario, manifest, bindings["video"], frame_provider, duration_provider))
    pol = _guard("policy_check", lambda: pc.check(_json(paths["metadata"]), _json(paths.get("assets")), policy))
    sem = semantic_composite(w, f)

    rec = qp.new_record(vid, bindings["video"], bindings)
    for dim, res in (("technical", tech), ("visual", vis), ("semantic", sem), ("policy", pol)):
        qp.set_result(rec, dim, res["status"], res["checker"], res["evidence"])
    ctx = run_context if run_context is not None else {k: os.environ.get(k) for k in
          ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA", "GITHUB_WORKFLOW") if os.environ.get(k)}
    if key:
        qp.sign_record(rec, key, run_context=ctx or None)
    else:
        rec["unsigned"] = True
    dec = qp.evaluate_gate(rec, mode, package_dir, key)
    if out_dir:
        qp.save_json(rec, os.path.join(out_dir, "quality_record.json"))
        qp.save_json(dec, os.path.join(out_dir, "quality_decision.json"))
    return rec, dec


def add_review(record_path, package_dir, dimension, reviewer, note, key):
    """İnsan incelemesi: imza geçerli ve dosyalar değişmemişse kaydı yeniden imzalar."""
    rec = qp.load_record(record_path)
    ok, why = qp.verify_signature(rec or {}, key)
    if not ok:
        raise ValueError(f"mevcut kayıt doğrulanamadı: {why}")
    pkg = qp.load_package(package_dir)
    for n, h in rec["bindings"].items():
        if qp.sha256_file(pkg["paths"][n]) != h:
            raise ValueError(f"{n} değişmiş; önce yeniden denetim yapın")
    prior = rec["dimensions"].get(dimension, {})
    if prior.get("status") == FAILED or any(f.get("severity") in qp.BLOCKING for f in prior.get("evidence", {}).get("findings", [])):
        raise ValueError("failed or blocking review requires correction and fresh audit")
    if not str(note or "").strip() or not str(reviewer or "").strip():
        raise ValueError("reviewer and review note required")
    if set(pkg["paths"]) != set(rec["bindings"]):
        raise ValueError("package binding set changed; re-audit required")
    qp.set_result(rec, dimension, PASSED, "human_review", {"note": note, "reviewed_bindings": dict(rec["bindings"])}, reviewer=reviewer)
    qp.sign_record(rec, key, key_id=rec["signature"].get("key_id", "k1"))
    qp.save_json(rec, record_path)
    return rec


def main(argv=None):
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run"); r.add_argument("--package", required=True); r.add_argument("--out", required=True)
    r.add_argument("--mode", choices=("shadow", "enforce")); r.add_argument("--transcribe", action="store_true")
    v = sp.add_parser("review"); v.add_argument("--record", required=True); v.add_argument("--package", required=True)
    v.add_argument("--dimension", choices=qp.DIMENSIONS, required=True); v.add_argument("--reviewer", required=True); v.add_argument("--note", required=True)
    a = p.parse_args(argv)
    key = os.environ.get("QUALITY_RECORD_KEY")
    if a.cmd == "review":
        add_review(a.record, a.package, a.dimension, a.reviewer, a.note, key); print("inceleme kaydedildi"); return 0
    mode = a.mode or os.environ.get("QUALITY_GATE_MODE", "shadow")
    try:
        rec, dec = run(a.package, key, mode, transcribe=a.transcribe, out_dir=a.out)
    except Exception as exc:
        dec = {"mode": mode, "decision": "ERROR", "would_block": True, "reasons": [repr(exc)], "findings": []}
        qp.save_json(dec, os.path.join(a.out, "quality_decision.json"))
    print(f"KALİTE[{mode}]: {dec['decision']}")
    for x in dec["reasons"]:
        print(" -", x)
    for f in dec["findings"]:
        if f["severity"] in qp.BLOCKING:
            print(f"::error::[{f['severity']}] {f.get('dimension')}: {f['code']} {f['message']}")
    return 0 if (mode == "shadow" or dec["decision"] == "ALLOW") else 1


if __name__ == "__main__":
    sys.exit(main())
