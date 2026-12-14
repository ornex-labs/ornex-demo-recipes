"""Every test gets an empty database of its own."""

import html
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from app import app  # noqa: E402


visits: list[str] = []
"""What the tests did and what the pages said then; printed when everything passes, so that
whoever reviews the change sees the app the way a visitor does."""
MAX_VISITS = 12_000
messages: list[str] = []
"""What the app said after each step of the current test. A message is on one page only."""


@pytest.fixture
def client(tmp_path, request):
    app.config.update(TESTING=True, DATABASE=str(tmp_path / "test.db"), TODAY=None)
    client = app.test_client()
    messages.clear()
    if request.path.name == "test_site.py":  # The robot looks at its pages itself.
        yield client
        return
    steps: list[str] = []
    seen: dict[str, tuple[int, str]] = {}  # Each page as it was the last time, and at which step.
    send, busy = client.open, []

    def open_and_note(*args, **kwargs):
        if busy:  # Following a redirect.
            return send(*args, **kwargs)
        busy.append(True)
        try:
            response = send(*args, **kwargs)
        finally:
            busy.clear()
        what = response.history[0].request if response.history else response.request
        step = f"{what.method} {what.full_path.rstrip('?')} {kwargs.get('data') or ''}".strip()
        said = re.findall(r'<p class="flash[^>]*>(.*?)</p>', response.get_data(as_text=True), re.S)
        said = [html.unescape(text).strip() for text in said]
        messages.extend(said)
        steps.append(step + _today() + "".join(f' -> "{text}"' for text in said))
        if "html" in response.content_type and response.status_code == 200:
            path = response.request.path
            seen.pop(path, None)
            seen[path] = len(steps) - 1, read(response, fields=True)[:2000]
        return response

    client.open = open_and_note
    yield client
    for path, (step, text) in [*seen.items()][-2:]:
        steps[step] += f"\n   the page {path} says now: {text}"
    visits.append(f"## {request.node.name}\n" + "\n".join(steps[-15:]))


def pytest_terminal_summary(terminalreporter, exitstatus):
    if exitstatus == 0 and visits:
        terminalreporter.write_line("\nWhat the tests saw:\n" + "\n".join(visits)[:MAX_VISITS])


@pytest.fixture
def set_today():
    """``set_today(date(2026, 1, 5))`` makes the app believe it is that day."""

    def change(day):
        app.config["TODAY"] = day

    yield change
    app.config["TODAY"] = None


def read(response, fields: bool = False) -> str:
    """What a visitor reads on the page, on one line; with ``fields``, also what can be filled in."""
    text = response.get_data(as_text=True)
    if fields:
        text = re.sub(r'(?s)<a class="brand".*?</a>', " ", text)
        text = re.sub(r"<input\b[^>]*\btype=[\"']?hidden\b[^>]*>", " ", text)
        text = re.sub(r"<(?:input|select|textarea)\b[^>]*\bname=[\"']?([\w-]+)[^>]*>", r" [field \1] ", text)
        text = re.sub(r"(?s)<button\b[^>]*>(.*?)</button>", r" [button \1] ", text)
        text = re.sub(r"(?s)<a\b[^>]*>(.*?)</a>", r" [link \1] ", text)
    text = re.sub(r"(?s)<(script|style|title)\b.*?</\1>|<[^>]+>", " ", text)
    return " ".join(html.unescape(text).split())


@pytest.fixture
def shows():
    """``shows(response, "Reading", "3 days")`` fails when the page lacks one of the texts."""

    def check(response, *texts: str) -> None:
        page = read(response)
        missing = [text for text in texts if not _in(text, page)]
        if missing:
            over = [text for text in missing if any(_in(text, message) for message in messages)]
            hint = f" The test is wrong about {over}: the response of an earlier step showed it, and a message is shown once." if over else ""
            pytest.fail(
                f"not on the page{_today()}: {missing}.{hint} The page says: {page[:1500]}",
                pytrace=False,
            )

    return check


@pytest.fixture
def hides():
    """``hides(response, "Chess")`` fails when the page has one of the texts."""

    def check(response, *texts: str) -> None:
        page = read(response)
        found = [text for text in texts if _plain(text) in _plain(page) and _in(text, page)]
        if found:
            pytest.fail(
                f"still on the page{_today()}: {found}. The page says: {page[:1500]}", pytrace=False
            )

    return check


def _today() -> str:
    """Which day it was for the app, when a test has set it."""
    day = app.config.get("TODAY")
    return f" (while the app believed it was {day})" if day else ""


def _in(text: str, page: str) -> bool:
    """Whether the page says it. 500, 500.0 and 500,00 are the same number."""
    return _plain(_numbers(text)) in _plain(_numbers(page))


def _numbers(text: str) -> str:
    """Every number in one way of writing, and marked, so that 50 is not found in 150."""

    def same(found: re.Match) -> str:
        whole, cents = re.fullmatch(r"(.*?)(?:[.,](\d\d?))?", found[0]).groups()
        return f"<{re.sub('[.,]', '', whole)}.{(cents or '').ljust(2, '0')}>"

    return re.sub(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*(?:[.,]\d\d?)?(?!\d)|\d+(?:[.,]\d\d?)?(?!\d)|\d+", same, text)


def _plain(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()
