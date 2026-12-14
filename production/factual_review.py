"""Bilimsel/teknik iddiaların kaynak anlık görüntüleriyle TUTARLILIK denetimi.

Yapılan: her iddianın kaynak alıntısı, paketle saklanan kaynak anlık görüntüsünde (snapshot)
gerçekten geçiyor mu; iddiadaki sayılar alıntıda var mı; senaryodaki her sayı bir iddiayla
kapsanıyor mu; yüksek riskli iddialar insan incelemesi taşıyor mu.
YAPILMAYAN: kaynağın doğruluğu, kaynağın güncelliği, ağ erişimi. 'verification_level' bunu açıkça yazar.
Sayı sözcükleri ('three') kapsanmaz (bilinen sınır).
"""
import os, re
from urllib.parse import urlsplit
from quality_policy import make_result, finding, sha256_file, PASSED, FAILED, NOT_RUN, CRITICAL, MAJOR, MINOR
from whisper_script_match import normalize_text

CHECKER = "factual_review"
_NUM = re.compile(r"\d+(?:[.,]\d+)*")


STOP = {"that", "this", "with", "from", "have", "been", "into", "than", "then", "they", "their", "which", "would", "about", "there", "where", "while", "when", "also", "some", "such", "more"}

def content_tokens(text):
    return {t for t in normalize_text(text).split() if len(t) >= 4 and t not in STOP and not t.isdigit()}

# Conservative domain grouping, not proof of organizational independence.
# Common multi-label country suffixes are handled; unknown suffixes are grouped
# conservatively by the last two labels rather than credited as independent.
def domain_group(host):
    parts = host.lower().rstrip(".").split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in {"co.uk","org.uk","ac.uk","com.au","edu.au","co.jp","ac.jp","com.tr","edu.tr","co.in","ac.in","co.nz","com.br"}:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


_NEGATION = {"not", "never", "no", "cannot", "without", "neither", "nor", "doesn", "isn", "aren", "won", "can’t"}
def negated(text):
    return bool(set(normalize_text(text).split()) & _NEGATION)


def statements(text):
    return [normalize_text(s) for s in re.split(r"(?<=[.!?])\s+|\n+", text or "") if s.strip() and not s.strip().endswith("?")]


def numbers(text):
    out = set()
    for m in _NUM.findall(text):
        m = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", m).replace(",", ".")
        out.add(m.rstrip("."))
    return out


def check(claims_doc, script_text, package_dir):
    if not claims_doc or not claims_doc.get("claims"):
        return make_result(CHECKER, NOT_RUN, {"reason": "claims.json yok veya boş"},
                           [finding(MINOR, "NO_CLAIMS", "iddia kaydı olmadan doğrulama yapılamaz")])
    F, per_claim = [], {}
    claim_text_all = " ".join(c.get("text", "") for c in claims_doc["claims"])
    seen_claims = set()
    for c in claims_doc["claims"]:
        cid = c.get("id", "?")
        if cid in seen_claims or not c.get("text", "").strip():
            F.append(finding(MAJOR, "INVALID_CLAIM", f"{cid}: duplicate or empty claim"))
        seen_claims.add(cid)
        srcs = c.get("sources") or []
        need = 2 if c.get("risk") == "high" else 1
        if len({s.get("url") for s in srcs if s.get("url")}) < need:
            F.append(finding(MAJOR, "TOO_FEW_SOURCES", f"{cid}: {need} kaynak gerekli, {len(srcs)} var"))
        if c.get("risk") == "high" and not c.get("reviewed_by"):
            F.append(finding(MAJOR, "HIGH_RISK_NO_REVIEWER", f"{cid}: yüksek riskli iddia insan incelemesi taşımıyor"))
        claim_nums, supported = numbers(c.get("text", "")), set()
        valid_hosts, valid_hashes = set(), set()
        ok_src = 0
        valid_excerpts = []
        for s in srcs:
            url = urlsplit(str(s.get("url", "")))
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                F.append(finding(MAJOR, "SOURCE_NOT_HTTPS", f"{cid}/{s.get('id')}: https URL yok"))
                continue
            snap = os.path.realpath(os.path.join(package_dir, s.get("snapshot_file", "")))
            if not snap.startswith(os.path.realpath(package_dir) + os.sep) or not os.path.isfile(snap):
                F.append(finding(CRITICAL, "SNAPSHOT_MISSING", f"{cid}/{s.get('id')}: kaynak anlık görüntüsü yok"))
                continue
            if sha256_file(snap) != s.get("snapshot_sha256"):
                F.append(finding(CRITICAL, "SNAPSHOT_HASH_MISMATCH", f"{cid}/{s.get('id')}: anlık görüntü özeti uyuşmuyor"))
                continue
            text = open(snap, encoding="utf-8", errors="replace").read()
            exc = s.get("excerpt", "")
            if not exc.strip() or normalize_text(exc) not in normalize_text(text):
                F.append(finding(CRITICAL, "EXCERPT_NOT_IN_SNAPSHOT", f"{cid}/{s.get('id')}: alıntı kaynakta bulunamadı (uydurma atıf şüphesi)"))
                continue
            host = domain_group(url.hostname)
            digest = s.get('snapshot_sha256')
            if host in valid_hosts or digest in valid_hashes:
                continue
            valid_hosts.add(host)
            valid_hashes.add(digest)
            ok_src += 1
            supported |= numbers(exc)
            valid_excerpts.append(exc)
        if ok_src < need:
            F.append(finding(MAJOR, "INSUFFICIENT_VALID_SOURCES", f"{cid}: insufficient validated excerpts"))
        ct = content_tokens(c.get("text", ""))
        if valid_excerpts and ct:
            best = max(len(ct & content_tokens(e)) / len(ct) for e in valid_excerpts)
            if all(negated(e) != negated(c.get("text", "")) for e in valid_excerpts):
                F.append(finding(MAJOR, "CLAIM_NEGATION_CONFLICT", f"{cid}: possible polarity mismatch; editorial review required"))
            if best < 0.5:
                F.append(finding(MAJOR, "CLAIM_EXCERPT_UNRELATED", f"{cid}: lexical overlap {best:.2f}"))
        missing = claim_nums - supported
        if srcs and missing:
            F.append(finding(CRITICAL, "NUMBER_NOT_SUPPORTED", f"{cid}: {sorted(missing)} kaynak alıntısında yok"))
        per_claim[cid] = {"sources_ok": ok_src, "numbers": sorted(claim_nums)}
    uncovered = numbers(script_text or "") - numbers(claim_text_all)
    if uncovered:
        F.append(finding(MAJOR, "SCRIPT_NUMBER_UNCLAIMED", f"senaryodaki sayılar iddia kaydında yok: {sorted(uncovered)}"))
    # Exact normalized statement coverage is deliberately conservative. It
    # avoids silently passing unregistered nonnumeric assertions.
    registered = [normalize_text(c.get("text", "")) for c in claims_doc["claims"]]
    for sentence in statements(script_text):
        if sentence and not any(sentence == c or (" " + sentence + " ") in (" " + c + " ") for c in registered):
            F.append(finding(MAJOR, "SCRIPT_STATEMENT_UNCLAIMED", sentence[:160]))
    ev = {"verification_level": "excerpt_consistency", "claims_checked": len(per_claim), "per_claim": per_claim,
          "limitations": "Kaynağın kendisinin doğru/güncel olduğunu kanıtlamaz; ağ doğrulaması yapılmadı. Polarity ve domain gruplaması ihtiyatlı sezgisel denetimlerdir, anlamsal doğruluk veya bağımsız sahiplik kanıtı değildir."}
    return make_result(CHECKER, PASSED, ev, F)
