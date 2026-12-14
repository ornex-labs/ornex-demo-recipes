"""Template filters that write days and numbers the way people read them."""

from datetime import date

from flask import Flask, current_app

MONTHS = {
    "en": "January February March April May June July August September October November December",
    "tr": "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık",
}


def init_app(app: Flask) -> None:
    app.add_template_filter(day)
    app.add_template_filter(month)
    app.add_template_filter(amount)
    app.jinja_env.finalize = plain


def day(value: date | str) -> str:
    """11 December 2026, from a date or from a stored text such as "2026-12-11"."""
    found = value if isinstance(value, date) else date.fromisoformat(value[:10])
    months = MONTHS.get(current_app.config.get("LANGUAGE", "en"), MONTHS["en"]).split()
    return f"{found.day} {months[found.month - 1]} {found.year}"


def month(value: date | str) -> str:
    """December 2026, from a date or from a stored text such as "2026-12-11" or "2026-12"."""
    return day(value if isinstance(value, date) else f"{value[:7]}-01").split(" ", 1)[1]


def plain(value):
    """A number that is written without a filter: 500 and not 500.0, 0.3 and not 0.30000000000004."""
    if not isinstance(value, float):
        return value
    return int(value) if value.is_integer() else round(value, 6)


def amount(value: float, digits: int = 2) -> str:
    """1,234.50, or 1.234,50 in Turkish. Use ``amount(0)`` for whole numbers."""
    text = f"{value or 0:,.{digits}f}"
    if current_app.config.get("LANGUAGE") == "tr":
        text = text.translate(str.maketrans(",.", ".,"))
    return text
