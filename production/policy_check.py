"""Telif/lisans, sentetik içerik bildirimi ve platform metadata uygunluğu.

Sınırlar config/platform_policy.json'dan gelir; 'last_verified' null ise kanıta
'platform_limits_verified: false' yazılır (limitler resmî belgeyle teyit edilmemiştir).
"""
from quality_policy import make_result, finding, PASSED, FAILED, NOT_RUN, CRITICAL, MAJOR, MINOR

CHECKER = "policy_check"


def check(metadata, assets_doc, policy, platform="youtube"):
    if metadata is None or assets_doc is None:
        return make_result(CHECKER, NOT_RUN, {"reason": "metadata veya assets.json yok"},
                           [finding(MINOR, "NO_POLICY_INPUT", "lisans/metadata girdisi olmadan denetim yapılamaz")])
    F = []
    if not isinstance(assets_doc.get("assets"), list) or not assets_doc["assets"]:
        return make_result(CHECKER, NOT_RUN, {"reason": "empty asset inventory"},
                           [finding(MAJOR, "EMPTY_ASSET_INVENTORY", "asset provenance required")])
    if not policy:
        return make_result(CHECKER, NOT_RUN, {"reason": "platform policy not verified"},
                           [finding(MAJOR, "UNVERIFIED_PLATFORM_POLICY", "official policy verification required")])
    lic = {x.lower() for x in policy["license_allowlist"]}
    attr_lic = {x.lower() for x in policy.get("attribution_required_licenses", [])}
    desc = metadata.get("description", "")
    seen = set()
    for a in assets_doc.get("assets", []):
        aid = a.get("id", "?")
        if aid in seen:
            F.append(finding(MAJOR, "DUPLICATE_ASSET_ID", aid))
        seen.add(aid)
        l = str(a.get("license", "")).lower()
        if not l:
            F.append(finding(CRITICAL, "LICENSE_MISSING", f"{aid}: lisans belirtilmemiş"))
        elif l not in lic:
            F.append(finding(CRITICAL, "LICENSE_NOT_ALLOWED", f"{aid}: '{a.get('license')}' izinli listede değil"))
        elif (l in attr_lic or a.get("attribution_required")) and (not a.get("attribution_text") or a["attribution_text"] not in desc):
            F.append(finding(MAJOR, "ATTRIBUTION_MISSING", f"{aid}: atıf metni açıklamada yok"))
        if l != "own-created" and not str(a.get("source_url", "")).startswith("https://"):
            F.append(finding(MAJOR, "ASSET_SOURCE_MISSING", f"{aid}: kaynak URL yok"))
    lim = policy["platforms"][platform]
    if not metadata.get("title") or len(metadata["title"]) > lim["title_max"]:
        F.append(finding(MAJOR, "TITLE_LENGTH", f"başlık 1..{lim['title_max']} karakter olmalı"))
    if len(desc.encode("utf-8")) > lim["description_max"]:
        F.append(finding(MAJOR, "DESCRIPTION_LENGTH", "açıklama çok uzun"))
    if sum(len(t) + (2 if " " in t else 0) for t in metadata.get("tags", [])) + max(0, len(metadata.get("tags", [])) - 1) > lim["tags_total_max"]:
        F.append(finding(MAJOR, "TAGS_LENGTH", "etiketler çok uzun"))
    fmt, dur = metadata.get("format"), metadata.get("duration_s")
    if fmt == "short" and dur is not None and dur > lim["short_max_seconds"]:
        F.append(finding(MAJOR, "SHORT_TOO_LONG", f"{dur}s > {lim['short_max_seconds']}s"))
    if any(c in metadata.get("title", "") + desc for c in "<>"):
        F.append(finding(MAJOR, "INVALID_METADATA_CHARACTERS", "YouTube forbids angle brackets"))
    if metadata.get("made_for_kids") is None:
        F.append(finding(MAJOR, "MADE_FOR_KIDS_UNSET", "çocuklara özel bayrağı belirtilmemiş"))
    disc, real = metadata.get("synthetic_disclosure"), metadata.get("contains_realistic_synthetic")
    if real is None or disc is None:
        F.append(finding(MAJOR, "SYNTHETIC_FLAGS_UNSET", "sentetik içerik bayrakları belirtilmemiş"))
    elif real and not disc:
        F.append(finding(CRITICAL, "SYNTHETIC_DISCLOSURE_MISSING", "gerçekçi sentetik içerik var, bildirim yok"))
    ev = {"scope": "declared_license_and_metadata", "assets_checked": len(seen), "platform": platform,
          "platform_limits_verified": bool(policy.get("last_verified")),
          "limitations": "Beyan edilen lisansların doğruluğu ve içerik politikası ihlalleri otomatik doğrulanmaz."}
    if not ev["platform_limits_verified"]:
        F.append(finding(MINOR, "UNVERIFIED_PLATFORM_POLICY", "official policy verification required"))
        return make_result(CHECKER, NOT_RUN, ev, F)
    return make_result(CHECKER, PASSED, ev, F)
