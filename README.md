# Word Bridge — unofficial WaniKani status tags for Anki

> **Unofficial.** Word Bridge is a free, independent add-on. It is not made, endorsed or supported by WaniKani or Tofugu LLC. "WaniKani" is used only to say which service the add-on reads from.

Word Bridge looks up each word of your Anki notes on WaniKani and writes what it finds as **tags**: whether you know the word, whether you know its kanji, and the word's WaniKani level. You can then search, filter or build filtered decks with them, for example:

```
tag:wk::vocab::known OR tag:wk::vocab::burned
```

finds every word you have already learned on WaniKani.

It also adds a small read-only panel under Anki's deck list with your WaniKani level, waiting reviews and lessons, today's Anki cards and a combined word count.

## What it writes

Only tags that start with `wk::`, on the notes of **one deck and one note type that you choose**:

| Tag | Meaning |
|---|---|
| `wk::vocab::known` | Passed Guru at least once (even if it has dropped back since) |
| `wk::vocab::burned` | Burned |
| `wk::vocab::learning` | In Apprentice, never passed Guru |
| `wk::vocab::lesson-pending` | Unlocked, lesson not done yet |
| `wk::vocab::locked` | On WaniKani but not unlocked yet |
| `wk::vocab::not-in-wk` | Not a WaniKani vocabulary item |
| `wk::vocab::ambiguous` | Several WaniKani items have this exact spelling (nothing is guessed) |
| `wk::vocab::above-subscription` | Above the levels your WaniKani subscription allows |
| `wk::level::05` | The word's WaniKani level (two digits, so it sorts correctly) |
| `wk::kanji::all-known` | Every kanji in the word is on WaniKani and known |
| `wk::kanji::some-unknown` | At least one of its kanji is not known yet |
| `wk::kanji::some-not-in-wk` | At least one of its kanji is not on WaniKani |
| `wk::kanji::none` | The word has no kanji |

Words are matched by their exact spelling. Nothing is guessed: if there is no exact match, the word gets `wk::vocab::not-in-wk`.

## What it never does

- It never changes fields, other tags, cards, decks or note types, and never deletes anything.
- It never writes in a profile until you allow it there (**Tools → Word Bridge → Allow tag writing in this profile…**). You can turn it off again at any time.
- It never touches notes outside the deck and note type you chose. While notes in that deck still carry `wk::` tags, the deck cannot be changed in the settings, so the remove command below always reaches every tag it wrote.
- It never changes anything on WaniKani: it only sends read (GET) requests, and a read-only token is enough.

Every change is one undo step (**Edit → Undo**), and **Tools → Word Bridge → Remove WaniKani tags…** removes every `wk::` tag it wrote in one go.

## Privacy

- The add-on connects only to `api.wanikani.com`. There is no telemetry, no analytics and no other server.
- Your WaniKani API token is entered inside Anki and stored **only** in your operating system's password store: macOS Keychain, Windows Credential Manager, or the Secret Service on Linux (GNOME Keyring, KWallet). It is never written to a file, the add-on settings, the log or your collection. On Linux without a password store, the token is not saved at all.
- WaniKani data is cached on your computer (in the add-on's `user_files` folder) so it is not downloaded again and again; requests stay within WaniKani's rate limits.

## Requirements

- Anki 26.9.4 or newer.
- A WaniKani account and a personal API token (read-only is enough). A free account works; only the levels it gives access to are used.
- macOS, Windows or Linux. **Windows and Linux support is experimental** until testers have tried it; feedback is very welcome.

## Install and set up

From AnkiWeb: **Tools → Add-ons → Get Add-ons…** and enter the code **1484031492** ([AnkiWeb page](https://ankiweb.net/shared/info/1484031492)). Or download `word-bridge.ankiaddon` from the [releases page](https://github.com/sarperxx/wordbridge/releases).

See [INSTALL.md](INSTALL.md) for the full setup. In short: install the add-on, choose your deck, note type and word field in **Tools → Word Bridge → Settings…**, save your WaniKani token, allow tag writing in your profile, then preview and run a bulk refresh.

## Source code and bug reports

https://github.com/sarperxx/wordbridge (bug reports: [issues](https://github.com/sarperxx/wordbridge/issues)).

## License

[MIT](LICENSE)
