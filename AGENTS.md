# How this project is built

A Flask app with a SQLite database. The helpers below exist already: use them, do not write
your own and do not change them.

## Code

- **Data** lives in the database, never in Python variables. Add tables to `schema.sql` with
  `CREATE TABLE IF NOT EXISTS`. Use `db.rows(sql, *values)` (a list of dicts),
  `db.row(sql, *values)` (a dict or `None`) and `db.run(sql, *values)` (returns the new id).
  Values always go in as `?`. Give a column that must not repeat a `UNIQUE` constraint, and
  let a child row go with its parent: `REFERENCES decks(id) ON DELETE CASCADE`. A column that
  is added to an existing table later needs a `DEFAULT`.
- **Input**: read every form field through `forms`. It refuses bad values with a message.
  - `forms.text(name, label, required=True, longest=200)` returns trimmed text
  - `forms.number(name, label, least=0, most=...)` and `forms.whole(...)` for whole numbers
  - `forms.day(name, label)` returns a `date`, `forms.clock_time(name, label)` returns `"09:30"`
  - `forms.choice(name, label, allowed)` for a select or radio
  - `forms.shown_day("day")` for a page that shows one day, `/?day=2026-12-11`: returns that
    `date`, or today when it is missing or wrong. Such a page needs links or a field to get to
    another day, and a form that adds something to a day needs a field for it
  - Everything the task says a person enters or chooses needs a field of its own on a page
- **Rules of the app**, such as a name that is taken: `raise forms.Invalid("...")`. The
  visitor goes back to the page and sees the message.
- **A row that does not exist**: `abort(404)`.
- **Dates**: `clock.today()` and `clock.now()`, never `date.today()`. Work out streaks, totals
  and "today" from the stored dates on every request; do not store a counter.
  `clock.last_months(6)` and `clock.last_days(7)` return the dates for a history, newest first;
  do not count months yourself. Select the rows of a month with
  `WHERE day LIKE ?` and `f"{month:%Y-%m}%"`. What is over is not "upcoming": select those
  rows with `WHERE day >= ? ORDER BY day` and `clock.today()`, and show the past ones after them.
- **Sums**: work with copies, `[dict(x) for x in balances]`, when a calculation uses up the
  numbers, such as who pays whom. Otherwise the page shows what is left of them: 0.00.
- **Things that take time**, such as a booking: store the start and the end.
  `clock.later(start, minutes)` returns the end. Two of them overlap when
  `start_time < new_end AND end_time > new_start`, not only when both start at the same time.
- **Routes**: a page is `GET`. A change is `POST`, then `flash("...", "ok")` and `redirect`.
  The address of one thing holds its id, `/books/<int:id>`, never its name.
- **Packages**: only Flask and the standard library are installed. Pages load nothing from
  other sites.

## Name, look and language

Write `README.md` for this app: its name as the title, what people can do with it in two or
three sentences, then the two commands that are in it now. Set the rest once, in `app.py`. Every
page uses it.

- `app.config["NAME"]`: the name of the app, shown at the top of every page
- `app.config["ICON"]`: one emoji that fits it
- `app.config["THEME"]`: `"forest"` green, `"ocean"` blue, `"sunset"` orange, `"plum"` purple or
  `"slate"` grey; choose what fits the app or what the task asks for
- `app.config["LANGUAGE"]`: the language of the messages from `forms`, `"en"` or `"tr"`
 
In a template, `{{ book.added|day }}` writes a stored day as "11 December 2026",
`{{ book.added|month }}` as "December 2026" and
`{{ total|amount }}` a number as "1,234.50", both in that language. Never show a stored
day as it is. Write all text a visitor sees in the language the task asks for.

## Pages

Start a page with `{% extends "base.html" %}`. Its blocks:

- `title`: for a page other than the start page, its own title.
- `nav`: `<a href="..">..</a>` links, when the app has more than one page.
- `width`: write `wide` for a board or a big table, otherwise leave it out.
- `content`: the page. `scripts`: `<script src="...">` for a file in `static/`, if needed.

Everything below is styled already, for phones and dark mode too. Use these classes. Do not
write `<style>` blocks or `style=""`.

```html
<div class="page-head"><div><h1>..</h1><p class="lead">..</p></div> an optional button </div>
<div class="stats"><div class="stat"><strong>12</strong><span>Open</span></div> .. </div>
<section class="card"><h2>..</h2> .. </section>
<div class="card-head"><h2>..</h2> a search form or tabs </div>   a card's first line
<div class="columns"> two or more cards side by side </div>
<p class="text">..</p>   a text with line breaks, such as notes or the steps of a recipe

<form class="form-row" method="post" action="..">
  <label class="field">Name <input name="name" required></label>   also select and textarea
  <button class="btn">Add</button>
</form>
<form class="search" method="get"><input type="search" name="q" value="{{ q }}" placeholder="..">
  <button class="btn quiet small">Search</button></form>
<label class="check"><input type="checkbox" name="..">Remember this</label>   also radio
Buttons: class="btn"   "btn quiet"   "btn done"   "btn danger"   (add "small" inside a list)
Ask before deleting: <button class="btn danger small" data-confirm="Delete this book?">Delete</button>

<ul class="list"><li class="item">
  <div class="item-main"><strong>..</strong><span class="meta">..</span></div>
  <div class="actions"> forms or buttons </div>
</li></ul>
<span class="badge">..</span>   also "badge good"   "badge warn"   "badge bad"; one or two
    words, for example <span class="badge bad">Low stock</span> next to the name in a row
<progress max="100" value="40"></progress>   a goal, or the share of a total
<ul class="bars"><li><span>Food</span><progress max="100" value="40"></progress><strong>40</strong></li></ul>
    compares amounts, such as the spending in each category or the votes of each option
<div class="board"><section><h2>To do <span class="badge">2</span></h2>
  <article class="tile"><strong>..</strong><span class="meta">..</span> actions </article></section> .. </div>
    columns next to each other, such as the states of a task
Something that needs attention, such as an overdue task: class="item bad" or "tile bad", and
    a <span class="badge bad">Overdue</span> next to its name
<div class="table-wrap"><table><thead>..</thead><tbody>..</tbody></table></div>
    class="num" on cells with numbers
<ol class="days"><li class="on" title="2026-01-05">M</li><li class="today">T</li></ol>
    "on" is a day that is done, "today" the current day
<nav class="tabs"><a class="active" href="?show=all">All</a><a href="?show=open">Open</a></nav>
<div class="big-text"> one large text in the middle, such as a question </div>
<div class="empty"><strong>No books yet</strong><p>Add the first one above.</p></div>
```

Every field has a label in front of it. Every page can be reached from the start page
(`templates/index.html`), so write that page first; what is in it now is only a placeholder.

A good start page shows the numbers that matter first, then the form, then the list, and says
something useful when the list is empty.

## Tests

`python -m pytest`. Use these from `tests/conftest.py` as arguments of a test:

- `client`: the app with an empty database, for each test
- `set_today(date(2026, 1, 5))`: the day the app believes it is
- `shows(response, "Reading", "3 days")` and `hides(response, "Chess")`: look for texts in
  what a visitor reads on the page. Capital letters, line breaks and HTML tags do not matter,
  and "500", "500.00" and "500,00" are the same number.
  Never compare HTML such as `b"<strong>3</strong>"`. The message of a step, from `flash` or
  `forms`, is only in the response of that step with `follow_redirects=True`, not on the page
  that is opened after it.
- After `set_today` the app stays on that day: set the day back before you look at "this week".

Example:

```python
def test_a_habit_is_listed(client, shows):
    response = client.post("/habits", data={"name": "Reading"}, follow_redirects=True)
    shows(response, "Reading", "0 days")
```

To look into the database from a test:
`with client.application.app_context(): db.row(...)`. Put the tests of the app in
`tests/test_app.py`.
`tests/test_site.py` is a robot that opens every page and sends every form with good and bad
values. It works for any app: do not change it.
