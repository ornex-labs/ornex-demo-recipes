"""Reads form fields and refuses what cannot be used.

A refused value shows its message and brings the visitor back to the page, so a route needs
no checks of its own for empty, broken or far too large input.
"""

import math
import re
from datetime import date, time
from decimal import Decimal, InvalidOperation

from flask import Flask, current_app, flash, redirect, request

import clock

LARGEST = 1_000_000_000

MESSAGES = {
    "en": {
        "missing": "{label} is missing.",
        "long": "{label} is too long (max {longest} characters).",
        "number": "{label} must be a number from {least:.10g} to {most:.10g}.",
        "least": "{label} must be a number, {least:.10g} or more.",
        "whole": "{label} must be a whole number.",
        "day": "{label} must be a date.",
        "time": "{label} must be a time such as 09:30.",
        "choice": "{label} must be one of the offered values.",
    },
    "tr": {
        "missing": "{label} boş bırakılamaz.",
        "long": "{label} çok uzun (en fazla {longest} karakter).",
        "number": "{label} {least:.10g} ile {most:.10g} arasında bir sayı olmalı.",
        "least": "{label} {least:.10g} veya daha büyük bir sayı olmalı.",
        "whole": "{label} tam sayı olmalı.",
        "day": "{label} geçerli bir tarih olmalı.",
        "time": "{label} 09:30 gibi bir saat olmalı.",
        "choice": "{label} sunulan seçeneklerden biri olmalı.",
    },
}


class Invalid(ValueError):
    """Raise it with a message for the visitor when a rule of the app is broken."""


def _refuse(message: str, **values) -> Invalid:
    texts = MESSAGES.get(current_app.config.get("LANGUAGE", "en"), MESSAGES["en"])
    return Invalid(texts[message].format(**values))


def init_app(app: Flask) -> None:
    app.register_error_handler(Invalid, _show)


def text(name: str, label: str, *, required: bool = True, longest: int = 200) -> str:
    """The trimmed text. ``label`` is what the visitor calls the field, like "Name"."""
    value = request.form.get(name, "").strip()
    if required and not value:
        raise _refuse("missing", label=label)
    if len(value) > longest:
        raise _refuse("long", label=label, longest=longest)
    return value


def number(name: str, label: str, *, least: float = 0, most: float = LARGEST) -> float:
    """A number such as 12.5; a comma works too. ``least`` and ``most`` are allowed."""
    written = _ungrouped(text(name, label))
    try:
        value = float(Decimal(written))
    except (InvalidOperation, ValueError):
        value = math.nan
    if not least <= value <= most:
        kind = "number" if value > most or most != LARGEST else "least"
        raise _refuse(kind, label=label, least=least, most=most)
    return value


def _ungrouped(value: str) -> str:
    """"1,234.50" and "1.234,50" as "1234.50". A lone comma is a decimal one, like in "12,5",
    but "1,234" means 1234 where people write it that way."""
    english = current_app.config.get("LANGUAGE", "en") != "tr"
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", value):
        if english or "." in value or value.count(",") > 1:
            return value.replace(",", "")
    if re.fullmatch(r"-?\d{1,3}((\.\d{3})+,\d+|(\.\d{3}){2,})", value):
        return value.replace(".", "").replace(",", ".")
    return value.replace(",", ".")


def whole(name: str, label: str, *, least: int = 0, most: int = LARGEST) -> int:
    """A whole number, also for the id of a row that a select or hidden field sends."""
    value = number(name, label, least=least, most=most)
    if value != int(value):
        raise _refuse("whole", label=label)
    return int(value)


def day(name: str, label: str) -> date:
    """The date of an ``<input type="date">``. Save it with ``.isoformat()``."""
    value = text(name, label)
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise _refuse("day", label=label) from None


def shown_day(name: str = "day") -> date:
    """The day in the address of a page, /?day=2026-12-11. Today if it is missing or wrong.

    A form that sends a day of its own means that day, so it goes before the address.
    """
    if request.form.get(name):
        return day(name, name)
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return clock.today()


def clock_time(name: str, label: str) -> str:
    """The time of an ``<input type="time">`` as "09:30", which sorts and compares correctly."""
    value = text(name, label)
    try:
        return time.fromisoformat(value).strftime("%H:%M")
    except ValueError:
        raise _refuse("time", label=label) from None


def choice(name: str, label: str, allowed: list[str]) -> str:
    """One of the values the page offers."""
    value = text(name, label)
    if value not in allowed:
        raise _refuse("choice", label=label)
    return value


def _show(problem: Invalid):
    flash(str(problem), "error")
    back = request.referrer or ""
    return redirect(back if back.startswith(request.host_url) else "/")
