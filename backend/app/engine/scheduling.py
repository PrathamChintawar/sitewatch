import random
from datetime import datetime, timedelta, timezone


def scheduled_next_check_at(
    frequency_seconds: int,
    *,
    now: datetime | None = None,
) -> datetime:
    if frequency_seconds < 1:
        raise ValueError("frequency_seconds must be at least 1")
    current_time = now or datetime.now(timezone.utc)
    if current_time.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    jitter_seconds = random.uniform(0, frequency_seconds * 0.1)
    return current_time + timedelta(seconds=frequency_seconds + jitter_seconds)
