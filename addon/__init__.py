"""Word Bridge: writes WaniKani status as wk:: tags on the notes of one chosen deck
and note type.

Outside Anki (tests) aqt is missing or has no main window, so nothing is wired.
"""

try:
    from aqt import mw
except ImportError:  # running in tests without aqt
    mw = None

if mw is not None:
    try:
        from . import main

        main.setup()
    except Exception as _exc:  # never let the add-on break Anki's startup
        try:
            from .shield import report

            report("act.startup", _exc)
        except Exception:
            pass
