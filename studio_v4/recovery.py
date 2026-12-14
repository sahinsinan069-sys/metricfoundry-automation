"""Bounded retries only for explicitly idempotent reads; writes reconcile separately."""
import time
from dataclasses import dataclass
TRANSIENT={408,429,500,502,503,504}
class CircuitOpen(RuntimeError):pass
class ReadFailure(RuntimeError):
    def __init__(self,status):
        self.status=status
        super().__init__(f"read failed: {status}")
@dataclass
class Breaker:
    limit:int=3
    cooldown:float=60.0
    failures:int=0
    opened_at:float|None=None
    def allow(self,now):
        if self.opened_at is not None:
            if now-self.opened_at<self.cooldown:raise CircuitOpen("cooldown")
            self.opened_at=None;self.failures=0
    def success(self):self.failures=0;self.opened_at=None
    def fail(self,now):
        self.failures+=1
        if self.failures>=self.limit:self.opened_at=now
def retry_read(call,breaker,attempts=3,sleep=time.sleep,clock=time.monotonic):
    if not 1<=attempts<=5:raise ValueError("attempt limit")
    for i in range(attempts):
        breaker.allow(clock())
        try:
            result=call()
            breaker.success()
            return result
        except (ReadFailure,TimeoutError,ConnectionError) as exc:
            if isinstance(exc,ReadFailure) and exc.status not in TRANSIENT:raise
            breaker.fail(clock())
            if i+1==attempts or breaker.opened_at is not None:raise
            sleep(min(8.0,2.0**i))
def recover_submission(state,receipt):
    if state in ("submitted","scheduled","reconciliation_required"):
        return {"action":"status_lookup_only","receipt":receipt} if receipt else {"action":"manual_reconciliation_required","receipt":None}
    if state=="delivered":return {"action":"do_not_resubmit","receipt":receipt}
    return {"action":"require_current_creator_approval","receipt":None}
