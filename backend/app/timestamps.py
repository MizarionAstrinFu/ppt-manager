"""Keep legacy SQLite columns in UTC without a timezone offset."""
from datetime import datetime, timezone


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
