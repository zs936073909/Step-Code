from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def store_day_window_utc(store_row, date_str):
    # store_row = (store_id, code, tz_name)
    tz = ZoneInfo(store_row[2])
    d0 = datetime.fromisoformat(date_str).date()
    d1 = d0 + timedelta(days=1)
    a = datetime.combine(d0, time(0, 0), tzinfo=tz).astimezone(timezone.utc)
    b = datetime.combine(d1, time(0, 0), tzinfo=tz).astimezone(timezone.utc)
    return a, b


def iso_z(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
