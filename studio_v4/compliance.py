"""Media inventory gate: documentary evidence is required, not self-issued licenses."""
from .control import file_hash
def check_assets(assets,realistic_ai,ai_label):
    issues=[]
    if not assets:issues.append("missing_asset_inventory")
    if realistic_ai and ai_label is not True:issues.append("missing_ai_label")
    seen=set()
    for a in assets:
        ident=a.get("asset_id")
        if not ident or ident in seen:issues.append("missing_or_duplicate_asset_id")
        seen.add(ident)
        if any(not a.get(k) for k in ("source","rights_holder","license_reference","sha256")):
            issues.append("incomplete_rights_evidence")
        if a.get("commercial_use_confirmed") is not True:issues.append("commercial_rights_unverified")
        if a.get("unauthorized_likeness") is not False:issues.append("likeness_unverified")
        if a.get("path"):
            try:
                if file_hash(a["path"])!=a.get("sha256"):issues.append("asset_changed")
            except OSError:issues.append("asset_missing")
    return {"eligible":not issues,"issues":sorted(set(issues)),
            "note":"Evidence inventory only; independent reviewer must verify actual rights."}
