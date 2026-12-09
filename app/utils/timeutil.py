"""Time helpers.

Event dates and times are entered as wall-clock times in the association's
own timezone (Lagos by default). Servers usually run in UTC (Docker, Vercel),
so comparing an event time against a bare ``datetime.now()`` is off by the
server's offset. ``local_now()`` gives the current wall-clock time in the
app timezone, as a naive datetime that compares cleanly with event columns.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

from decouple import config

APP_TIMEZONE = config("APP_TIMEZONE", default="Africa/Lagos")


def local_now() -> datetime:
    return datetime.now(ZoneInfo(APP_TIMEZONE)).replace(tzinfo=None)
