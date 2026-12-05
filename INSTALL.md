# Word Bridge: installation and setup

> Word Bridge is unofficial and not affiliated with WaniKani or Tofugu LLC.

This guide takes about ten minutes. The menus follow Anki's language (English or Turkish); this guide uses the English names.

## 1. Make a backup

Before the first install, and before the first bulk refresh: **File → Create Backup** in Anki, and wait until Anki says it is done.

## 2. Install the add-on

**From AnkiWeb** (recommended): in Anki, **Tools → Add-ons → Get Add-ons…**, enter the code **1484031492**, then restart Anki. The add-on's AnkiWeb page: https://ankiweb.net/shared/info/1484031492

**From a file**: download `word-bridge.ankiaddon` from the [releases page](https://github.com/sarperxx/wordbridge/releases), then in Anki **Tools → Add-ons → Install from file…**, choose the file and restart Anki.

Check: the **Tools** menu now has a **Word Bridge** submenu. Add-ons are shared by all profiles; nothing is written anywhere yet.

## 3. Choose your deck, note type and word field

**Tools → Word Bridge → Settings…** (Anki's **Config** button in the add-on list opens the same window).

Under **Tagging**:

- **Deck**: the deck whose notes should get `wk::` tags, e.g. the deck where you collect new words.
- **Note type**: only notes of this note type are tagged. A note is tagged only if all of its cards are in the chosen deck.
- **Word field**: the field that holds the Japanese word (for example `Expression` or `Word`). It is only read, never changed.
- **Refresh the tags once a day…**: optional, off by default (see step 6).

Under **Home-screen panel (read only)**, both optional:

- **Tags with their own row in "Anki today"**: for example `work` to see today's cards with that tag.
- **Extra note types counted in "Words"**: other note types (for example a core vocabulary deck) whose studied words should count in the panel's word total. Nothing is ever written to them.

Click **Save**.

## 4. Save your WaniKani token

1. On WaniKani: **Settings → API Tokens → Generate a new token**. Leave every permission box **unticked**: the add-on only reads.
2. In Anki: **Tools → Word Bridge → Save WaniKani token…** and paste the token. It is hidden while you type.
3. The add-on tries the token once with WaniKani. If it works, it says so and shows your level; the token is then stored in your system's password store and nowhere else. If WaniKani rejects it, or cannot be reached, nothing is saved.
4. **Tools → Word Bridge → Update WaniKani data** downloads the WaniKani data the first time (about 10–20 seconds; later updates only fetch what changed).

**Linux:** the token is stored with `secret-tool` (package `libsecret-tools` on Debian/Ubuntu, `libsecret` on Fedora/Arch) in GNOME Keyring or KWallet. Without them the token is not saved, and the add-on tells you so.

## 5. Allow tag writing in this profile

**Tools → Word Bridge → Allow tag writing in this profile…**. A window explains exactly what the add-on may change; **No** is the default. Do this in each profile you want tagged. The permission stays on this computer only, for this one profile and for the deck and note type you chose. If you later choose another deck or note type, you are asked again.

## 6. Tag your notes

**New notes** (from Yomitan, Anki's Add window or anything else) in the chosen deck get their `wk::` tags a few seconds after they are added. Without internet they wait in a queue and are tagged once WaniKani can be reached; **Tools → Word Bridge → Process waiting notes now** tries at once.

**Existing notes:**

1. **Tools → Word Bridge → Bulk refresh: preview (read only)** shows how many notes would change, how many get each tag, and 20 example notes before and after. Nothing is written.
2. **Tools → Word Bridge → Bulk refresh: refresh the deck from WaniKani…** shows the same preview and asks again; only after **Yes** are tags written. Undo right away with **Edit → Undo** if you want.

Your WaniKani progress changes over time, so run the bulk refresh now and then, or turn on **Refresh the tags once a day** in the settings: it then runs once a day when the profile opens, without asking, and tells you how many notes changed.

**Tools → Word Bridge → Status (read only)** shows what the add-on sees: the chosen deck, how many notes it can tag and why others are skipped, and the state of the WaniKani data.

## 7. Removing the tags and uninstalling

1. **Tools → Word Bridge → Remove WaniKani tags…** counts the `wk::` tags, asks, and removes them from the chosen deck as one undo step. Do this in every profile you tagged.
2. **Tools → Word Bridge → Delete WaniKani token…** removes the token from your password store. You can also revoke it on WaniKani (**Settings → API Tokens**).
3. **Tools → Add-ons**, select Word Bridge, **Delete**. This also deletes the add-on's cache and log.

## Troubleshooting

- **"No WaniKani token is saved"** in the panel: step 4.
- **"WaniKani rejected the token"**: the token was deleted or mistyped; create a new one and save it again.
- **Nothing gets tagged**: check **Status**: is writing on in this profile, and are the deck and note type the ones your notes use? Notes with a card in another deck (or a subdeck) are skipped on purpose.
- **A bug?** Please [open an issue](https://github.com/sarperxx/wordbridge/issues) and attach the log from the add-on's `user_files` folder (**Tools → Add-ons → Word Bridge → View Files**). Tokens are masked in the log, but have a quick look before sharing.
