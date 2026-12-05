# Changelog

## 1.0.0 — 2026-12-05

First public release.

### What it does
- You choose the deck, note type and word field in **Tools → Word Bridge → Settings…**; nothing is tagged until you do.
- Writes the WaniKani status of each word, and of the kanji in it, as `wk::` tags on the notes of one deck and note type you choose (for example `wk::vocab::known`, `wk::kanji::all-known`, `wk::level::05`). Words that are not on WaniKani get `wk::vocab::not-in-wk`.
- New notes are tagged a few seconds after they are added (for example from Yomitan). A bulk refresh, with a preview first, updates existing notes as your WaniKani progress changes. An optional daily refresh does the same when a profile opens.
- All `wk::` tags can be removed with one command, and every change is one undo step (Edit → Undo).
- A small read-only panel under the deck list shows your WaniKani level, waiting reviews and lessons, today's Anki cards and a combined word count.

### Safety
- Writes only `wk::` tags, only on notes of the chosen note type whose cards are all in the chosen deck, and only in profiles where you allowed it from the Tools menu. Never changes fields, other tags, cards or decks; never deletes anything.
- The deck and note type cannot be changed while notes in the current deck still carry `wk::` tags, so the one-command removal always reaches them.
- Your WaniKani token is entered inside Anki, checked once with WaniKani, and kept only in your operating system's password store (macOS Keychain, Windows Credential Manager, Linux Secret Service). It is never written to a file, the settings or the log.
- Only read requests (GET) to `api.wanikani.com`; WaniKani data is cached locally and fetched within WaniKani's rate limits.
- With a free WaniKani account, subjects above the levels your subscription allows are not used (`wk::vocab::above-subscription`).

### Other
- English and Turkish interface (follows Anki's language).
- MIT license (see LICENSE; the same text ships in the add-on as LICENSE.txt).
- Windows and Linux support is experimental until it has been tried by testers.
