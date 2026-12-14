"""Honor the existing main repository's zero-spend policy before any V4 render."""
import json
from pathlib import Path
from production.provider_router import select_provider
from .control import route
POLICY=Path(__file__).resolve().parents[1]/"production"/"studio-budget.json"
def require_local_render(policy=None):
    if policy is None:policy=json.loads(POLICY.read_text())
    if policy.get("currency")!="TRY" or policy.get("allow_unknown_cost") is not False or policy.get("allow_auto_upgrade") is not False:
        raise PermissionError("Canonical zero-spend constraints missing")
    p=route("technical_animation",budget_cents=0)
    if not p or p.name!="local_ffmpeg":raise PermissionError("Local provider unavailable")
    return select_provider(p.name,policy)
