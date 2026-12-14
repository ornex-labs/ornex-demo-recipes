"""A robot visitor: opens every page, sends every form with good and bad values, and
reports what breaks.

It belongs to the starter and works for any app built on it. Do not change it: correct the
page or the route it complains about.
"""

import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from conftest import read, visits
from werkzeug.exceptions import HTTPException

PROJECT = Path(__file__).parents[1]
CSS = PROJECT / "static" / "style.css"
STARTER_PAGE = "Ready for the first feature"
MAX_PAGES = 600
MAX_FORMS = 60
SAME_KIND = 5
"""So that twenty books, or a link to the next day on every day, do not use up the visit."""
# Such a style leaves the design of the project, and often cannot be read in dark mode.
OWN_LOOK = re.compile(r"color|background|border|font|shadow|padding", re.IGNORECASE)
GOOD = {
    "number": "2",
    "range": "2",
    "date": "2026-01-05",
    "month": "2026-01",
    "email": "ada@example.com",
    "url": "https://example.com",
    "color": "#336699",
    "tel": "5550100",
    "password": "correct-horse",
}
SCRIPT = "<script>alert('robot')</script>"
# What a careless or hostile visitor may send, whatever the page allows.
BAD = {
    "number": ["", "nan", "inf", "9" * 400],
    "date": ["", "not-a-date", "2026-02-31"],
    "time": ["", "not-a-time", "25:99"],
    "other": ["", SCRIPT, "x" * 20_000],
}


class Page(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.labels: set[str] = set(re.findall(r"<label[^>]*\bfor=[\"']([^\"']+)", html))
        self.misused: list[str] = []
        self._in_label = False
        self.links: list[str] = []
        self.forms: list[dict] = []
        self.classes: set[str] = set()
        self.assets: list[str] = []
        self.styles: list[str] = []
        self._select: str | None = None
        self._option = False
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = {key: value or "" for key, value in attrs}
        self.classes.update(a.get("class", "").split())
        if tag == "label":
            self._in_label = True
        if "badge" in a.get("class", "").split() and tag in ("li", "tr", "form", "section"):
            self.misused.append(
                f'<{tag} class="{a["class"]}">; a badge is a <span> with one or two words, inside the {tag}'
            )
        if tag == "style":
            self.styles.append("a <style> block")
        if OWN_LOOK.search(a.get("style", "")):
            self.styles.append(f'<{tag} style="{a["style"]}">')
        if tag in ("script", "img") and a.get("src"):
            self.assets.append(a["src"])
        if tag == "link" and a.get("href") and not a["href"].startswith("data:"):
            self.assets.append(a["href"])
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "form":
            method = a.get("method", "get").lower()
            self.forms.append(
                {
                    "to": a.get("action", ""),
                    "method": method,
                    "good": {},
                    "kinds": {},
                    "last": 0,
                    "unlabelled": [],
                }
            )
        if not self.forms:
            return
        form, name = self.forms[-1], a.get("name", "")
        if "danger" in a.get("class", ""):
            form["last"] = 1  # Delete things after everything else.
        if tag in ("input", "select", "textarea") and name:
            seen = a.get("type") not in ("hidden", "search", "submit", "button")
            named = self._in_label or a.get("aria-label") or a.get("id") in self.labels
            if seen and not named:
                form["unlabelled"].append(name)
        if tag == "select":
            self._select = name
        elif tag == "option" and self._select:
            form["kinds"][self._select] = "select"
            if a.get("value"):
                form["good"].setdefault(self._select, a["value"])
            self._option = "value" not in a  # Then the text of the option is its value.
        elif tag == "button" and name:
            form["good"].setdefault(name, a.get("value", ""))
        elif tag == "textarea" and name:
            self._field(form, name, "textarea", "Example")
        elif tag == "input" and name:
            kind = a.get("type", "text")
            if kind in ("checkbox", "radio"):
                form["good"].setdefault(name, a.get("value", "on"))
                return
            times = list(form["kinds"].values()).count("time")
            good = f"{9 + times:02}:30" if kind == "time" else GOOD.get(kind, "Example")
            self._field(form, name, kind, a.get("value") or good)

    @staticmethod
    def _field(form: dict, name: str, kind: str, good: str) -> None:
        form["good"][name] = good
        form["kinds"][name] = kind

    def handle_data(self, data: str) -> None:
        if self._option and self._select and data.strip():
            self.forms[-1]["good"].setdefault(self._select, data.strip())
            self._option = False

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._select = None
        if tag == "label":
            self._in_label = False


class Robot:
    def __init__(self, client) -> None:
        self.client = client
        self.problems: list[str] = []
        self.opened: set[str] = set()
        self.pages: dict[str, str] = {}  # What each kind of page said when it had most on it.
        self.known = set(re.findall(r"\.([a-zA-Z][\w-]*)", CSS.read_text(encoding="utf-8")))
        self.routes = client.application.url_map.bind("localhost")

    def visit(self) -> None:
        """Open all pages, send one form, and again, until every kind of form was sent."""
        pages, forms = ["/"], []
        seen: set[str] = set()
        shown: Counter = Counter()  # Pages of each kind since the last form.
        sent: Counter = Counter()  # Forms of each kind.
        done: set[tuple] = set()
        opened = 0
        while pages or forms:
            if pages:
                url = pages.pop(0)
                kind = self.kind(url, "get")
                if url in seen or shown[kind] >= SAME_KIND or opened >= MAX_PAGES:
                    continue
                seen.add(url)
                shown[kind] += 1
                opened += 1
                self.check(url, self.client.get(url, follow_redirects=True), pages, forms)
                continue
            # A kind of form that was not sent yet goes first, and deleting goes last.
            forms.sort(key=lambda form: (form["last"], sent[self.kind(form["url"], form["method"])]))
            form = forms.pop(0)
            url, method = form["url"], form["method"]
            kind = self.kind(url, method)
            key = (method, url, *sorted(form["good"].items()))
            if key in done or sent[kind] >= SAME_KIND or sent.total() >= MAX_FORMS:
                continue
            done.add(key)
            if not self.still_there(form):
                continue
            sent[kind] += 1
            self.send_bad_values(url, form)
            if self.still_there(form):
                self.check(url, self.send(url, method, form["good"]), pages, forms)
            pages.append("/")  # The data changed, so the pages may have changed.
            seen.clear()
            shown.clear()

    def kind(self, url: str, method: str) -> tuple[str, str]:
        """/books/1 and /books/2 are the same kind of page."""
        path = urlsplit(url).path
        try:
            return method, str(self.routes.match(path, method=method.upper())[0])
        except HTTPException:
            return method, path

    def still_there(self, form: dict) -> bool:
        """Whether its page still has the form: the thing it belongs to may be deleted by now."""
        response = self.client.get(form["page"], follow_redirects=True)
        if response.status_code != 200:
            return False
        here = response.request.path
        return any(
            (other["method"], urljoin(here, other["to"] or here)) == (form["method"], form["url"])
            for other in Page(response.text).forms
        )

    def check(self, url: str, response, pages: list, forms: list) -> None:
        if response.status_code in (404, 405) or response.status_code >= 500:
            hint = ""
            if response.status_code == 404 and "%" in urlsplit(url).path:
                hint = (
                    "; this address holds a text somebody typed, and a / in it ends the address: "
                    "write <path:name> instead of <name> in the route, or use an id"
                )
            self.problems.append(f"{url} answered {response.status_code}{hint}")
        elif "html" in response.content_type:
            self.look(response, pages, forms)

    def send(self, url: str, method: str, values: dict):
        if method == "post":
            return self.client.post(url, data=values, follow_redirects=True)
        return self.client.get(url, query_string=values, follow_redirects=True)

    def send_bad_values(self, url: str, form: dict) -> None:
        """One bad value at a time, so that the other fields cannot hide it."""
        for name, kind in form["kinds"].items():
            for value in BAD.get(kind, BAD["number"] if kind == "range" else BAD["other"]):
                shown = value if len(value) < 40 else f"{value[:5]}... ({len(value)} characters)"
                said = f'{url} with {name} = "{shown}"'
                response = self.send(url, form["method"], {**form["good"], name: value})
                if response.status_code >= 500:
                    self.problems.append(f"{said} answered {response.status_code}")
                    return
                # Open the page again: the message about the value is gone by then.
                page = self.client.get(response.request.path).text
                if SCRIPT in page:
                    self.problems.append(f"{said} puts the script into the page")
                    return
                words = re.sub(r"<[^>]*>", " ", page).lower()
                if kind in ("number", "range", "date", "time") and value[:40]:
                    if re.search(rf"(?<!\w){re.escape(value[:40])}(?!\w)", words):
                        self.problems.append(f"{said} was saved; it has to be refused")
                        return

    def look(self, response, pages: list, forms: list) -> None:
        here = response.request.path
        self.opened.add(here)
        kind = self.kind(here, "get")[1]
        self.pages[kind] = max(self.pages.get(kind, ""), read(response, fields=True)[:1500], key=len)
        page = Page(response.text)
        for misused in page.misused:
            self.problems.append(f"the page {here} has {misused}")
        for style in page.styles:
            self.problems.append(f"the page {here} has {style}; use the classes from AGENTS.md")
        for name in sorted(page.classes - self.known):
            self.problems.append(
                f'the page {here} uses class "{name}", which static/style.css does not have; use the classes from AGENTS.md'
            )
        words = re.sub(r"(?s)<(script|style|select)\b.*?</\1>|<[^>]*>", " ", response.text)
        if stored := re.search(r"\b(?:19|20)\d\d-[01]\d-[0-3]\d\b", words):
            self.problems.append(
                f"the page {here} shows the stored day {stored.group()}; write {{{{ value|day }}}}"
            )
        for asset in page.assets:
            target = urlsplit(urljoin(here, asset))
            if target.netloc:
                self.problems.append(f"the page {here} loads {asset} from another site")
            elif target.path and self.client.get(target.path).status_code != 200:
                self.problems.append(f"the page {here} loads {asset}, which does not exist")
        for link in page.links:
            target = urlsplit(urljoin(here, link))
            if not target.netloc and not target.scheme and not link.startswith("#"):
                pages.append(target.path + (f"?{target.query}" if target.query else ""))
        for form in page.forms:
            if len(form["unlabelled"]) > 1:  # One field next to its button explains itself.
                self.problems.append(
                    f"the page {here} has fields without a label: {', '.join(form['unlabelled'])}; "
                    'write <label class="field">Name <input ..></label>'
                )
            query = response.request.query_string.decode()
            page_url = here + (f"?{query}" if query else "")
            forms.append({**form, "url": urljoin(here, form["to"] or here), "page": page_url})

    def look_for_the_way_in(self) -> None:
        """A page that nobody can reach from the start page does not exist for a visitor."""
        others = [
            rule
            for rule in self.client.application.url_map.iter_rules()
            if rule.endpoint != "static" and rule.rule != "/"
        ]
        if others and STARTER_PAGE in self.client.get("/").text:
            self.problems.append(
                "the start page / is still the empty one of the starter; write templates/index.html "
                "so that a visitor can use the app from there"
            )
        readme = PROJECT / "README.md"
        if others and readme.is_file() and "# New project" in readme.read_text(encoding="utf-8"):
            self.problems.append(
                "README.md is still the one of the starter; write the name of this app and what "
                "people can do with it"
            )
        if others and self.client.application.config.get("NAME") == "New project":
            self.problems.append(
                'app.py still has the NAME, ICON and THEME of the starter; choose ones for this app'
            )
        files = [PROJECT / "app.py", *(PROJECT / "templates").rglob("*.html")]
        source = "\n".join(file.read_text(encoding="utf-8") for file in files)
        for rule in others:
            if rule.arguments or "GET" not in rule.methods or rule.rule in self.opened:
                continue
            linked = rf"url_for\(\s*[\"']{re.escape(rule.endpoint)}[\"']|(?:href|action)=[\"']{re.escape(rule.rule)}\b"
            if not re.search(linked, source):
                self.problems.append(f"no page links to {rule.rule}; a visitor cannot find it")


def test_a_visitor_can_use_every_page_and_form(client):
    client.application.config["PROPAGATE_EXCEPTIONS"] = False
    robot = Robot(client)
    try:
        robot.visit()
        robot.look_for_the_way_in()
    finally:
        client.application.config["PROPAGATE_EXCEPTIONS"] = None
    pages = [f"   the page {kind} has: {text}" for kind, text in list(robot.pages.items())[:8]]
    visits.insert(0, "## Every kind of page, filled with examples\n" + "\n".join(pages))
    assert not robot.problems, "\n" + "\n".join(dict.fromkeys(robot.problems))
