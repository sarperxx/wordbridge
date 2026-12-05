"""HTML for the home-screen panel. No aqt import: tested without Anki.

The panel only reads. Colours come from Anki's own CSS variables, so it
follows the light and dark themes.
"""

from __future__ import annotations

import datetime as dt
import html

from .anki_glue.today import Today
from .core.panel_data import WkPanel, describe_next_review
from .core.word_count import WordCount
from .i18n import tr

STYLE = """
<style>
.kk-panel { margin: 1.5em auto 0; max-width: 32em; padding: .7em 1em;
  border: 1px solid var(--border, #ccc); border-radius: 8px;
  background: var(--canvas-elevated, transparent); text-align: left; }
.kk-panel h3 { margin: 0 0 .4em; font-size: 1em; }
.kk-panel h3.kk-second { margin-top: .9em; }
.kk-panel th { text-align: right; font-weight: normal; font-size: .85em; color: var(--fg-subtle, #888); }
.kk-panel table { width: 100%; border-collapse: collapse; }
.kk-panel td { padding: .15em 0; }
.kk-panel td.n { text-align: right; font-weight: bold; font-variant-numeric: tabular-nums; }
.kk-panel .kk-note { margin-top: .4em; font-size: .85em; color: var(--fg-subtle, #888); }
</style>
"""


# Problems the panel can report (keys used by main.py).
PROBLEM_KEYS = ("offline", "token-missing", "token-rejected", "token-error")


def problem_text(problem: str) -> str:
    if problem == "offline":
        return tr("panel.offline")
    if problem == "token-missing":
        return tr("panel.token_missing") + tr("panel.token_help")
    if problem == "token-rejected":
        return tr("panel.token_rejected") + tr("panel.token_help")
    return tr("panel.token_error")


def _num(value: int | None) -> str:
    return "–" if value is None else str(value)


def render_today(t: Today, deck_name: str) -> str:
    def row(label: str, c) -> str:
        if c is None:
            return (f"<tr><td>{html.escape(label, quote=False)}</td>"
                    f"<td class=n colspan=3>{tr('panel.deck_missing')}</td></tr>")
        return (f"<tr><td>{html.escape(label, quote=False)}</td><td class=n>{c.new}</td>"
                f"<td class=n>{c.learn}</td><td class=n>{c.review}</td></tr>")

    rows = row(tr("panel.total"), t.total)
    if deck_name:
        rows += row(deck_name, t.deck)
    rows += "".join(row(tr("panel.tagged_row", tag=tag), c) for tag, c in t.tagged)
    note = f"<div class=kk-note>{tr('panel.tag_note')}</div>" if t.tagged else ""
    return (f"<h3 class=kk-second>{tr('panel.today')}</h3><table>"
            f"<tr><th></th><th>{tr('panel.new')}</th><th>{tr('panel.learning')}</th>"
            f"<th>{tr('panel.review')}</th></tr>"
            + rows + "</table>" + note)


def render_words(c: WordCount, deck_name: str = "", extra_label: str = "") -> str:
    """extra_label: name of the extra counting source(s); empty when there are none."""
    rows = [
        (tr("panel.total"), c.total),
        (tr("panel.only_wk"), len(c.only_wk)),
        (tr("panel.only_anki"), len(c.only_anki)),
        (tr("panel.both"), len(c.both)),
    ]
    body = "".join(f"<tr><td>{html.escape(k, quote=False)}</td><td class=n>{v}</td></tr>" for k, v in rows)
    anki = tr("panel.anki_studied", n=len(c.anki))
    if extra_label:
        anki += tr("panel.breakdown", deck=deck_name or tr("panel.deck_fallback"), main=len(c.main),
                   extra=extra_label, extra_n=len(c.extra), both=len(c.main_and_extra))
    return (f"<h3 class=kk-second>{tr('panel.words')}</h3><table>" + body + "</table>"
            f"<div class=kk-note>{tr('panel.wk_started', n=len(c.wk))} · "
            f"{html.escape(anki, quote=False)}.</div>"
            f"<div class=kk-note>{tr('panel.same_word')}</div>")


def render_panel(p: WkPanel | None, age_text: str | None, now: dt.datetime,
                 today_html: str = "", problem: str | None = None) -> str:
    rows: list[tuple[str, str]] = []
    notes: list[str] = []
    if problem in PROBLEM_KEYS:
        notes.append(problem_text(problem))
    if p is None:
        if problem is None or problem == "offline":
            notes.append(tr("panel.no_data"))
    else:
        rows = [
            (tr("panel.level"), _num(p.level)),
            (tr("panel.reviews"), _num(p.reviews_now)),
            (tr("panel.lessons"), _num(p.lessons_now)),
            (tr("panel.next_review"), describe_next_review(p, now)),
        ]
        if p.on_vacation:
            notes.append(tr("panel.vacation"))
        if age_text:
            notes.append(tr("panel.age_problem", age=age_text) if problem
                         else tr("panel.age", age=age_text))
    body = "".join(
        f"<tr><td>{html.escape(k, quote=False)}</td><td class=n>{html.escape(v, quote=False)}</td></tr>"
        for k, v in rows
    )
    note_html = "".join(f"<div class=kk-note>{html.escape(n, quote=False)}</div>" for n in notes)
    first = f"<h3>{tr('panel.progress')}</h3><table>{body}</table>" if body else ""
    return f"{STYLE}<div class=kk-panel>{first}{note_html}{today_html}</div>"
