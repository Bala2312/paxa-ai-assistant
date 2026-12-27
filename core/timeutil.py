from datetime import datetime, time, timedelta

from core.config import TIMEZONE
from core.errors import PaxaError


def now() -> datetime:
    return datetime.now(TIMEZONE)


def parse_time(value: str) -> datetime:
    """Read an ISO time. A time without an offset is in PAXA's own time zone."""
    try:
        parsed = datetime.fromisoformat(str(value).strip())
    except ValueError:
        raise PaxaError("That date or time isn't valid.") from None
    return parsed.replace(tzinfo=TIMEZONE) if parsed.tzinfo is None else parsed.astimezone(TIMEZONE)


def day_bounds(day: datetime) -> tuple[datetime, datetime]:
    start = datetime.combine(day.date(), time.min, tzinfo=TIMEZONE)
    return start, start + timedelta(days=1)


def clock(moment: datetime) -> str:
    return moment.strftime("%I:%M %p").lstrip("0")


def day_name(moment: datetime) -> str:
    days = (moment.date() - now().date()).days
    return {0: "today", 1: "tomorrow", -1: "yesterday"}.get(days) or f"{moment:%A}, {moment.day} {moment:%B}"
