**Settings**

The easiest way to change these is the settings window: **Tools → add-on menu → Settings…** (Anki's *Config* button opens the same window). It lists your decks, note types and fields, so nothing has to be typed.

- `deck_name`, `note_type`: the add-on writes `wk::` tags only on notes of this note type whose cards are all in this deck. Empty by default: nothing is tagged until you choose them. While notes in the current deck still carry `wk::` tags, the deck and note type can only be changed after removing those tags (Tools → add-on menu → remove WaniKani tags). Changing them turns tag writing off in each profile until you allow it again.
- `expression_field`: the field holding the Japanese word. It is only read, never changed.
- `auto_refresh_daily`: `true` refreshes the `wk::` tags once a day when a profile opens, without asking. Only notes whose tags change are written, as one undo step. Default: `false`.
- `panel_tags`: tags whose cards for today are shown in the home-screen panel, e.g. `["work"]`. Default: none.
- `count_sources`: extra note types counted in the panel's word total only, e.g. `[{"note_type": "My Core Deck", "field": "Word"}]`. Nothing is ever written to these notes. Default: none.

Your WaniKani token is **not** stored here and must never be written here. It lives only in your operating system's password store (Tools → add-on menu → save WaniKani token).
