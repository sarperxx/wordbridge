"""Every text the user can see, in English and Turkish (i18n.tr).

Keys are grouped by where they appear. {name} placeholders must be the same
in both languages (tests/test_i18n.py). Log lines are not here: they are
always English.
"""

STRINGS: dict[str, dict[str, str]] = {
    # --- actions (shown in error warnings: "… while <action>") ---------------
    "act.startup": {"en": "starting the add-on", "tr": "eklentinin başlatılması"},
    "act.status": {"en": "status report", "tr": "durum raporu"},
    "act.update": {"en": "WaniKani update", "tr": "WaniKani güncellemesi"},
    "act.preview": {"en": "bulk refresh preview", "tr": "toplu yenileme önizlemesi"},
    "act.refresh": {"en": "bulk refresh", "tr": "toplu yenileme"},
    "act.refresh_result": {"en": "bulk refresh result", "tr": "toplu yenileme sonucu"},
    "act.remove": {"en": "removing WaniKani tags", "tr": "WaniKani etiketlerini kaldırma"},
    "act.remove_result": {"en": "removal result", "tr": "kaldırma sonucu"},
    "act.settings": {"en": "settings", "tr": "ayarlar"},
    "act.approval": {"en": "write permission", "tr": "yazma izni"},
    "act.save_token": {"en": "saving the token", "tr": "token kaydetme"},
    "act.delete_token": {"en": "deleting the token", "tr": "token silme"},
    "act.token": {"en": "WaniKani token", "tr": "WaniKani token'ı"},
    "act.menu": {"en": "menu", "tr": "menü"},
    "act.menu_setup": {"en": "menu setup", "tr": "menü kurulumu"},
    "act.note_hook": {"en": "note-added hook", "tr": "not ekleme kancası"},
    "act.queue_new": {"en": "queueing new notes", "tr": "yeni notları kuyruğa alma"},
    "act.pending": {"en": "processing waiting notes", "tr": "bekleyen notları işleme"},
    "act.tagging": {"en": "tagging", "tr": "etiketleme"},
    "act.tagging_result": {"en": "tagging result", "tr": "etiketleme sonucu"},
    "act.data_check": {"en": "WaniKani data check", "tr": "WaniKani verisi kontrolü"},
    "act.panel": {"en": "WaniKani panel", "tr": "WaniKani paneli"},
    "act.daily": {"en": "daily refresh", "tr": "günlük yenileme"},
    "act.daily_result": {"en": "daily refresh result", "tr": "günlük yenileme sonucu"},
    "act.profile_open": {"en": "opening the profile", "tr": "profil açılışı"},

    # --- error shield ---------------------------------------------------------
    "shield.message": {
        "en": "Word Bridge: an error occurred during '{action}'.\n"
              "Anki keeps working normally; your cards were not touched.\n\n"
              "Details: {details}",
        "tr": "Word Bridge: '{action}' sırasında bir hata oldu.\n"
              "Anki normal çalışmaya devam ediyor; kartlarına dokunulmadı.\n\n"
              "Ayrıntı: {details}",
    },

    # --- menu -----------------------------------------------------------------
    "menu.allow": {"en": "Allow tag writing in this profile…",
                   "tr": "Bu profilde etiket yazmaya izin ver…"},
    "menu.disallow": {"en": "Turn off tag writing in this profile…",
                      "tr": "Bu profilde etiket yazmayı kapat…"},
    "menu.settings": {"en": "Settings…", "tr": "Ayarlar…"},
    "menu.save_token": {"en": "Save WaniKani token…", "tr": "WaniKani token'ını kaydet…"},
    "menu.delete_token": {"en": "Delete WaniKani token…", "tr": "WaniKani token'ını sil…"},
    "menu.status": {"en": "Status (read only)", "tr": "Durum (yalnızca okur)"},
    "menu.update": {"en": "Update WaniKani data", "tr": "WaniKani verisini güncelle"},
    "menu.pending": {"en": "Process waiting notes now", "tr": "Bekleyen notları şimdi işle"},
    "menu.preview": {"en": "Bulk refresh: preview (read only)",
                     "tr": "Toplu yenileme: önizleme (yalnızca okur)"},
    "menu.refresh": {"en": "Bulk refresh: refresh the deck from WaniKani…",
                     "tr": "Toplu yenileme: desteyi WaniKani ile yenile…"},
    "menu.remove": {"en": "Remove WaniKani tags…", "tr": "WaniKani etiketlerini kaldır…"},

    # --- common ---------------------------------------------------------------
    "common.open_profile": {"en": "Open a profile first.", "tr": "Önce bir profil aç."},
    "common.not_configured": {
        "en": "You have not chosen yet which deck and note type the add-on works on. "
              "Choose them in Tools → Word Bridge → Settings….",
        "tr": "Eklentinin hangi destede ve hangi not türünde çalışacağı henüz seçilmedi. "
              "Araçlar → Word Bridge → Ayarlar… ile seç.",
    },
    "common.settings_problem": {"en": "Word Bridge: {problem}", "tr": "Word Bridge: {problem}"},
    "common.profile": {"en": "Profile: <b>{profile}</b>", "tr": "Profil: <b>{profile}</b>"},
    "common.writing": {"en": "Writing to notes in this profile: ",
                       "tr": "Nota yazma bu profilde: "},
    "common.on": {"en": "on", "tr": "açık"},
    "common.off_bold": {"en": "<b>OFF</b>", "tr": "<b>KAPALI</b>"},
    "common.deck_not_found": {"en": "No deck named '{deck}' was found.",
                              "tr": "'{deck}' adında bir deste bulunamadı."},
    "common.undo_hint": {"en": "To undo right away: Edit → Undo (\"{label}\").",
                         "tr": "Geri almak için hemen: Düzen → Geri Al (\"{label}\")."},
    "common.anki_way": {
        "en": "Anki's own way for these: Browse → right-click the <b>wk</b> tag on the left → Delete.",
        "tr": "Bunlar için Anki'nin kendi yolu: Göz At → soldaki <b>wk</b> etiketine sağ tık → Sil.",
    },
    "common.profile_changed": {"en": "The profile changed; nothing was written.",
                               "tr": "Profil değişti; hiçbir şey yazılmadı."},
    "common.profile_changed_nothing": {"en": "The profile changed; nothing changed.",
                                       "tr": "Profil değişti; hiçbir şey değişmedi."},
    "common.profile_changed_queue": {"en": "The profile changed; the notes stay in the queue.",
                                     "tr": "Profil değişti; notlar kuyrukta kaldı."},
    "common.profile_changed_daily": {"en": "The profile changed; the daily refresh did not run.",
                                     "tr": "Profil değişti; günlük yenileme yapılmadı."},
    "common.tag_counts": {"en": "(tag: number of notes)", "tr": "(etiket: not sayısı)"},

    # --- status report --------------------------------------------------------
    "status.progress": {"en": "Word Bridge: counting notes…", "tr": "Word Bridge: notlar sayılıyor…"},
    "status.lock_on": {
        "en": "<b>ON</b> (only the chosen note type in the chosen deck; only wk:: tags)",
        "tr": "<b>AÇIK</b> (yalnızca seçili destedeki seçili not türünde; yalnızca wk:: etiketleri)",
    },
    "status.lock_off": {"en": "<b>OFF</b>: the add-on cannot write to any note in this profile.",
                        "tr": "<b>KAPALI</b>: eklenti bu profilde hiçbir nota yazamaz."},
    "status.writing": {"en": "Writing to notes: {lock}", "tr": "Nota yazma: {lock}"},
    "status.scope": {
        "en": "Deck: <b>{deck}</b> · Note type: <b>{note_type}</b> · Word field: <b>{field}</b>",
        "tr": "Deste: <b>{deck}</b> · Not tipi: <b>{note_type}</b> · Kelime alanı: <b>{field}</b>",
    },
    "status.notes_in_deck": {"en": "Notes in the deck: <b>{n}</b>",
                             "tr": "Destedeki not sayısı: <b>{n}</b>"},
    "status.taggable": {"en": "Notes that can be tagged: <b>{n}</b>",
                        "tr": "Etiketlenebilecek not: <b>{n}</b>"},
    "status.skipped": {"en": "Notes skipped: <b>{n}</b>", "tr": "Atlanacak not: <b>{n}</b>"},
    "status.cache": {"en": "<b>WaniKani cache</b>", "tr": "<b>WaniKani önbelleği</b>"},
    "status.no_cache": {"en": "Not downloaded yet. Tools → Word Bridge → Update WaniKani data.",
                        "tr": "Henüz indirilmedi. Araçlar → Word Bridge → WaniKani verisini güncelle."},
    "status.level": {"en": "WaniKani level: <b>{level}</b>", "tr": "WaniKani seviyesi: <b>{level}</b>"},
    "status.counts": {
        "en": "Kanji: {kanji} · Vocabulary: {vocab} · Kana vocabulary: {kana} · Your records: {assignments}",
        "tr": "Kanji: {kanji} · Kelime: {vocab} · Kana kelime: {kana} · Senin kayıtların: {assignments}",
    },
    "status.last_update": {"en": "Last update: ", "tr": "Son güncelleme: "},
    "status.tagged_anywhere": {"en": "Notes with wk:: tags (whole collection): <b>{n}</b>",
                               "tr": "wk:: etiketli not (bütün koleksiyonda): <b>{n}</b>"},
    "status.read_only": {"en": "<i>This report only reads; it changes nothing.</i>",
                         "tr": "<i>Bu rapor yalnızca okur, hiçbir şeyi değiştirmez.</i>"},
    "res.subjects": {"en": "kanji/vocabulary list", "tr": "kanji/kelime listesi"},
    "res.assignments": {"en": "your progress", "tr": "senin ilerlemen"},
    "res.user": {"en": "level", "tr": "seviye"},
    "res.summary": {"en": "waiting lessons/reviews", "tr": "bekleyen dersler/tekrarlar"},

    # --- WaniKani update report ----------------------------------------------
    "update.progress": {"en": "Word Bridge: downloading WaniKani data…",
                        "tr": "Word Bridge: WaniKani verisi indiriliyor…"},
    "update.check_progress": {"en": "Word Bridge: checking WaniKani data…",
                              "tr": "Word Bridge: WaniKani verisi kontrol ediliyor…"},
    "update.title": {"en": "<b>WaniKani update</b>", "tr": "<b>WaniKani güncellemesi</b>"},
    "update.fetched": {"en": "✔ {name}: {n} records updated", "tr": "✔ {name}: {n} kayıt güncellendi"},
    "update.skipped": {"en": "• {name}: updated recently, can be asked again in {minutes} min",
                       "tr": "• {name}: yakın zamanda güncellendi, {minutes} dk sonra tekrar istenebilir"},
    "update.stats": {"en": "Requests: {n} · Time: {seconds} s",
                     "tr": "İstek sayısı: {n} · Süre: {seconds} sn"},
    "update.untouched": {
        "en": "<i>Your cards were not touched; only the add-on's own cache was updated.</i>",
        "tr": "<i>Kartlarına dokunulmadı; yalnızca eklentinin kendi önbelleği güncellendi.</i>",
    },
    "update.stale": {
        "en": "WaniKani data is not up to date (no connection). No preview is made from old data. "
              "Try again in about {minutes} min.",
        "tr": "WaniKani verisi güncel değil (bağlantı kurulamadı). Eski veriyle önizleme "
              "yapılmaz. Yaklaşık {minutes} dk sonra tekrar dene.",
    },

    # --- bulk refresh ---------------------------------------------------------
    "refresh.progress": {"en": "Word Bridge: looking at notes…", "tr": "Word Bridge: notlar inceleniyor…"},
    "refresh.locked": {
        "en": "Writing to notes is off in this profile, so a bulk refresh is not possible. "
              "To see what it would do, use \"Bulk refresh: preview\".",
        "tr": "Bu profilde eklentinin nota yazması kapalı; toplu yenileme yapılamaz. "
              "Ne olacağını görmek için \"Toplu yenileme: önizleme\" komutunu kullanabilirsin.",
    },
    "refresh.nothing": {"en": "The WaniKani tags of all notes are already up to date. Nothing was written.",
                        "tr": "Bütün notların WaniKani etiketleri zaten güncel. Hiçbir şey yazılmadı."},
    "refresh.question": {
        "en": "Write the wk:: tags of {n} notes in the '{profile}' profile?\n\n"
              "Only wk:: tags change; other tags, fields and cards are not touched.\n"
              "Right afterwards it can be undone in one step with Edit → Undo.",
        "tr": "'{profile}' profilinde {n} notun wk:: etiketleri yazılsın mı?\n\n"
              "Yalnızca wk:: etiketleri değişir; diğer etiketlere, alanlara ve kartlara dokunulmaz.\n"
              "Hemen ardından Düzen → Geri Al ile tek adımda geri alınabilir.",
    },
    "refresh.cancelled": {"en": "Word Bridge: bulk refresh cancelled, nothing was written.",
                          "tr": "Word Bridge: toplu yenileme iptal edildi, hiçbir şey yazılmadı."},
    "refresh.writing": {"en": "Word Bridge: writing wk:: tags to {n} notes…",
                        "tr": "Word Bridge: {n} nota wk:: etiketleri yazılıyor…"},
    "refresh.done_title": {"en": "<b>Bulk refresh finished</b>", "tr": "<b>Toplu yenileme bitti</b>"},
    "refresh.changed": {"en": "Notes whose tags changed: <b>{n}</b>",
                        "tr": "Etiketleri değişen not: <b>{n}</b>"},
    "refresh.unchanged": {"en": "Already up to date: {n}", "tr": "Zaten güncel olan: {n}"},
    "refresh.skipped": {"en": "Skipped (no longer in scope): {n}",
                        "tr": "Atlanan (kapsam dışına çıkmış): {n}"},

    # --- preview report -------------------------------------------------------
    "preview.title": {"en": "<b>Bulk refresh preview</b>", "tr": "<b>Toplu yenileme önizlemesi</b>"},
    "preview.read_only": {"en": "<i>This report only reads. No note was changed.</i>",
                          "tr": "<i>Bu rapor yalnızca okur. Hiçbir not değiştirilmedi.</i>"},
    "preview.counts": {
        "en": "Notes in the deck: <b>{total}</b> · to process: <b>{in_scope}</b> · to skip: <b>{skipped}</b>",
        "tr": "Destedeki not: <b>{total}</b> · işlenecek: <b>{in_scope}</b> · atlanacak: <b>{skipped}</b>",
    },
    "preview.empty_word": {"en": "word field empty (not tagged): {n}",
                           "tr": "kelime alanı boş (etiketlenmez): {n}"},
    "preview.will_change": {"en": "Notes whose tags <b>will change</b>: <b>{n}</b> · already up to date: {same}",
                            "tr": "Etiketleri <b>değişecek</b> not: <b>{n}</b> · zaten güncel: {same}"},
    "preview.tagged_now": {"en": "Notes with wk:: tags now (in this deck): {n}",
                           "tr": "Şu an wk:: etiketi olan not (bu destede): {n}"},
    "preview.outside": {"en": "Notes outside the scope with wk:: tags (not touched): {n}",
                        "tr": "Kapsam dışında wk:: etiketi olan not (dokunulmayacak): {n}"},
    "preview.after": {"en": "<b>Tags after the refresh</b>", "tr": "<b>Yenilemeden sonra etiketler</b>"},
    "preview.removed": {"en": "<b>Old tags to be removed</b>", "tr": "<b>Kaldırılacak eski etiketler</b>"},
    "preview.samples": {"en": "<b>{n} sample notes</b>", "tr": "<b>Örnek {n} not</b>"},
    "preview.col_word": {"en": "Word", "tr": "Kelime"},
    "preview.col_now": {"en": "Now", "tr": "Şimdi"},
    "preview.col_after": {"en": "After the refresh", "tr": "Yenilemeden sonra"},
    "preview.same": {"en": " (same)", "tr": " (aynı)"},

    # --- removal --------------------------------------------------------------
    "remove.progress": {"en": "Word Bridge: counting wk:: tags…", "tr": "Word Bridge: wk:: etiketleri sayılıyor…"},
    "remove.title": {"en": "<b>Remove WaniKani tags</b>", "tr": "<b>WaniKani etiketlerini kaldır</b>"},
    "remove.read_only": {"en": "<i>This report only reads. Nothing has changed yet.</i>",
                         "tr": "<i>Bu rapor yalnızca okur. Henüz hiçbir şey değişmedi.</i>"},
    "remove.none": {"en": "No note in this collection has wk:: tags. There is nothing to remove.",
                    "tr": "Bu koleksiyonda wk:: etiketli not yok. Kaldırılacak bir şey yok."},
    "remove.total": {"en": "Notes with wk:: tags (whole collection): <b>{n}</b>",
                     "tr": "wk:: etiketli not (bütün koleksiyonda): <b>{n}</b>"},
    "remove.in_scope": {"en": "This command would remove: <b>{n}</b>",
                        "tr": "Bu komutun kaldıracağı: <b>{n}</b>"},
    "remove.outside": {"en": "Out of the add-on's reach (out of scope): <b>{n}</b>",
                       "tr": "Eklentinin dokunamayacağı (kapsam dışı): <b>{n}</b>"},
    "remove.tags": {"en": "<b>Tags</b>", "tr": "<b>Etiketler</b>"},
    "remove.locked": {"en": "<b>OFF</b>, nothing is removed in this profile.",
                      "tr": "<b>KAPALI</b>, bu profilde hiçbir şey kaldırılmaz."},
    "remove.question": {
        "en": "Remove all wk:: tags from {n} notes in the '{profile}' profile?\n\n"
              "Only wk:: tags are removed; other tags, fields and cards are not touched.\n"
              "Right afterwards it can be undone in one step with Edit → Undo.",
        "tr": "'{profile}' profilinde {n} nottan bütün wk:: etiketleri kaldırılsın mı?\n\n"
              "Yalnızca wk:: etiketleri kaldırılır; diğer etiketlere, alanlara ve kartlara dokunulmaz.\n"
              "Hemen ardından Düzen → Geri Al ile tek adımda geri alınabilir.",
    },
    "remove.cancelled": {"en": "Word Bridge: removal cancelled, nothing changed.",
                         "tr": "Word Bridge: kaldırma iptal edildi, hiçbir şey değişmedi."},
    "remove.removing": {"en": "Word Bridge: removing wk:: tags from {n} notes…",
                        "tr": "Word Bridge: {n} nottan wk:: etiketleri kaldırılıyor…"},
    "remove.done_title": {"en": "<b>WaniKani tags removed</b>", "tr": "<b>WaniKani etiketleri kaldırıldı</b>"},
    "remove.changed": {"en": "Notes whose wk:: tags were removed: <b>{n}</b>",
                       "tr": "wk:: etiketleri kaldırılan not: <b>{n}</b>"},
    "remove.skipped": {"en": "Skipped (left the scope meanwhile): {n}",
                       "tr": "Atlanan (bu arada kapsam dışına çıkmış): {n}"},
    "remove.left": {"en": "Notes in the collection still with wk:: tags: <b>{n}</b>",
                    "tr": "Koleksiyonda wk:: etiketi kalan not: <b>{n}</b>"},
    "remove.left_hint": {
        "en": "These are on notes the add-on cannot write to. Anki's own way: "
              "Browse → right-click the <b>wk</b> tag on the left → Delete.",
        "tr": "Kalanlar eklentinin yazamadığı notlarda. Anki'nin kendi yolu: "
              "Göz At → soldaki <b>wk</b> etiketine sağ tık → Sil.",
    },

    # --- write permission -----------------------------------------------------
    "approval.question": {
        "en": "Allow Word Bridge to write tags to notes in the '{profile}' profile?\n\n"
              "If you allow it, the add-on does only this: on '{note_type}' notes in the '{deck}' deck "
              "it adds, updates and removes tags that start with wk::. "
              "It does not touch fields, other tags, cards or other decks, and deletes nothing.\n\n"
              "• Notes newly added to this profile are tagged automatically within a few seconds.\n"
              "• A bulk refresh still shows a preview first and asks for your OK separately.\n"
              "• All wk:: tags can be removed with one command.\n"
              "• You can turn the permission off from the same menu at any time.\n\n"
              "If this is the first time, make a backup first: File → Create Backup.\n\n"
              "The permission is only for this profile on this computer; it does not sync to other devices.",
        "tr": "'{profile}' profilinde Word Bridge'in notlara etiket yazmasına izin verilsin mi?\n\n"
              "İzin verirsen eklenti yalnızca şunu yapar: '{deck}' destesindeki "
              "'{note_type}' notlarında wk:: ile başlayan etiketleri ekler, günceller ve kaldırır. "
              "Alanlara, başka etiketlere, kartlara ve başka destelere dokunmaz; hiçbir şey silmez.\n\n"
              "• Bu profile yeni eklenen notlar birkaç saniye içinde kendiliğinden etiketlenir.\n"
              "• Toplu yenileme yine önce önizleme gösterir ve ayrıca onayını ister.\n"
              "• Bütün wk:: etiketleri tek komutla kaldırılabilir.\n"
              "• İzni aynı menüden istediğin zaman kapatabilirsin.\n\n"
              "İlk kez açıyorsan önce yedek al: Dosya → Yedek Oluştur.\n\n"
              "İzin yalnızca bu bilgisayardaki bu profil için geçerlidir; başka cihazlara eşitlenmez.",
    },
    "approval.no_path": {"en": "The collection file of this profile could not be read; permission cannot be given.",
                         "tr": "Bu profilin koleksiyon dosyası okunamadı; izin verilemez."},
    "approval.revoke_question": {
        "en": "Turn off tag writing in the '{profile}' profile?\n\n"
              "Existing wk:: tags stay. New notes are not tagged; bulk refresh and tag removal "
              "do not work. You can turn it back on at any time.",
        "tr": "'{profile}' profilinde etiket yazma izni kapatılsın mı?\n\n"
              "Mevcut wk:: etiketleri yerinde kalır. Yeni notlar etiketlenmez, toplu yenileme "
              "ve etiket kaldırma çalışmaz. İzni istediğin zaman yeniden açabilirsin.",
    },
    "approval.off": {"en": "Tag writing is off in the '{profile}' profile.",
                     "tr": "'{profile}' profilinde etiket yazma kapalı."},
    "approval.on": {"en": "Tag writing is on in the '{profile}' profile.",
                    "tr": "'{profile}' profilinde etiket yazma açık."},
    "approval.disabled": {
        "en": "Writing to notes is off in this profile ({profile}). "
              "To turn it on: Tools → Word Bridge → Allow tag writing in this profile. "
              "No note was changed.",
        "tr": "Bu profilde ({profile}) eklentinin nota yazması kapalı. "
              "Açmak için: Araçlar → Word Bridge → Bu profilde etiket yazmaya izin ver. "
              "Hiçbir not değiştirilmedi.",
    },

    # --- settings window ------------------------------------------------------
    "settings.title": {"en": "Word Bridge: Settings", "tr": "Word Bridge: Ayarlar"},
    "settings.choose": {"en": "— choose —", "tr": "— seç —"},
    "settings.not_found": {"en": "{name} (not found)", "tr": "{name} (bulunamadı)"},
    "settings.writing_box": {"en": "Tagging", "tr": "Etiketleme"},
    "settings.writing_note": {
        "en": "The add-on writes wk:: tags only to notes of the chosen note type in the chosen deck. "
              "The word field is only read.",
        "tr": "Eklenti yalnızca seçtiğin destedeki, seçtiğin not türündeki notlara wk:: etiketi yazar. "
              "Kelime alanı yalnızca okunur.",
    },
    "settings.deck": {"en": "Deck", "tr": "Deste"},
    "settings.note_type": {"en": "Note type", "tr": "Not türü"},
    "settings.field": {"en": "Word field", "tr": "Kelime alanı"},
    "settings.daily": {"en": "Refresh the tags once a day when a profile opens, without asking",
                       "tr": "Profil açılınca günde bir kez etiketleri sormadan yenile"},
    "settings.panel_box": {"en": "Home-screen panel (read only)",
                           "tr": "Ana ekran paneli (yalnızca okur)"},
    "settings.panel_note": {
        "en": "These only change the box under the deck list. Nothing is ever written to these notes.",
        "tr": "Bunlar yalnızca deste listesinin altındaki kutuyu değiştirir. Bu notlara hiçbir şey yazılmaz.",
    },
    "settings.tags": {"en": "Tags with their own row in \"Anki today\"",
                      "tr": "\"Anki bugün\" tablosunda kendi satırı olan etiketler"},
    "settings.tags_placeholder": {"en": "e.g. work reading (separate with spaces; may be empty)",
                                  "tr": "ör. work reading (boşlukla ayır; boş bırakılabilir)"},
    "settings.sources": {"en": "Extra note types counted in \"Words\"",
                         "tr": "\"Kelimeler\" sayısına katılan ek not türleri"},
    "settings.add": {"en": "Add…", "tr": "Ekle…"},
    "settings.remove": {"en": "Remove", "tr": "Kaldır"},
    "settings.source_title": {"en": "Extra counting source", "tr": "Ek sayım kaynağı"},
    "settings.half_filled": {
        "en": "Deck, note type and word field must be chosen together (or all three left empty). "
              "The settings were not saved.",
        "tr": "Deste, not türü ve kelime alanının üçü birlikte seçilmeli "
              "(ya da üçü de boş bırakılmalı). Ayarlar kaydedilmedi.",
    },
    "settings.scope_blocked": {
        "en": "In the current scope ('{deck}' deck, '{note_type}' note type) {n} notes have wk:: tags. "
              "If the deck or note type changes, these tags fall outside what the add-on can remove "
              "with one command.\n\n"
              "First remove them with Tools → Word Bridge → \"Remove WaniKani tags…\", "
              "then change the setting. The settings were not saved.",
        "tr": "Şu anki kapsamda ('{deck}' destesi, '{note_type}' not türü) "
              "{n} notta wk:: etiketi var. Deste ya da not türü değişirse "
              "bu etiketler eklentinin tek komutla kaldırabileceği kapsamın dışında kalır.\n\n"
              "Önce Araçlar → Word Bridge → \"WaniKani etiketlerini kaldır…\" ile kaldır, "
              "sonra ayarı değiştir. Ayarlar kaydedilmedi.",
    },
    "settings.permission_off": {
        "en": "Because the deck or note type changed, tag writing is now off in this profile. "
              "To allow it for the new scope: Tools → Word Bridge → Allow tag writing in this profile…",
        "tr": "Deste ya da not türü değiştiği için bu profilde etiket yazma izni kapandı. "
              "Yeni kapsam için yeniden izin vermek istersen: Araçlar → Word Bridge → "
              "Bu profilde etiket yazmaya izin ver…",
    },
    "settings.bad_list": {"en": "The '{key}' setting must be a list; it was ignored.",
                          "tr": "'{key}' ayarı bir liste olmalı; yok sayıldı."},
    "settings.bad_source": {"en": "An invalid entry in 'count_sources' was ignored.",
                            "tr": "'count_sources' içindeki geçersiz bir kayıt yok sayıldı."},
    "settings.bad_tag": {"en": "An invalid tag in 'panel_tags' was ignored.",
                         "tr": "'panel_tags' içindeki geçersiz bir etiket yok sayıldı."},
    "settings.token_key": {
        "en": "The settings contain a '{key}' field. The token is never stored in the settings; it was "
              "ignored. Please delete this field; the token lives only in your system's password store.",
        "tr": "Ayarlarda '{key}' alanı var. Token ayarlara yazılmaz, yok sayıldı. "
              "Lütfen bu alanı sil; token yalnızca işletim sisteminin parola kasasında durur.",
    },
    "settings.bad_value": {"en": "The value of the '{key}' setting is invalid; the default is used.",
                           "tr": "'{key}' ayarının değeri geçersiz, varsayılan kullanılıyor."},
    "settings.unknown": {"en": "Unknown setting '{key}' was ignored.",
                         "tr": "Bilinmeyen ayar '{key}' yok sayıldı."},

    # --- token ----------------------------------------------------------------
    "token.prompt": {
        "en": "Paste your WaniKani API token.\n\n"
              "On WaniKani → Settings → API Tokens, create a read-only token (no boxes ticked).\n\n"
              "Before it is saved, the token is tried once with WaniKani. It is kept only in your "
              "operating system's password store; never in a file, the settings or the log.",
        "tr": "WaniKani API token'ını yapıştır.\n\n"
              "WaniKani → Settings → API Tokens sayfasında yalnızca okuma izni olan (hiçbir "
              "kutu işaretli olmayan) bir token oluştur.\n\n"
              "Token kaydedilmeden önce WaniKani'ye bir kez sorularak denenir. Yalnızca işletim "
              "sisteminin parola kasasında saklanır; dosyaya, ayarlara ya da loga yazılmaz.",
    },
    "token.saved": {"en": "Token saved. The WaniKani connection works (level {level}).",
                    "tr": "Token kaydedildi. WaniKani bağlantısı çalışıyor (seviye {level})."},
    "token.rejected_on_save": {
        "en": "WaniKani did not accept this token. Make sure you copied it correctly, "
              "or create a new token. Nothing was saved.",
        "tr": "WaniKani bu token'ı kabul etmedi. Token'ı doğru kopyaladığından emin ol "
              "ya da yeni bir token oluştur. Hiçbir şey kaydedilmedi.",
    },
    "token.offline_on_save": {
        "en": "WaniKani could not be reached, so the token could not be tried and was not saved. "
              "Check your internet connection and try again.",
        "tr": "WaniKani'ye ulaşılamadı, bu yüzden token denenemedi ve kaydedilmedi. "
              "İnternet bağlantını kontrol edip yeniden dene.",
    },
    "token.not_saved": {"en": "{error}\n\nThe token was not saved.", "tr": "{error}\n\nToken kaydedilmedi."},
    "token.checking": {"en": "Word Bridge: trying the token with WaniKani…",
                       "tr": "Word Bridge: token WaniKani'de deneniyor…"},
    "token.delete_question": {
        "en": "Delete the WaniKani token from this computer's password store?\n\n"
              "Existing wk:: tags stay. Without a token WaniKani data is not updated and new notes "
              "are not tagged. You can save the token again at any time.",
        "tr": "WaniKani token'ı bu bilgisayarın parola kasasından silinsin mi?\n\n"
              "Mevcut wk:: etiketleri yerinde kalır. Token olmadan WaniKani verisi "
              "güncellenmez ve yeni notlar etiketlenmez. Token'ı istediğin zaman "
              "yeniden kaydedebilirsin.",
    },
    "token.deleted": {"en": "Token deleted.", "tr": "Token silindi."},
    "token.none_stored": {"en": "No token was stored.", "tr": "Kayıtlı bir token yoktu."},
    "token.missing": {
        "en": "No WaniKani token is saved. Save it with Tools → Word Bridge → \"Save WaniKani token…\".",
        "tr": "WaniKani token'ı kayıtlı değil. Araçlar → Word Bridge → "
              "\"WaniKani token'ını kaydet…\" ile kaydet.",
    },
    "token.bad_shape": {
        "en": "This does not look like a WaniKani API token. A token has 36 characters in the form "
              "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx.",
        "tr": "Bu bir WaniKani API token'ına benzemiyor. Token, "
              "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx biçiminde 36 karakterdir.",
    },
    "token.readback_failed": {"en": "The token was written to the password store but could not be read back; try again.",
                              "tr": "Token kasaya yazıldı ama geri okunamadı; yeniden dene."},
    "store.mac_unreachable": {"en": "The Keychain could not be reached ({error}).",
                              "tr": "Anahtar Zinciri'ne ulaşılamadı ({error})."},
    "store.mac_read": {"en": "The Keychain could not be read (code {code}).",
                       "tr": "Anahtar Zinciri okunamadı (kod {code})."},
    "store.mac_write_invalid": {"en": "Could not write to the Keychain (invalid value).",
                                "tr": "Anahtar Zinciri'ne yazılamadı (geçersiz değer)."},
    "store.mac_write": {"en": "Could not write to the Keychain (code {code}).",
                        "tr": "Anahtar Zinciri'ne yazılamadı (kod {code})."},
    "store.mac_delete": {"en": "Could not delete from the Keychain (code {code}).",
                         "tr": "Anahtar Zinciri'nden silinemedi (kod {code})."},
    "store.linux_unavailable": {
        "en": "No password store (Secret Service, e.g. GNOME Keyring or KWallet) and no secret-tool "
              "were found on this computer. Because the token could not be kept safely, it was not "
              "saved. Install secret-tool (e.g. the libsecret-tools package) and try again.",
        "tr": "Bu bilgisayarda bir parola kasası (Secret Service, ör. GNOME Keyring ya da "
              "KWallet) ve secret-tool bulunamadı. Token güvenli saklanamayacağı için "
              "kaydedilmedi. secret-tool'u kurup (ör. libsecret-tools paketi) yeniden dene.",
    },
    "store.linux_unreachable": {"en": "The password store could not be reached ({error}). ",
                                "tr": "Parola kasasına ulaşılamadı ({error}). "},
    "store.linux_read": {"en": "The password store could not be read (code {code}). ",
                         "tr": "Parola kasası okunamadı (kod {code}). "},
    "store.linux_write": {"en": "Could not write to the password store (code {code}). ",
                          "tr": "Parola kasasına yazılamadı (kod {code}). "},
    "store.linux_delete": {"en": "Could not delete from the password store (code {code}).",
                           "tr": "Parola kasasından silinemedi (kod {code})."},
    "store.win_read": {"en": "Credential Manager could not be read (code {code}).",
                       "tr": "Kimlik Bilgisi Yöneticisi okunamadı (kod {code})."},
    "store.win_decode": {"en": "The entry in Credential Manager could not be read.",
                         "tr": "Kimlik Bilgisi Yöneticisi'ndeki kayıt okunamadı."},
    "store.win_write": {"en": "Could not write to Credential Manager (code {code}).",
                        "tr": "Kimlik Bilgisi Yöneticisi'ne yazılamadı (kod {code})."},
    "store.win_delete": {"en": "Could not delete from Credential Manager (code {code}).",
                         "tr": "Kimlik Bilgisi Yöneticisi'nden silinemedi (kod {code})."},
    "store.none": {"en": "This operating system has no supported password store; the token was not saved.",
                   "tr": "Bu işletim sisteminde desteklenen bir parola kasası yok; token kaydedilmedi."},

    # --- WaniKani client ------------------------------------------------------
    "wk.blocked": {"en": "A request to an address outside WaniKani was blocked.",
                   "tr": "WaniKani dışında bir adrese istek engellendi."},
    "wk.unreachable": {"en": "WaniKani could not be reached ({error}).",
                       "tr": "WaniKani'ye ulaşılamadı ({error})."},
    "wk.empty_token": {"en": "The WaniKani token is empty.", "tr": "WaniKani token'ı boş."},
    "wk.bad_answer": {"en": "WaniKani sent an answer that could not be understood.",
                      "tr": "WaniKani'den anlaşılmayan bir cevap geldi."},
    "wk.rejected": {
        "en": "WaniKani rejected the token (401). It may be wrong or revoked: "
              "save it again with Tools → Word Bridge → \"Save WaniKani token…\".",
        "tr": "WaniKani token'ı reddetti (401). Token yanlış ya da iptal edilmiş olabilir: "
              "Araçlar → Word Bridge → \"WaniKani token'ını kaydet…\" ile yeniden kaydet.",
    },
    "wk.failed": {"en": "The WaniKani request failed (code {code}).",
                  "tr": "WaniKani isteği başarısız oldu (kod {code})."},
    "wk.no_subscription": {
        "en": "WaniKani subscription data (highest level you can access) is not there yet. "
              "First use Tools → Word Bridge → Update WaniKani data.",
        "tr": "WaniKani üyelik bilgisi (erişilebilen en yüksek seviye) henüz yok. "
              "Önce Araçlar → Word Bridge → WaniKani verisini güncelle.",
    },

    # --- skip reasons (previews and reports) ---------------------------------
    "scope.ok": {"en": "processed", "tr": "işlenir"},
    "scope.note_type": {"en": "note type '{name}'", "tr": "not tipi '{name}'"},
    "scope.no_cards": {"en": "note has no cards", "tr": "notun kartı yok"},
    "scope.other_deck": {"en": "one of its cards is in another deck",
                         "tr": "kartlarından biri başka destede"},
    "scope.no_field": {"en": "no '{field}' field", "tr": "'{field}' alanı yok"},

    # --- undo labels (Edit menu) ----------------------------------------------
    "undo.tags": {"en": "Word Bridge: WaniKani tags", "tr": "Word Bridge: WaniKani etiketleri"},
    "undo.refresh": {"en": "Word Bridge: bulk refresh", "tr": "Word Bridge: toplu yenileme"},
    "undo.daily": {"en": "Word Bridge: daily refresh", "tr": "Word Bridge: günlük yenileme"},
    "undo.remove": {"en": "Word Bridge: remove WaniKani tags", "tr": "Word Bridge: WaniKani etiketlerini kaldır"},

    # --- new notes, queue, daily refresh --------------------------------------
    "queue.locked": {"en": "Word Bridge: writing to notes is off in this profile.",
                     "tr": "Word Bridge: bu profilde nota yazma kapalı."},
    "queue.empty": {"en": "Word Bridge: no notes are waiting.", "tr": "Word Bridge: bekleyen not yok."},
    "queue.tagged": {"en": "Word Bridge: WaniKani tags added to {n} notes.",
                     "tr": "Word Bridge: {n} nota WaniKani etiketleri eklendi."},
    "queue.offline": {
        "en": "Word Bridge: WaniKani could not be reached. New notes are queued; "
              "trying again in about {minutes} min.",
        "tr": "Word Bridge: WaniKani'ye ulaşılamadı. Yeni notlar kuyrukta; "
              "yaklaşık {minutes} dk sonra tekrar denenecek.",
    },
    "queue.waiting": {
        "en": "Word Bridge: the last connection attempt failed. The notes are queued; "
              "trying again in about {minutes} min.",
        "tr": "Word Bridge: Son bağlantı denemesi başarısız olmuştu. Notlar kuyrukta; "
              "yaklaşık {minutes} dk sonra tekrar denenecek.",
    },
    "daily.done": {
        "en": "Word Bridge daily refresh: the WaniKani tags of {n} notes were updated. (To undo: Edit → Undo)",
        "tr": "Word Bridge günlük yenileme: {n} notun WaniKani etiketleri güncellendi. "
              "(Geri almak için: Düzen → Geri Al)",
    },
    "daily.nothing": {"en": "Word Bridge daily refresh: tags are up to date, no note changed.",
                      "tr": "Word Bridge günlük yenileme: etiketler güncel, değişen not yok."},
    "daily.offline": {"en": "Word Bridge: WaniKani could not be reached; the daily refresh will be tried "
                            "next time a profile opens.",
                      "tr": "Word Bridge: WaniKani'ye ulaşılamadı, günlük yenileme bir sonraki açılışta "
                            "denenecek."},

    # --- home-screen panel ----------------------------------------------------
    "panel.token_help": {"en": "To save it: Tools → Word Bridge → \"Save WaniKani token…\"",
                         "tr": "Kaydetmek için: Araçlar → Word Bridge → \"WaniKani token'ını kaydet…\""},
    "panel.offline": {"en": "WaniKani could not be reached; showing the last known values.",
                      "tr": "WaniKani'ye ulaşılamadı; son bilinen değerler gösteriliyor."},
    "panel.token_missing": {"en": "No WaniKani token is saved. ", "tr": "WaniKani token'ı kayıtlı değil. "},
    "panel.token_rejected": {
        "en": "WaniKani rejected the token (it may have been deleted or expired). "
              "Create a new read-only token and save it. ",
        "tr": "WaniKani token'ı reddetti (silinmiş ya da süresi dolmuş olabilir). "
              "Yeni bir salt okunur token oluşturup kaydet. ",
    },
    "panel.token_error": {"en": "The token could not be read from the password store. "
                                "Details: Tools → Word Bridge → Status.",
                          "tr": "Token parola kasasından okunamadı. Ayrıntı: Araçlar → Word Bridge → Durum."},
    "panel.no_data": {"en": "No WaniKani data yet. Tools → Word Bridge → Update WaniKani data.",
                      "tr": "Henüz WaniKani verisi yok. Araçlar → Word Bridge → WaniKani verisini güncelle."},
    "panel.progress": {"en": "Level and reviews", "tr": "Seviye ve tekrarlar"},
    "panel.level": {"en": "Level", "tr": "Seviye"},
    "panel.reviews": {"en": "Reviews waiting", "tr": "Bekleyen tekrar"},
    "panel.lessons": {"en": "Lessons waiting", "tr": "Bekleyen ders"},
    "panel.next_review": {"en": "Next review", "tr": "Sonraki tekrar"},
    "panel.vacation": {"en": "WaniKani vacation mode is on.", "tr": "WaniKani tatil modu açık."},
    "panel.age_problem": {"en": "WaniKani data was last received {age}.",
                          "tr": "WaniKani verisi en son {age} alındı."},
    "panel.age": {"en": "WaniKani data: {age}", "tr": "WaniKani verisi: {age}"},
    "panel.today": {"en": "Anki today", "tr": "Anki bugün"},
    "panel.new": {"en": "New", "tr": "Yeni"},
    "panel.learning": {"en": "Learning", "tr": "Öğreniliyor"},
    "panel.review": {"en": "Review", "tr": "Tekrar"},
    "panel.total": {"en": "Total", "tr": "Toplam"},
    "panel.deck_missing": {"en": "deck not found", "tr": "deste bulunamadı"},
    "panel.tagged_row": {"en": "tagged '{tag}'", "tr": "'{tag}' etiketli"},
    "panel.tag_note": {"en": "Tag rows have no daily limit: new = all cards not seen yet.",
                       "tr": "Etiket satırlarında günlük sınır uygulanmaz: yeni = henüz görülmemiş bütün kartlar."},
    "panel.words": {"en": "Words", "tr": "Kelimeler"},
    "panel.only_wk": {"en": "WaniKani only", "tr": "Yalnızca WaniKani"},
    "panel.only_anki": {"en": "Anki only", "tr": "Yalnızca Anki"},
    "panel.both": {"en": "In both", "tr": "İkisinde de"},
    "panel.wk_started": {"en": "Lessons done on WaniKani: {n}", "tr": "WaniKani'de dersi yapılmış: {n}"},
    "panel.anki_studied": {"en": "Studied in Anki: {n}", "tr": "Anki'de çalışılmış: {n}"},
    "panel.breakdown": {"en": " ({deck} {main} · {extra} {extra_n}; in both {both})",
                        "tr": " ({deck} {main} · {extra} {extra_n}; ikisinde birden {both})"},
    "panel.deck_fallback": {"en": "deck", "tr": "deste"},
    "panel.extra_sources": {"en": "extra sources", "tr": "ek kaynaklar"},
    "panel.same_word": {"en": "A word is counted once; only exactly the same spelling matches.",
                        "tr": "Aynı kelime bir kez sayılır; yalnızca birebir aynı yazılış eşleşir."},
    "time.no_reviews": {"en": "no reviews scheduled", "tr": "planlanmış tekrar yok"},
    "time.now": {"en": "now", "tr": "şimdi"},
    "time.today": {"en": "today", "tr": "bugün"},
    "time.tomorrow": {"en": "tomorrow", "tr": "yarın"},
    "age.never": {"en": "never", "tr": "hiç"},
    "age.just_now": {"en": "just now", "tr": "az önce"},
    "age.minutes": {"en": "{n} min ago", "tr": "{n} dk önce"},
    "age.hours": {"en": "{n} h ago", "tr": "{n} sa önce"},
    "age.days": {"en": "{n} days ago", "tr": "{n} gün önce"},
}
