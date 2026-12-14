"""Fail-closed budget, approval fingerprints and durable local state."""
import hashlib, json, math, sqlite3
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager
from dataclasses import dataclass
def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def file_hash(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()
@dataclass(frozen=True)
class Provider:
    name:str
    capabilities:tuple
    verified:bool=False
    enabled:bool=False
    cost_cents:int|None=None
    license_verified:bool=False
PROVIDERS = (
    Provider("local_ffmpeg",("technical_animation",),True,True,0,True),
    Provider("vidiq",("text_to_video","image_to_video","voiceover")),
    Provider("veo",("text_to_video","image_to_video")),
    Provider("sora",("text_to_video",)),
    Provider("kling",("text_to_video","image_to_video")),
    Provider("runway",("text_to_video","image_to_video")),
    Provider("luma",("text_to_video","image_to_video")),
    Provider("heygen",("avatar","lip_sync")),
    Provider("elevenlabs",("voiceover",)),
    Provider("hedra",("avatar","lip_sync")),
    Provider("hailuo",("text_to_video","image_to_video")),
    Provider("pika",("image_to_video",)),
    Provider("wan_comfyui",("text_to_video","image_to_video")),
)
def route(capability, budget_cents=0, providers=PROVIDERS, excluded=()):
    if type(budget_cents) is not int or budget_cents<0: raise ValueError("invalid budget")
    candidates=[p for p in providers if p.name not in excluded and capability in p.capabilities and p.verified and p.enabled and p.license_verified
                and type(p.cost_cents) is int and 0<=p.cost_cents<=budget_cents]
    return min(candidates,key=lambda p:p.cost_cents) if candidates else None
class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(key TEXT PRIMARY KEY, state TEXT NOT NULL, receipt TEXT);
        CREATE TABLE IF NOT EXISTS spend(key TEXT PRIMARY KEY, day TEXT NOT NULL, cents INTEGER NOT NULL CHECK(cents>=0));
        """)
    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
    def reserve(self,key,cents,day_cap):
        if type(cents) is not int or type(day_cap) is not int or cents<0 or day_cap<0: raise ValueError("integer cents required")
        day=datetime.now(timezone.utc).date().isoformat()
        with self.tx():
            prior=self.db.execute("SELECT cents FROM spend WHERE key=?",(key,)).fetchone()
            if prior is not None: return False
            spent=self.db.execute("SELECT COALESCE(SUM(cents),0) FROM spend WHERE day=?",(day,)).fetchone()[0]
            if spent+cents>day_cap: return False
            self.db.execute("INSERT INTO spend VALUES(?,?,?)",(key,day,cents))
            return True
    def claim(self,key):
        with self.tx():
            return self.db.execute("INSERT OR IGNORE INTO jobs VALUES(?, 'claimed', NULL)",(key,)).rowcount==1
    def transition(self,key,expected,new,receipt=None):
        allowed={"claimed":{"draft","failed"},"draft":{"approved","failed"},"approved":{"submitted","failed"},
                 "submitted":{"scheduled","delivered","reconciliation_required","failed"},
                 "scheduled":{"delivered","reconciliation_required","failed"},
                 "reconciliation_required":{"delivered","failed"}}
        if new not in allowed.get(expected,set()): raise ValueError("invalid transition")
        if new in {"submitted","scheduled","delivered","reconciliation_required"} and not receipt: raise ValueError("receipt required")
        with self.tx():
            return self.db.execute("UPDATE jobs SET state=?,receipt=COALESCE(?,receipt) WHERE key=? AND state=?",(new,receipt,key,expected)).rowcount==1
    def close(self): self.db.close()
def approval_payload(manifest):
    keys=("platform","account_ref","video_sha256","caption","privacy","comments","music_confirmed","ai_label","publish_at","revision")
    return {k:manifest[k] for k in keys}
def validate_approval(manifest,approval,verified_creator_options):
    """Pure gate. Caller must obtain trusted approval from actual creator UI, never self-sign."""
    try:
        p=approval_payload(manifest)
        if p["platform"]!="TIKTOK" or not p["account_ref"] or not p["revision"]: return False
        if p["privacy"] not in verified_creator_options: return False
        if type(p["comments"]) is not bool or p["music_confirmed"] is not True or type(p["ai_label"]) is not bool: return False
        if not isinstance(p["video_sha256"],str) or len(p["video_sha256"])!=64 or any(c not in "0123456789abcdef" for c in p["video_sha256"]): return False
        if p["publish_at"]:
            dt=datetime.fromisoformat(p["publish_at"].replace("Z","+00:00"))
            if dt.tzinfo is None or dt<=datetime.now(timezone.utc): return False
        return approval.get("explicit") is True and approval.get("digest")==fingerprint(p) and bool(approval.get("receipt"))
    except (KeyError,ValueError,TypeError,AttributeError): return False
