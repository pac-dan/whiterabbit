"""Current time in UTC as a naive datetime.

The database stores naive UTC times, so this keeps the same values that
datetime.utcnow() gave without its deprecation warning.
"""
from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)
