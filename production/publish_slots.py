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
if __name__=="__main__":
    print(json.dumps(next_slots(),indent=2))
