"""Wiring into Anki: logging, settings and the Tools menu.

Writing to notes happens only through guard.py, and only in profiles the user
has approved from the Tools menu (on_toggle_writes; core/approvals.py). The
WaniKani update writes only to the add-on's own cache.
"""

from __future__ import annotations

import datetime
import html
import os
import threading
import time

from anki import hooks as anki_hooks
from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import QAction, QInputDialog, QLineEdit, QMenu
from aqt.utils import askUser, showInfo, showWarning, tooltip

from . import settings as settings_mod
from .anki_glue import guard
from .anki_glue.survey import Survey, survey
from .anki_glue.on_add import TagRun, tag_notes
from .anki_glue.today import today_counts
from .anki_glue.studied import anki_studied_words, extra_studied_words
from .anki_glue.bulk import (
    Preview,
    RemovalPreview,
    preview,
    auto_refresh_due,
    removal_preview,
)
from .core.approvals import FILE_NAME as APPROVALS_FILE, ApprovalStore
from .core.cache import Cache
from .core.scope_change import scope_change_problem, scope_changed
from .core.keychain import TokenError, TokenMissing, delete_token
from .core.panel_data import build_panel
from .core.word_count import count_words, wk_started_words
from .core.service import cache_info, cache_path, check_and_save_token, describe_age, update_cache
from .core.wanikani_client import AuthError, NetworkError, WaniKaniError
from .core.sync import (
    FAILURE_BACKOFF,
    TAGGING_RESOURCES,
    SyncReport,
    due_in,
    is_fresh,
    ready_for_tagging,
    seconds_until_retry,
)
from .i18n import tr
from .logutil import get_logger, setup_file_logging
from .panel_view import render_panel, render_today, render_words
from .shield import report, shielded
from .version import VERSION

ADDON_DIR = os.path.dirname(__file__)
USER_FILES = os.path.join(ADDON_DIR, "user_files")
MENU_TITLE = "Word Bridge"
RESOURCES = ("subjects", "assignments", "user", "summary")


def _resource_name(key: str) -> str:
    return tr(f"res.{key}") if key in RESOURCES else key

log = get_logger()
_approval_store = ApprovalStore(os.path.join(USER_FILES, APPROVALS_FILE))


def _require_configured(cfg: settings_mod.Settings) -> bool:
    if not cfg.configured:
        showInfo(tr("common.not_configured"), title=MENU_TITLE)
    return cfg.configured


def current_settings() -> settings_mod.Settings:
    raw = mw.addonManager.getConfig(__name__)
    parsed, problems = settings_mod.parse(raw)
    for problem in problems:
        log.warning("Settings problem: %s", problem)
        tooltip(tr("common.settings_problem", problem=problem), period=6000)
    return parsed


@shielded("act.status")
def on_status() -> None:
    if mw.col is None:
        tooltip(tr("common.open_profile"))
        return
    cfg = current_settings()
    profile = mw.pm.name

    def op(col):
        return survey(col, cfg), cache_info(USER_FILES, time.time())

    def show(result) -> None:
        s, wk = result
        showInfo(_format_status(profile, cfg, s, wk), title=MENU_TITLE, textFormat="rich")

    QueryOp(parent=mw, op=op, success=shielded("act.status")(show)) \
        .failure(lambda exc: report("act.status", exc)) \
        .with_progress(tr("status.progress")) \
        .run_in_background()


def _format_status(
    profile: str, cfg: settings_mod.Settings, s: Survey, wk: dict | None = None
) -> str:
    e = html.escape
    lock = tr("status.lock_on") if s.writable else tr("status.lock_off")
    lines = [
        f"<b>Word Bridge {VERSION}</b>",
        tr("common.profile", profile=e(profile)),
        tr("status.writing", lock=lock),
        "",
        tr("status.scope", deck=e(cfg.deck_name), note_type=e(cfg.note_type),
           field=e(cfg.expression_field)),
    ]
    if not cfg.configured:
        lines.append(tr("common.not_configured"))
    elif not s.deck_found:
        lines.append(tr("common.deck_not_found", deck=e(cfg.deck_name)))
    else:
        lines += [
            tr("status.notes_in_deck", n=s.notes_in_deck),
            tr("status.taggable", n=s.in_scope),
            tr("status.skipped", n=sum(s.skipped.values())),
        ]
        for reason, count in sorted(s.skipped.items()):
            lines.append(f"&nbsp;&nbsp;• {e(reason)}: {count}")
    lines += ["", tr("status.cache")]
    if not wk or not wk.get("exists"):
        lines.append(tr("status.no_cache"))
    else:
        c = wk["counts"]
        lines += [
            tr("status.level", level=wk.get("level")),
            tr("status.counts", kanji=c.get("kanji", 0), vocab=c.get("vocabulary", 0),
               kana=c.get("kana_vocabulary", 0), assignments=c.get("assignments", 0)),
            tr("status.last_update") + " · ".join(
                f"{e(_resource_name(k))} {e(v)}" for k, v in wk["ages"].items()
            ),
        ]
    lines += [
        "",
        tr("status.tagged_anywhere", n=s.notes_with_wk_tags_anywhere),
        "",
        tr("status.read_only"),
    ]
    return "<br>".join(lines)


@shielded("act.update")
def on_update_wanikani() -> None:
    def show(result) -> None:
        r, _cache = result
        showInfo(_format_update(r), title=MENU_TITLE, textFormat="rich")

    QueryOp(parent=mw, op=lambda _col: update_cache(USER_FILES), success=shielded("act.update")(show)) \
        .without_collection() \
        .failure(lambda exc: report("act.update", exc)) \
        .with_progress(tr("update.progress")) \
        .run_in_background()


def _format_update(r: SyncReport) -> str:
    lines = [tr("update.title"), ""]
    for key, count in r.fetched.items():
        lines.append(tr("update.fetched", name=_resource_name(key), n=count))
    for key, wait in sorted(r.skipped.items()):
        lines.append(tr("update.skipped", name=_resource_name(key), minutes=max(1, round(wait / 60))))
    for key, err in sorted(r.errors.items()):
        lines.append(f"✘ {_resource_name(key)}: {html.escape(err)}")
    lines += ["", tr("update.stats", n=r.requests, seconds=f"{r.seconds:.1f}"), tr("update.untouched")]
    return "<br>".join(lines)


def _with_fresh_preview(task: str, on_ready) -> None:
    """Refresh WaniKani data (within the limits), build the read-only preview
    in the background, then call on_ready(profile, cfg, preview) on the main
    thread. Stale data (failed update) never produces a preview."""
    if mw.col is None:
        tooltip(tr("common.open_profile"))
        return
    cfg = current_settings()
    if not _require_configured(cfg):
        return
    profile = mw.pm.name
    cache = Cache(cache_path(USER_FILES))

    def build(col) -> Preview:
        return preview(col, cache.load_index(), cfg)

    @shielded(task)
    def after_sync(result) -> None:
        if not ready_for_tagging(cache):
            wait = max(1, round(seconds_until_retry(cache, time.time()) / 60))
            showInfo(tr("update.stale", minutes=wait), title=MENU_TITLE)
            return
        QueryOp(parent=mw, op=build,
                success=shielded(task)(lambda p: on_ready(profile, cfg, p))) \
            .failure(lambda exc: report(task, exc)) \
            .with_progress(tr("refresh.progress")) \
            .run_in_background()

    QueryOp(
        parent=mw,
        op=lambda _col: update_cache(USER_FILES, resources=TAGGING_RESOURCES),
        success=after_sync,
    ).without_collection() \
        .failure(lambda exc: report("act.update", exc)) \
        .with_progress(tr("update.check_progress")) \
        .run_in_background()


@shielded("act.preview")
def on_preview() -> None:
    """Read-only: show what a bulk refresh would do. Nothing is written."""
    def show(profile, cfg, p: Preview) -> None:
        showInfo(format_preview(profile, cfg, p, guard.writes_allowed(mw.col, cfg)),
                 title=MENU_TITLE, textFormat="rich")

    _with_fresh_preview("act.preview", show)


@shielded("act.refresh")
def on_refresh() -> None:
    """Preview -> the user confirms -> write through the guard, one undo step."""
    if mw.col is None:
        tooltip(tr("common.open_profile"))
        return
    if not guard.writes_allowed(mw.col, current_settings()):
        showInfo(tr("refresh.locked"), title=MENU_TITLE)
        return
    _with_fresh_preview("act.refresh", _confirm_and_write)


def _confirm_and_write(profile: str, cfg: settings_mod.Settings, p: Preview) -> None:
    showInfo(format_preview(profile, cfg, p, guard.writes_allowed(mw.col, cfg)),
             title=MENU_TITLE, textFormat="rich")
    wanted = p.wanted()
    if not wanted:
        showInfo(tr("refresh.nothing"), title=MENU_TITLE)
        return
    if not askUser(tr("refresh.question", profile=profile, n=len(wanted)), parent=mw, defaultno=True):
        tooltip(tr("refresh.cancelled"))
        return
    undo_label = tr("undo.refresh")

    def op(col) -> guard.ApplyResult:
        # The profile may have changed while the dialogs were open.
        if guard.profile_of(col) != profile:
            raise guard.WritesDisabled(tr("common.profile_changed"))
        return guard.apply_wk_tags(col, wanted, cfg, undo_label=undo_label)

    @shielded("act.refresh_result")
    def done(r: guard.ApplyResult) -> None:
        log.info("Bulk refresh: changed=%d unchanged=%d skipped=%d",
                 len(r.changed), len(r.unchanged), len(r.skipped))
        lines = [tr("refresh.done_title") + " · " + tr("common.profile", profile=html.escape(profile)), "",
                 tr("refresh.changed", n=len(r.changed)),
                 tr("refresh.unchanged", n=len(r.unchanged))]
        if r.skipped:
            lines.append(tr("refresh.skipped", n=len(r.skipped)))
        lines += ["", tr("common.undo_hint", label=html.escape(undo_label))]
        showInfo("<br>".join(lines), title=MENU_TITLE, textFormat="rich")

    # CollectionOp shows Anki's own progress window; it has no with_progress().
    tooltip(tr("refresh.writing", n=len(wanted)))
    CollectionOp(parent=mw, op=op).success(done) \
        .failure(lambda exc: report("act.refresh", exc)) \
        .run_in_background()


@shielded("act.remove")
def on_remove_all() -> None:
    """Count wk:: tags -> the user confirms -> remove them through the guard,
    one undo step. No network. In a locked profile only the counts are shown."""
    if mw.col is None:
        tooltip(tr("common.open_profile"))
        return
    cfg = current_settings()
    if not _require_configured(cfg):
        return
    profile = mw.pm.name
    writable = guard.writes_allowed(mw.col, cfg)

    @shielded("act.remove")
    def ask(r: RemovalPreview) -> None:
        showInfo(format_removal(profile, r, writable), title=MENU_TITLE, textFormat="rich")
        if not writable or not r.in_scope:
            return
        if not askUser(tr("remove.question", profile=profile, n=len(r.in_scope)), parent=mw,
                       defaultno=True):
            tooltip(tr("remove.cancelled"))
            return
        wanted = r.wanted()
        undo_label = tr("undo.remove")

        def op(col) -> guard.ApplyResult:
            if guard.profile_of(col) != profile:
                raise guard.WritesDisabled(tr("common.profile_changed_nothing"))
            return guard.apply_wk_tags(col, wanted, cfg, undo_label=undo_label)

        @shielded("act.remove_result")
        def done(res: guard.ApplyResult) -> None:
            left = len(mw.col.find_notes("tag:wk::*"))
            log.info("wk:: tags removed: changed=%d unchanged=%d skipped=%d, notes still tagged=%d",
                     len(res.changed), len(res.unchanged), len(res.skipped), left)
            lines = [tr("remove.done_title") + " · " + tr("common.profile", profile=html.escape(profile)),
                     "", tr("remove.changed", n=len(res.changed))]
            if res.skipped:
                lines.append(tr("remove.skipped", n=len(res.skipped)))
            lines.append(tr("remove.left", n=left))
            if left:
                lines.append(tr("remove.left_hint"))
            lines += ["", tr("common.undo_hint", label=html.escape(undo_label))]
            showInfo("<br>".join(lines), title=MENU_TITLE, textFormat="rich")

        tooltip(tr("remove.removing", n=len(wanted)))
        CollectionOp(parent=mw, op=op).success(done) \
            .failure(lambda exc: report("act.remove", exc)) \
            .run_in_background()

    QueryOp(parent=mw, op=lambda col: removal_preview(col, cfg), success=ask) \
        .failure(lambda exc: report("act.remove", exc)) \
        .with_progress(tr("remove.progress")) \
        .run_in_background()


def format_removal(profile: str, r: RemovalPreview, writable: bool) -> str:
    e = html.escape
    lines = [tr("remove.title") + " · " + tr("common.profile", profile=e(profile)),
             tr("remove.read_only"), ""]
    if not r.total:
        return "<br>".join(lines + [tr("remove.none")])
    lines += [tr("remove.total", n=r.total), tr("remove.in_scope", n=len(r.in_scope))]
    if r.outside:
        lines.append(tr("remove.outside", n=sum(r.outside.values())))
        for reason, n in sorted(r.outside.items()):
            lines.append(f"&nbsp;&nbsp;• {e(reason)}: {n}")
        lines.append(tr("common.anki_way"))
    lines += ["", tr("remove.tags") + " " + tr("common.tag_counts")]
    for tag, n in sorted(r.tag_counts.items()):
        lines.append(f"&nbsp;&nbsp;{e(tag)}: {n}")
    lines += ["", tr("common.writing") + (tr("common.on") if writable else tr("remove.locked"))]
    return "<br>".join(lines)


def format_preview(profile: str, cfg: settings_mod.Settings, p: Preview, writable: bool) -> str:
    e = html.escape
    lines = [tr("preview.title") + " · " + tr("common.profile", profile=e(profile)),
             tr("preview.read_only"), ""]
    if not p.deck_found:
        return "<br>".join(lines + [tr("common.deck_not_found", deck=e(cfg.deck_name))])
    lines.append(tr("preview.counts", total=p.notes_in_deck, in_scope=p.in_scope,
                    skipped=sum(p.skipped.values())))
    for reason, n in sorted(p.skipped.items()):
        lines.append(f"&nbsp;&nbsp;• {e(reason)}: {n}")
    if p.empty_word:
        lines.append("&nbsp;&nbsp;• " + tr("preview.empty_word", n=p.empty_word))
    lines += [
        tr("preview.will_change", n=len(p.will_change), same=len(p.plans) - len(p.will_change)),
        tr("preview.tagged_now", n=p.already_tagged),
    ]
    if p.wk_outside_scope:
        lines.append(tr("preview.outside", n=p.wk_outside_scope))
    lines += ["", tr("preview.after") + " " + tr("common.tag_counts")]
    for tag, n in sorted(p.tag_counts.items()):
        lines.append(f"&nbsp;&nbsp;{e(tag)}: {n}")
    if p.removed:
        lines += ["", tr("preview.removed")]
        for tag, n in sorted(p.removed.items()):
            lines.append(f"&nbsp;&nbsp;{e(tag)}: {n}")
    lines += ["", tr("preview.samples", n=len(p.samples)),
              f"<table cellpadding=3><tr><th align=left>{tr('preview.col_word')}</th>"
              f"<th align=left>{tr('preview.col_now')}</th>"
              f"<th align=left>{tr('preview.col_after')}</th></tr>"]
    rows = []
    for s in p.samples:
        old = "<br>".join(e(t) for t in s.old_wk) or "–"
        new = "<br>".join(e(t) for t in s.new_wk)
        mark = "" if s.changes else tr("preview.same")
        rows.append(f"<tr><td valign=top>{e(s.word)}</td><td valign=top>{old}</td>"
                    f"<td valign=top>{new}{mark}</td></tr>")
    lines.append("".join(rows) + "</table>")
    lines += ["", tr("common.writing") + (tr("common.on") if writable else tr("common.off_bold"))]
    return "<br>".join(lines)


def _approval_question(profile: str, cfg: settings_mod.Settings) -> str:
    return tr("approval.question", profile=profile, deck=cfg.deck_name, note_type=cfg.note_type)


# --- Settings window ---------------------------------------------------------


@shielded("act.settings")
def on_settings() -> None:
    if mw.col is None:
        tooltip(tr("common.open_profile"))
        return
    from .settings_dialog import SettingsDialog

    SettingsDialog(mw, mw.col, current_settings(), _save_settings).exec()


def _save_settings(new: settings_mod.Settings) -> bool:
    """Called by the settings window. True = saved. Refuses a scope change that
    would strand wk:: tags (core/scope_change.py) and half-filled scopes."""
    chosen = [new.deck_name, new.note_type, new.expression_field]
    if any(chosen) and not all(chosen):
        showWarning(tr("settings.half_filled"), parent=mw, title=MENU_TITLE)
        return False
    old = current_settings()
    tagged = 0
    if scope_changed(old, new) and old.configured and mw.col is not None:
        tagged = len(removal_preview(mw.col, old).in_scope)
    problem = scope_change_problem(old, new, tagged)
    if problem:
        log.info("Settings change refused: %d tagged notes in the old scope.", tagged)
        showWarning(problem, parent=mw, title=MENU_TITLE)
        return False
    was_writable = mw.col is not None and guard.writes_allowed(mw.col, old)
    mw.addonManager.writeConfig(__name__, settings_mod.to_raw(new))
    log.info("Settings saved: deck=%r, note type=%r, field=%r, daily=%s, extra sources=%d, "
             "panel tags=%d", new.deck_name, new.note_type, new.expression_field,
             new.auto_refresh_daily, len(new.count_sources), len(new.panel_tags))
    if was_writable and scope_changed(old, new):
        showInfo(tr("settings.permission_off"), parent=mw, title=MENU_TITLE)
    if mw.state == "deckBrowser":
        mw.deckBrowser.refresh()
    return True


@shielded("act.approval")
def on_toggle_writes() -> None:
    """The only place that grants or revokes write approval (tests/test_code_scan.py)."""
    if mw.col is None:
        tooltip(tr("common.open_profile"))
        return
    profile = mw.pm.name
    key = guard.collection_key(mw.col)
    if key is None:
        showInfo(tr("approval.no_path"), title=MENU_TITLE)
        return
    cfg = current_settings()
    if not cfg.configured:
        showInfo(tr("common.not_configured"), title=MENU_TITLE)
        return
    if _approval_store.is_approved(key, cfg.scope):
        if askUser(tr("approval.revoke_question", profile=profile), parent=mw, title=MENU_TITLE):
            _approval_store.revoke(key)
            log.info("Write permission turned off: %s", profile)
            tooltip(tr("approval.off", profile=profile))
        return
    if not askUser(_approval_question(profile, cfg), parent=mw,
                   defaultno=True, title=MENU_TITLE):
        return
    _approval_store.approve(key, time.time(), cfg.scope)
    log.info("Write permission given: %s", profile)
    tooltip(tr("approval.on", profile=profile))
    _start_writing_jobs()


# --- The WaniKani token, entered inside Anki ----------------------------------
# The pasted text goes straight to core/service.check_and_save_token in the
# background: one GET /v2/user, then the OS secret store. It is never logged,
# shown, or written to the config.

def _token_changed() -> None:
    """Forget old token warnings and let the panel and the queue try again."""
    global _panel_token_problem, _panel_failed_at
    _panel_token_problem = None
    _panel_failed_at = 0.0
    _warned.discard("act.token")
    if mw.state == "deckBrowser":
        mw.deckBrowser.refresh()


@shielded("act.save_token")
def on_save_token() -> None:
    text, ok = QInputDialog.getText(mw, MENU_TITLE, tr("token.prompt"), QLineEdit.EchoMode.Password)
    if not ok or not text.strip():
        return

    def done(info: dict) -> None:
        log.info("Token saved and working on WaniKani (level %s).", info.get("level"))
        showInfo(tr("token.saved", level=info.get("level")), parent=mw, title=MENU_TITLE)
        _token_changed()
        if mw.col is not None and guard.writes_allowed(mw.col, current_settings()):
            _process_pending(reason="token saved")

    def failed(exc: Exception) -> None:
        if isinstance(exc, AuthError):
            msg = tr("token.rejected_on_save")
        elif isinstance(exc, NetworkError):
            msg = tr("token.offline_on_save")
        elif isinstance(exc, (TokenError, WaniKaniError)):
            msg = tr("token.not_saved", error=str(exc))
        else:
            report("act.save_token", exc)
            return
        log.warning("Token not saved: %s", type(exc).__name__)
        showWarning(msg, parent=mw, title=MENU_TITLE)

    QueryOp(parent=mw, op=lambda _col: check_and_save_token(text), success=shielded("act.save_token")(done)) \
        .without_collection() \
        .failure(failed) \
        .with_progress(tr("token.checking")) \
        .run_in_background()


@shielded("act.delete_token")
def on_delete_token() -> None:
    if not askUser(tr("token.delete_question"), parent=mw, defaultno=True, title=MENU_TITLE):
        return

    def done(removed: bool) -> None:
        tooltip(tr("token.deleted") if removed else tr("token.none_stored"))
        _token_changed()

    QueryOp(parent=mw, op=lambda _col: delete_token(), success=shielded("act.delete_token")(done)) \
        .without_collection() \
        .failure(lambda exc: showWarning(str(exc), parent=mw, title=MENU_TITLE)) \
        .run_in_background()


def _refresh_menu_labels(toggle: QAction) -> None:
    on = mw.col is not None and guard.writes_allowed(mw.col, current_settings())
    toggle.setText(tr("menu.disallow") if on else tr("menu.allow"))


@shielded("act.menu_setup")
def _build_menu() -> None:
    log.info("Main window ready, building the menu.")
    menu = QMenu(MENU_TITLE, mw)

    def add(key: str, handler) -> QAction:
        action = QAction(tr(key), mw)
        action.triggered.connect(lambda _checked=False: handler())
        menu.addAction(action)
        return action

    toggle = add("menu.allow", on_toggle_writes)
    menu.aboutToShow.connect(shielded("act.menu")(lambda: _refresh_menu_labels(toggle)))
    menu.addSeparator()
    add("menu.settings", on_settings)
    add("menu.save_token", on_save_token)
    add("menu.delete_token", on_delete_token)
    menu.addSeparator()
    add("menu.status", on_status)
    add("menu.update", on_update_wanikani)
    add("menu.pending", lambda: _process_pending(reason="menu", manual=True))
    add("menu.preview", on_preview)
    add("menu.refresh", on_refresh)
    menu.addSeparator()
    add("menu.remove", on_remove_all)
    mw.form.menuTools.addMenu(menu)
    titles = [a.text() for a in mw.form.menuTools.actions()]
    log.info("Menu added. Items in the Tools menu: %s", titles)


# --- Tag notes right after they are added ------------------------------------
# The hook only remembers the Note; everything else runs later on the main
# thread / in the background. Nothing happens in profiles the guard locks.

_added_lock = threading.Lock()
_added: list = []  # (profile, Note)
_flush_scheduled = False
_running = False
_warned: set[str] = set()
_retry_timer = None
_retry_scheduled = False
RETRY_MS = 5 * 60 * 1000


@shielded("act.note_hook")
def _on_note_will_be_added(col, note, deck_id) -> None:
    if not guard.writes_allowed(col, current_settings()):
        return
    with _added_lock:
        _added.append((guard.profile_of(col), note))
    mw.taskman.run_on_main(_schedule_flush)


def _schedule_flush() -> None:
    global _flush_scheduled
    if _flush_scheduled:
        return
    _flush_scheduled = True
    mw.progress.single_shot(1500, _flush_added, False)


@shielded("act.queue_new")
def _flush_added() -> None:
    global _flush_scheduled
    _flush_scheduled = False
    with _added_lock:
        items = list(_added)
        _added.clear()
    by_profile: dict[str, list[int]] = {}
    for profile, note in items:
        if note.id:  # 0 means the add did not happen
            by_profile.setdefault(profile, []).append(int(note.id))
    if not by_profile:
        return
    cache = Cache(cache_path(USER_FILES))
    for profile, ids in by_profile.items():
        cache.add_pending(profile, ids, time.time())
        log.info("Queued: %d notes in profile %s", len(ids), profile)
    _process_pending(reason="new note")


def _warn_once(key: str, exc: Exception) -> None:
    if key in _warned:
        log.warning("%s (warning already shown): %s", key, exc)
        return
    _warned.add(key)
    report(key, exc)


def _schedule_retry(seconds: float) -> None:
    """One extra attempt right after the waiting time ends (besides the 5-minute timer)."""
    global _retry_scheduled
    if _retry_scheduled:
        return
    _retry_scheduled = True
    log.info("Retry scheduled in %.0f s.", seconds)

    def fire() -> None:
        global _retry_scheduled
        _retry_scheduled = False
        _process_pending(reason="scheduled retry")

    mw.progress.single_shot(int(max(30.0, seconds) * 1000), fire, False)


@shielded("act.pending")
def _process_pending(reason: str = "", manual: bool = False) -> None:
    global _running
    if mw.col is None or not guard.writes_allowed(mw.col, current_settings()):
        if manual:
            tooltip(tr("queue.locked"))
        return
    profile = guard.profile_of(mw.col)
    cache = Cache(cache_path(USER_FILES))
    pending = cache.pending(profile)
    if not pending:
        if manual:
            tooltip(tr("queue.empty"))
        return
    if _running:
        log.info("Waiting notes are already being processed (%s).", reason or "-")
        return
    log.info("Processing waiting notes: %d notes (%s).", len(pending), reason or "-")
    _running = True
    cfg = current_settings()

    def done() -> None:
        global _running
        _running = False

    def failed(key: str):
        def handler(exc: Exception) -> None:
            done()
            if isinstance(exc, TokenError):
                _warn_once("act.token", exc)
            else:
                _warn_once(key, exc)
        return handler

    def tag_op(col) -> TagRun:
        # The profile may have changed while WaniKani data was downloading.
        if guard.profile_of(col) != profile:
            raise guard.WritesDisabled(tr("common.profile_changed_queue"))
        ids = cache.pending(profile)
        return tag_notes(col, cache.load_index(), ids, cfg)

    @shielded("act.tagging_result")
    def after_tag(run: TagRun) -> None:
        done()
        cache.remove_pending(profile, run.done_ids())
        changed = len(run.result.changed)
        log.info(
            "Tagging: changed=%d unchanged=%d skipped=%d empty=%d deleted=%d",
            changed, len(run.result.unchanged),
            len(run.result.skipped) + len(run.out_of_scope), len(run.empty_word), len(run.missing),
        )
        if changed:
            tooltip(tr("queue.tagged", n=changed))

    @shielded("act.data_check")
    def after_sync(result) -> None:
        try:
            _after_sync(result)
        except Exception:
            done()  # never leave the queue stuck in "running"
            raise

    def _after_sync(result) -> None:
        sync_report, _ = result
        if not ready_for_tagging(cache):
            done()
            wait = seconds_until_retry(cache, time.time())
            minutes = max(1, round(wait / 60))
            log.info(
                "WaniKani data not ready (errors: %s); %d notes queued, retrying in %.0f s.",
                sync_report.errors, len(cache.pending(profile)), wait,
            )
            message = tr("queue.offline" if sync_report.errors else "queue.waiting", minutes=minutes)
            tooltip(message, period=6000)
            _schedule_retry(wait + 5)
            return
        CollectionOp(parent=mw, op=tag_op).success(after_tag) \
            .failure(failed("act.tagging")).run_in_background()

    if manual:
        # A deliberate request skips the waiting time, but only for data that is stale.
        stale = tuple(n for n in TAGGING_RESOURCES if not is_fresh(cache, n))
        resources, force = (stale, True) if stale else (TAGGING_RESOURCES, False)
    else:
        resources, force = TAGGING_RESOURCES, False

    QueryOp(
        parent=mw,
        op=lambda _col: update_cache(USER_FILES, resources=resources, force=force),
        success=after_sync,
    ).without_collection().failure(failed("act.update")).run_in_background()


# --- Home-screen panel (read only) ----------------------------------------------
# Drawn from the cache when the deck list renders. If the user/summary data is
# older than its 5-minute limit, it is fetched in the background and the deck
# list is redrawn once. The frequency limits stop this from looping.

PANEL_RESOURCES = ("user", "summary")
_panel_syncing = False
_panel_failed_at = 0.0  # e.g. no token: the cache never sees an attempt, so wait here
_panel_token_problem: str | None = None  # "token-missing" / "token-error" / "token-rejected"


def _panel_problem(cache: Cache) -> str | None:
    """What the panel should warn about. Token problems first; otherwise "offline"
    when the latest attempt to update user/summary failed (data may be old)."""
    if _panel_token_problem:
        return _panel_token_problem
    for name in PANEL_RESOURCES:
        if cache.sync_state(name).last_attempt is not None and not is_fresh(cache, name):
            return "offline"
    return None


def _panel_html() -> str:
    cache = Cache(cache_path(USER_FILES))
    user, summary = cache.document("user"), cache.document("summary")
    now = datetime.datetime.now(datetime.timezone.utc)
    panel = build_panel(user, summary, now) if (user or summary) else None
    successes = [cache.sync_state(n).last_success for n in PANEL_RESOURCES]
    known = [s for s in successes if s is not None]
    age = describe_age(time.time() - min(known)) if known else None
    today_html = ""
    if mw.col is not None:
        cfg = current_settings()
        today_html = render_today(today_counts(mw.col, cfg), cfg.deck_name)
        words = _word_count(cache, cfg)
        if words is not None:
            today_html = render_words(words, cfg.deck_name, _extra_label(cfg)) + today_html
    return render_panel(panel, age, now, today_html, _panel_problem(cache))


_words_memo: tuple | None = None  # (key, WordCount)


def _word_count(cache: Cache, cfg: settings_mod.Settings):
    """Total word count. Recomputed only when the collection
    or the WaniKani assignments changed. None until WaniKani data exists."""
    global _words_memo
    assignments_ok = cache.sync_state("assignments").last_success
    if (assignments_ok is None or cache.sync_state("subjects").last_success is None
            or cache.max_level_granted() is None):
        return None
    key = (mw.col.path, mw.col.mod, assignments_ok, cache.max_level_granted(), cfg)
    if _words_memo is not None and _words_memo[0] == key:
        return _words_memo[1]
    result = count_words(wk_started_words(cache.load_index()), anki_studied_words(mw.col, cfg),
                         extra_studied_words(mw.col, cfg.count_sources))
    _words_memo = (key, result)
    return result


def _extra_label(cfg: settings_mod.Settings) -> str:
    names = list(dict.fromkeys(s.note_type for s in cfg.count_sources))
    return names[0] if len(names) == 1 else (tr("panel.extra_sources") if names else "")


@shielded("act.panel")
def _on_deck_browser_render(deck_browser, content) -> None:
    content.stats += _panel_html()
    _maybe_refresh_panel()


def _maybe_refresh_panel() -> None:
    global _panel_syncing
    if _panel_syncing:
        return
    now = time.time()
    if now - _panel_failed_at < FAILURE_BACKOFF:
        return
    cache = Cache(cache_path(USER_FILES))
    stale = tuple(n for n in PANEL_RESOURCES if due_in(cache, n, now) <= 0)
    if not stale:
        return
    _panel_syncing = True

    def redraw() -> None:
        if mw.state == "deckBrowser":
            mw.deckBrowser.refresh()

    def done(result) -> None:
        global _panel_syncing, _panel_token_problem
        _panel_syncing = False
        r, _ = result
        # The token was read; WaniKani may still have rejected it.
        _panel_token_problem = "token-rejected" if r.auth_failed else None
        if r.errors:
            log.info("Panel: WaniKani could not be updated (%s); showing the last known values.", r.errors)
        if r.fetched or r.errors:
            redraw()  # new numbers, or a warning to show; the limits stop a loop

    def failed(exc: Exception) -> None:
        global _panel_syncing, _panel_failed_at, _panel_token_problem
        _panel_syncing = False
        _panel_failed_at = time.time()
        if isinstance(exc, TokenMissing):
            _panel_token_problem = "token-missing"
        elif isinstance(exc, TokenError):
            _panel_token_problem = "token-error"
        log.warning("Panel: WaniKani update failed: %s", exc)
        redraw()  # _panel_failed_at stops this from looping

    QueryOp(parent=mw, op=lambda _col: update_cache(USER_FILES, resources=stale),
            success=shielded("act.panel")(done)) \
        .without_collection().failure(failed).run_in_background()


# --- Optional daily refresh when a profile opens -------------------------------
# Off by default (config: auto_refresh_daily). No questions asked: the user turned
# it on. Only notes whose wk:: tags change are written, as one undo step.

_auto_running = False


@shielded("act.daily")
def _maybe_auto_refresh() -> None:
    global _auto_running
    if mw.col is None or not guard.writes_allowed(mw.col, current_settings()):
        return
    cfg = current_settings()
    profile = guard.profile_of(mw.col)
    cache = Cache(cache_path(USER_FILES))
    today = datetime.date.today().isoformat()
    last = cache.last_auto_refresh(profile)
    if not auto_refresh_due(cfg.auto_refresh_daily, last, today):
        log.info("Daily refresh: not run (setting %s, last run: %s).",
                 "on" if cfg.auto_refresh_daily else "off", last or "never")
        return
    if _auto_running:
        return
    _auto_running = True
    log.info("Daily refresh starting (profile %s, last run: %s).", profile, last or "never")

    def finish() -> None:
        global _auto_running
        _auto_running = False

    def failed(exc: Exception) -> None:
        finish()
        if isinstance(exc, TokenError):
            _warn_once("act.token", exc)
        else:
            _warn_once("act.daily", exc)

    def build(col) -> Preview:
        return preview(col, cache.load_index(), cfg)

    def write_op(wanted):
        undo_label = tr("undo.daily")

        def op(col) -> guard.ApplyResult:
            if guard.profile_of(col) != profile:
                raise guard.WritesDisabled(tr("common.profile_changed_daily"))
            return guard.apply_wk_tags(col, wanted, cfg, undo_label=undo_label)
        return op

    @shielded("act.daily_result")
    def written(r: guard.ApplyResult) -> None:
        finish()
        cache.set_last_auto_refresh(profile, today)
        log.info("Daily refresh: changed=%d unchanged=%d skipped=%d",
                 len(r.changed), len(r.unchanged), len(r.skipped))
        tooltip(tr("daily.done", n=len(r.changed)), period=6000)

    @shielded("act.daily")
    def previewed(p: Preview) -> None:
        wanted = p.wanted()  # changed notes only; unchanged notes are not touched
        if not wanted:
            finish()
            cache.set_last_auto_refresh(profile, today)
            log.info("Daily refresh: no note changed.")
            tooltip(tr("daily.nothing"), period=4000)
            return
        CollectionOp(parent=mw, op=write_op(wanted)).success(written) \
            .failure(failed).run_in_background()

    @shielded("act.daily")
    def after_sync(result) -> None:
        if not ready_for_tagging(cache):
            finish()
            log.info("Daily refresh: WaniKani data not up to date (%s); trying at the next profile open.",
                     result[0].errors)
            tooltip(tr("daily.offline"), period=6000)
            return
        QueryOp(parent=mw, op=build, success=previewed).failure(failed).run_in_background()

    QueryOp(
        parent=mw,
        op=lambda _col: update_cache(USER_FILES, resources=TAGGING_RESOURCES),
        success=after_sync,
    ).without_collection().failure(failed).run_in_background()


def _on_retry_timer() -> None:
    _process_pending(reason="5-minute timer")


def _on_state_change(new_state, old_state) -> None:
    # Moving between screens (deck list, review, overview) is a cheap moment to
    # check the queue; it does not rely on timers, which macOS may delay.
    _process_pending(reason=f"screen changed: {new_state}")


@shielded("act.profile_open")
def _on_profile_open() -> None:
    writable = mw.col is not None and guard.writes_allowed(mw.col, current_settings())
    log.info("Profile opened: %s (writing to notes: %s)", mw.pm.name, "on" if writable else "off")
    if writable:
        _start_writing_jobs()


def _start_writing_jobs() -> None:
    """Queue check, daily refresh and retry timer; only for an approved profile."""
    global _retry_timer
    mw.progress.single_shot(5000, lambda: _process_pending(reason="profile opened"))
    mw.progress.single_shot(8000, _maybe_auto_refresh)
    if _retry_timer is None:
        _retry_timer = mw.progress.timer(RETRY_MS, _on_retry_timer, True, parent=mw)


def setup() -> None:
    path = setup_file_logging(USER_FILES)
    log.info("Word Bridge %s loaded. Log: %s", VERSION, path)
    guard.configure_approvals(_approval_store)
    # Anki's own "Config" button in Tools → Add-ons opens the same window.
    mw.addonManager.setConfigAction(__name__, on_settings)
    gui_hooks.main_window_did_init.append(_build_menu)
    gui_hooks.profile_did_open.append(_on_profile_open)
    gui_hooks.state_did_change.append(_on_state_change)
    anki_hooks.note_will_be_added.append(_on_note_will_be_added)
    gui_hooks.deck_browser_will_render_content.append(_on_deck_browser_render)
