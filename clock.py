"""The current day and time, in one place, so tests can choose the day."""

from datetime import date, datetime, time, timedelta

from flask import current_app


def today() -> date:
    return current_app.config.get("TODAY") or date.today()


def now() -> datetime:
    """The current time on ``today()``. On a day that a test chose it is noon."""
    chosen = current_app.config.get("TODAY")
    return datetime.combine(chosen, time(12)) if chosen else datetime.now()


def last_months(count: int) -> list[date]:
    """The first days of this month and the months before it, the newest first.

    The rows of one of them: ``db.rows("... WHERE day LIKE ?", f"{month:%Y-%m}%")``.
    """
    this_month = today().year * 12 + today().month - 1
    return [date((this_month - i) // 12, (this_month - i) % 12 + 1, 1) for i in range(count)]


def last_days(count: int) -> list[date]:
    """Today and the days before it, the newest first."""
    return [today() - timedelta(days=i) for i in range(count)]


def later(start: str, minutes: float) -> str:
    """``later("10:00", 90)`` is "11:30". After midnight it counts on, "24:30", so that times
    can still be compared."""
    hours, rest = divmod(int(start[:2]) * 60 + int(start[3:5]) + round(minutes), 60)
    return f"{hours:02}:{rest:02}"
