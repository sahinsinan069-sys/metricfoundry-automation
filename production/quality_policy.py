"""Ortak kalite politikası v2: dört bağımsız boyut, imzalı kayıt, dosya bağları,
gölge/zorunlu mod. Yalnızca standart kütüphane.

Güven modeli (THREAT_MODEL.md'ye bakın): denetçi adı ve SHA-256 tek başına sahte
onayı önlemez. Bu yüzden (1) kaydı yalnızca orkestratör işi HMAC anahtarıyla imzalar,
(2) kapı imzayı ve bütün bağlı dosyaların özetini yeniden hesaplar, (3) PASSED için
denetçi başına yetki ve kanıt ister. Anahtara sahip bir adım hâlâ sahte kayıt
üretebilir; anahtarı yalnızca kalite işine verin.
"""
import argparse, hashlib, hmac, json, os, sys, tempfile
from datetime import datetime, timezone, timedelta

SCHEMA_VERSION = 2
DIMENSIONS = ("technical", "visual", "semantic", "policy")
PASSED, FAILED, NOT_RUN = "PASSED", "FAILED", "NOT_RUN"
STATUSES = (PASSED, FAILED, NOT_RUN)
ALLOWED_CHECKERS = {
    "technical": {"quality_check"},
    "visual": {"visual_sampling", "human_review"},
    "semantic": {"whisper_script_match", "source_verification", "semantic_composite", "human_review"},
    "policy": {"policy_check", "human_review"},
}
SEMANTIC_COMPONENTS = ("whisper_script_match", "factual_review")
REQUIRED_BINDINGS = ("video", "subtitles", "script", "metadata")
CRITICAL, MAJOR, MINOR = "CRITICAL", "MAJOR", "MINOR"
BLOCKING = (CRITICAL, MAJOR)


def _now():
    return datetime.now(timezone.utc)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def finding(severity, code, message, **extra):
    d = {"severity": severity, "code": code, "message": message}
    d.update(extra)
    return d


def make_result(checker, status, evidence=None, findings=None):
    """Denetçi çıktısı. Engelleyici bulgu varsa PASSED zorla FAILED olur."""
    findings = list(findings or [])
    if status == PASSED and any(f["severity"] in BLOCKING for f in findings):
        status = FAILED
    ev = dict(evidence or {})
    ev["findings"] = findings
    return {"checker": checker, "status": status, "evidence": ev}


def new_record(video_id, artifact_sha256=None, bindings=None):
    b = dict(bindings or {})
    if artifact_sha256 and "video" not in b:
        b["video"] = artifact_sha256
    return {
        "schema_version": SCHEMA_VERSION,
        "video_id": video_id,
        "artifact_sha256": artifact_sha256 or b.get("video"),
        "bindings": b,
        "dimensions": {d: {"status": NOT_RUN} for d in DIMENSIONS},
    }


def set_result(record, dimension, status, checker, evidence=None, reviewer=None, now=None):
    if dimension not in DIMENSIONS:
        raise ValueError(f"bilinmeyen boyut: {dimension}")
    if status not in STATUSES:
        raise ValueError(f"bilinmeyen durum: {status}")
    if status == PASSED:
        if checker not in ALLOWED_CHECKERS[dimension]:
            raise ValueError(f"{checker!r} '{dimension}' boyutunu geçirme yetkisine sahip değil")
        meaningful = {k: v for k, v in (evidence or {}).items() if k != "findings"}
        if not meaningful:
            raise ValueError("PASSED için kanıt (evidence) zorunlu")
        if checker == "human_review" and not reviewer:
            raise ValueError("human_review için reviewer zorunlu")
    entry = {"status": status, "checker": checker,
             "checked_at": (now or _now()).isoformat(), "evidence": evidence or {}}
    if reviewer:
        entry["reviewer"] = reviewer
    record["dimensions"][dimension] = entry
    return record


def migrate_legacy(old, video_id, technical_passed_flag="quality_passed"):
    """Eski tek bayrak asla PASSED üretmez; kayıt yeniden denetlenmelidir."""
    rec = new_record(video_id)
    rec["migrated_from_legacy"] = True
    rec["legacy_technical_flag"] = bool(old.get(technical_passed_flag))
    return rec


# ---------- imza ----------
def _canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _keybytes(key):
    return key if isinstance(key, bytes) else str(key).encode("utf-8")


def sign_record(record, key, key_id="k1", run_context=None):
    if not key:
        raise ValueError("imza anahtarı boş")
    if run_context is not None:
        record["run_context"] = run_context
    record.pop("signature", None)
    sig = hmac.new(_keybytes(key), _canon(record), hashlib.sha256).hexdigest()
    record["signature"] = {"alg": "HMAC-SHA256", "key_id": key_id, "value": sig}
    return record


def verify_signature(record, key):
    if not key:
        return False, "imza anahtarı yok: kayıt doğrulanamaz"
    s = record.get("signature")
    if not isinstance(s, dict) or s.get("alg") != "HMAC-SHA256" or not s.get("value"):
        return False, "kayıt imzasız"
    body = {k: v for k, v in record.items() if k != "signature"}
    want = hmac.new(_keybytes(key), _canon(body), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, str(s["value"])):
        return False, "imza geçersiz: kayıt değiştirilmiş veya yanlış anahtar"
    return True, "ok"


# ---------- paket ----------
def load_package(package_dir):
    """package.json: ad -> göreli yol. Dönüş: {'video_id','paths':{ad: mutlak yol}}."""
    with open(os.path.join(package_dir, "package.json"), encoding="utf-8") as f:
        pj = json.load(f)
    root = os.path.realpath(package_dir)
    paths = {}
    for name, rel in pj.get("files", {}).items():
        p = os.path.realpath(os.path.join(package_dir, rel))
        if not p.startswith(root + os.sep):
            raise ValueError(f"paket dışına çıkan yol: {rel}")
        paths[name] = p
    # Bind source files referenced by the claims document, even when not listed
    # explicitly by the renderer. Resolve only paths inside the package.
    if "claims" in paths and os.path.isfile(paths["claims"]):
        with open(paths["claims"], encoding="utf-8") as f:
            claims = json.load(f)
        claim_dir = os.path.dirname(paths["claims"])
        for claim in claims.get("claims", []):
            for source in claim.get("sources", []):
                rel = source.get("snapshot_file")
                if not isinstance(rel, str) or not rel or os.path.isabs(rel):
                    raise ValueError("invalid source snapshot path")
                p = os.path.realpath(os.path.join(claim_dir, rel))
                if not p.startswith(root + os.sep):
                    raise ValueError("source snapshot escapes package")
                name = "source_snapshot:" + os.path.relpath(p, root).replace(os.sep, "/")
                if name in paths and paths[name] != p:
                    raise ValueError("conflicting source snapshot binding")
                paths[name] = p
    policy = os.path.join(root, "platform_policy.snapshot.json")
    if os.path.lexists(policy):
        if os.path.islink(policy) or not os.path.isfile(policy):
            raise ValueError("invalid platform policy snapshot")
        if "platform_policy_snapshot" in paths and paths["platform_policy_snapshot"] != policy:
            raise ValueError("conflicting policy binding")
        paths["platform_policy_snapshot"] = policy
    return {"video_id": pj.get("video_id"), "paths": paths}


# ---------- kapı ----------
def can_publish(record, artifact_path=None, required=DIMENSIONS, max_age_hours=None, now=None,
                files=None, key=None, require_signature=False, strict=False):
    """(izin, nedenler). Kayıt yoksa/bozuksa/imzasızsa/eskiyse/dosya değiştiyse engeller."""
    if not isinstance(record, dict) or record.get("schema_version") != SCHEMA_VERSION:
        return False, ["kayıt yok veya şema sürümü uyumsuz"]
    if require_signature:
        ok, why = verify_signature(record, key)
        if not ok:
            return False, [why]  # imzasız kaydın geri kalanına güvenilmez
    reasons = []
    dims = record.get("dimensions", {})
    for d in required:
        e = dims.get(d)
        if not e or e.get("status") != PASSED:
            reasons.append(f"{d}: {(e or {}).get('status', NOT_RUN)}")
            continue
        meaningful = {k: v for k, v in (e.get("evidence") or {}).items() if k != "findings"}
        if e.get("checker") not in ALLOWED_CHECKERS[d] or not meaningful:
            reasons.append(f"{d}: PASSED ama denetçi/kanıt geçersiz")
        if strict and e.get("checker") == "human_review":
            if not str(e.get("reviewer") or "").strip():
                reasons.append(f"{d}: human reviewer missing")
            if (e.get("evidence") or {}).get("reviewed_bindings") != record.get("bindings"):
                reasons.append(f"{d}: human review bindings mismatch")
        if max_age_hours is not None:
            try:
                age = (now or _now()) - datetime.fromisoformat(e["checked_at"])
                if age < timedelta(minutes=-5):
                    reasons.append(f"{d}: checked_at is in the future")
                if age > timedelta(hours=max_age_hours):
                    reasons.append(f"{d}: sonuç {max_age_hours} saatten eski")
            except (KeyError, ValueError, TypeError):
                reasons.append(f"{d}: checked_at okunamadı")
    if strict:
        for f in collect_findings(record):
            if f.get("severity") in BLOCKING:
                reasons.append("blocking finding: " + str(f.get("code")))
        sem = dims.get("semantic", {})
        if sem.get("status") == PASSED and sem.get("checker") != "human_review":
            comps = (sem.get("evidence") or {}).get("components", {})
            for c in SEMANTIC_COMPONENTS:
                if comps.get(c) != PASSED:
                    reasons.append(f"semantic: bileşen {c} PASSED değil (Whisper eşleşmesi tek başına yeterli değil)")
        if record.get("artifact_sha256") != record.get("bindings", {}).get("video"):
            reasons.append("artifact hash differs from video binding")
        for n in REQUIRED_BINDINGS:
            if n not in record.get("bindings", {}):
                reasons.append(f"bağ eksik: {n}")
    if artifact_path is not None:
        want = record.get("artifact_sha256")
        if not want:
            reasons.append("kayıtta artifact_sha256 yok")
        elif not os.path.exists(artifact_path):
            reasons.append("video dosyası bulunamadı")
        elif sha256_file(artifact_path) != want:
            reasons.append("video dosyası kalite denetiminden sonra değişmiş")
    if files is not None:
        bindings = record.get("bindings", {})
        for name, path in files.items():
            want = bindings.get(name)
            if not want:
                reasons.append(f"kayıtta {name} bağı yok")
            elif not os.path.exists(path):
                reasons.append(f"{name} dosyası bulunamadı")
            elif sha256_file(path) != want:
                reasons.append(f"{name} dosyası kalite denetiminden sonra değişmiş")
        for name in bindings:
            if name not in files:
                reasons.append(f"{name} bağlı ama doğrulanacak dosya verilmedi")
    return (not reasons), reasons


def collect_findings(record):
    out = []
    for d, e in (record or {}).get("dimensions", {}).items():
        for f in (e.get("evidence") or {}).get("findings", []):
            out.append(dict(f, dimension=d))
        for comp, r in ((e.get("evidence") or {}).get("component_findings") or {}).items():
            for f in r:
                out.append(dict(f, dimension=d, component=comp))
    return out


def record_digest(record):
    return hashlib.sha256(_canon(record)).hexdigest()


def sign_decision(dec, key):
    dec.pop("decision_signature", None)
    dec["decision_signature"] = hmac.new(_keybytes(key), _canon(dec), hashlib.sha256).hexdigest()
    return dec


def verify_decision(dec, key):
    if not key or not isinstance(dec, dict) or not isinstance(dec.get("decision_signature"), str):
        return False
    body = {k: v for k, v in dec.items() if k != "decision_signature"}
    return hmac.compare_digest(hmac.new(_keybytes(key), _canon(body), hashlib.sha256).hexdigest(), dec["decision_signature"])


def evaluate_gate(record, mode, package_dir=None, key=None, max_age_hours=None):
    files = None
    if package_dir:
        pkg = load_package(package_dir)
        bound = (record or {}).get("bindings", {}) if isinstance(record, dict) else {}
        files = pkg["paths"]
    ok, reasons = can_publish(record, files=files, key=key, require_signature=True,
                              strict=True, max_age_hours=max_age_hours)
    if package_dir and "platform_policy_snapshot" not in files:
        reasons.append("missing platform policy snapshot")
        ok = False
    if package_dir and isinstance(record, dict) and pkg["video_id"] != record.get("video_id"):
        reasons.append("package video_id does not match signed record")
        ok = False
    dec = {"record_sha256": record_digest(record) if isinstance(record, dict) else None, "mode": mode, "video_id": (record or {}).get("video_id") if isinstance(record, dict) else None,
            "decision": "ALLOW" if ok else "BLOCK", "would_block": not ok, "reasons": reasons,
            "findings": collect_findings(record) if isinstance(record, dict) else [],
            "evaluated_at": _now().isoformat()}
    return sign_decision(dec, key) if key else dec


def save_json(obj, path):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


save_record = save_json


def load_record(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main(argv=None):
    p = argparse.ArgumentParser(description="Yayın kalite kapısı (workflow adımı)")
    p.add_argument("--record", required=True)
    p.add_argument("--video", help="eski mod: yalnızca video özeti")
    p.add_argument("--package", help="strict mod: package.json içeren klasör")
    p.add_argument("--mode", choices=("shadow", "enforce"))
    p.add_argument("--key-env", default="QUALITY_RECORD_KEY")
    p.add_argument("--max-age-hours", type=float)
    p.add_argument("--decision-out")
    a = p.parse_args(argv)
    mode = a.mode or os.environ.get("QUALITY_GATE_MODE", "enforce")
    if mode not in ("shadow", "enforce"):
        print(f"::error::geçersiz QUALITY_GATE_MODE={mode!r}"); return 2
    record = load_record(a.record)
    try:
        if a.package:
            dec = evaluate_gate(record, mode, a.package, os.environ.get(a.key_env), a.max_age_hours)
        else:
            ok, why = can_publish(record, a.video, max_age_hours=a.max_age_hours, key=os.environ.get(a.key_env), require_signature=True, strict=True)
            ok = False
            why.append("strict publication requires --package")
            dec = {"mode": mode, "decision": "ALLOW" if ok else "BLOCK", "would_block": not ok,
                   "reasons": why, "findings": collect_findings(record or {}), "evaluated_at": _now().isoformat()}
    except Exception as exc:  # kapı çökmesi: shadow'da yayını etkilemez, enforce'da engeller
        dec = {"mode": mode, "decision": "ERROR", "would_block": True, "reasons": [f"kapı hatası: {exc!r}"],
               "findings": [], "evaluated_at": _now().isoformat()}
    if a.decision_out:
        save_json(dec, a.decision_out)
    print(f"KAPI[{mode}]: {dec['decision']}" + (" (gölge: yayın davranışı değişmedi)" if mode == "shadow" and dec["would_block"] else ""))
    for r in dec["reasons"]:
        print(" -", r)
    for f in dec["findings"]:
        if f["severity"] in BLOCKING:  # kritik hatalar asla gizlenmez
            print(f"::error::[{f['severity']}] {f.get('dimension')}: {f['code']} {f['message']}")
    if mode == "shadow":
        return 0
    return 0 if dec["decision"] == "ALLOW" else 1


if __name__ == "__main__":
    sys.exit(main())
