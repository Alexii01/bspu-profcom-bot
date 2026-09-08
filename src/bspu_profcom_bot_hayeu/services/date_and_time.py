from datetime import datetime, timedelta, timezone

GLOBAL_TIMEZONE = timezone(timedelta(hours=3))


def now() -> datetime:
    """Returns `datetime.now(GLOBAL_TIMEZONE)`"""
    return datetime.now(GLOBAL_TIMEZONE)


def format_date(dt: datetime) -> str:
    """Returns a standard display string for dates"""
    return dt.strftime("%Y-%m-$d")
