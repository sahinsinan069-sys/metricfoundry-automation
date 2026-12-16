from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import json
def next_slots(now=None):
    now=now or datetime.now(timezone.utc)
    tz=ZoneInfo("Europe/Istanbul")
    local=now.astimezone(tz)
    slots=[]
    for offset in range(3):
        day=local.date()+timedelta(days=offset)
        for hour in (14,19,23):
            slot=datetime(day.year,day.month,day.day,hour,tzinfo=tz)
            if slot>local+timedelta(minutes=30):
                slots.append(slot.astimezone(timezone.utc).isoformat().replace("+00:00","Z"))
    return slots[:3]

def next_audience_slots(now=None, video_format="short", limit=3):
    """Dry-run US audience experiment; never publishes or changes existing slots."""
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if video_format not in ("short","long"):
        raise ValueError("unsupported video format")
    if type(limit) is not int or not 1<=limit<=30:
        raise ValueError("limit must be between 1 and 30")
    tz=ZoneInfo("America/New_York")
    local=now.astimezone(tz)
    hours=(18,) if video_format=="long" else (12,18)
    cutoff=now.astimezone(timezone.utc)+timedelta(minutes=30)
    slots=[]
    for offset in range(limit+2):
        day=local.date()+timedelta(days=offset)
        for hour in hours:
            slot=datetime(day.year,day.month,day.day,hour,tzinfo=tz).astimezone(timezone.utc)
            if slot>cutoff:
                slots.append(slot.isoformat().replace("+00:00","Z"))
    return slots[:limit]

if __name__=="__main__":
    print(json.dumps(next_slots(),indent=2))
