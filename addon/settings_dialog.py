"""The settings window (Tools → add-on menu → Settings…, and Anki's own
"Config" button in the add-on list).

Deck, note type and word field are picked from lists read from the open
collection, so a typo cannot point the add-on at the wrong place. Saving
checks core/scope_change.py first: the deck / note type cannot move away while
notes in the old scope still carry wk:: tags. Reading only: nothing here
writes to the collection; the settings go to Anki's add-on config.
"""

from __future__ import annotations

from typing import Callable

from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from .i18n import tr
from .settings import CountSource, Settings


def _deck_names(col) -> list[str]:
    return sorted((d.name for d in col.decks.all_names_and_ids(include_filtered=False)),
                  key=str.casefold)


def _notetype_names(col) -> list[str]:
    return sorted((m.name for m in col.models.all_names_and_ids()), key=str.casefold)


def _field_names(col, notetype: str) -> list[str]:
    m = col.models.by_name(notetype) if notetype else None
    return [f["name"] for f in m["flds"]] if m else []


def _fill(combo: QComboBox, names: list[str], current: str) -> None:
    """Placeholder first; a saved value that no longer exists stays visible."""
    combo.blockSignals(True)
    combo.clear()
    combo.addItem(tr("settings.choose"), "")
    for name in names:
        combo.addItem(name, name)
    if current and current not in names:
        combo.addItem(tr("settings.not_found", name=current), current)
    index = combo.findData(current) if current else 0
    combo.setCurrentIndex(max(index, 0))
    combo.blockSignals(False)


class SourceDialog(QDialog):
    """Pick one extra counting source: note type + word field."""

    def __init__(self, parent, col) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("settings.source_title"))
        self.col = col
        self.notetype = QComboBox()
        self.field = QComboBox()
        _fill(self.notetype, _notetype_names(col), "")
        _fill(self.field, [], "")
        self.notetype.currentIndexChanged.connect(self._notetype_changed)
        form = QFormLayout()
        form.addRow(tr("settings.note_type"), self.notetype)
        form.addRow(tr("settings.field"), self.field)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _notetype_changed(self) -> None:
        _fill(self.field, _field_names(self.col, self.notetype.currentData() or ""), "")

    def source(self) -> CountSource | None:
        nt, fd = self.notetype.currentData() or "", self.field.currentData() or ""
        return CountSource(nt, fd) if nt and fd else None


class SettingsDialog(QDialog):
    def __init__(self, parent, col, current: Settings,
                 on_save: Callable[[Settings], bool]) -> None:
        """on_save(new) returns True when the settings were saved (the window closes)."""
        super().__init__(parent)
        self.setWindowTitle(tr("settings.title"))
        self.col = col
        self.on_save = on_save
        self.sources: list[CountSource] = list(current.count_sources)

        self.deck = QComboBox()
        self.notetype = QComboBox()
        self.field = QComboBox()
        _fill(self.deck, _deck_names(col), current.deck_name)
        _fill(self.notetype, _notetype_names(col), current.note_type)
        _fill(self.field, _field_names(col, current.note_type), current.expression_field)
        self.notetype.currentIndexChanged.connect(self._notetype_changed)

        self.daily = QCheckBox(tr("settings.daily"))
        self.daily.setChecked(current.auto_refresh_daily)
        self.tag_edit = QLineEdit(" ".join(current.panel_tags))
        self.tag_edit.setPlaceholderText(tr("settings.tags_placeholder"))

        self.source_list = QListWidget()
        self.source_list.setMaximumHeight(90)
        add = QPushButton(tr("settings.add"))
        remove = QPushButton(tr("settings.remove"))
        add.clicked.connect(self._add_source)
        remove.clicked.connect(self._remove_source)
        source_buttons = QHBoxLayout()
        source_buttons.addWidget(add)
        source_buttons.addWidget(remove)
        source_buttons.addStretch()
        self._refresh_sources()

        # Two titled boxes: what the add-on writes to, and what the panel shows.
        writing = QGroupBox(tr("settings.writing_box"))
        form = QFormLayout(writing)
        form.addRow(self._note(tr("settings.writing_note")))
        form.addRow(tr("settings.deck"), self.deck)
        form.addRow(tr("settings.note_type"), self.notetype)
        form.addRow(tr("settings.field"), self.field)
        form.addRow(self.daily)

        panel = QGroupBox(tr("settings.panel_box"))
        panel_layout = QVBoxLayout(panel)
        panel_layout.addWidget(self._note(tr("settings.panel_note")))
        panel_layout.addWidget(QLabel(tr("settings.tags")))
        panel_layout.addWidget(self.tag_edit)
        panel_layout.addWidget(QLabel(tr("settings.sources")))
        panel_layout.addWidget(self.source_list)
        panel_layout.addLayout(source_buttons)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(writing)
        layout.addWidget(panel)
        layout.addWidget(buttons)
        self.setMinimumWidth(520)

    @staticmethod
    def _note(text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        return label

    def _notetype_changed(self) -> None:
        nt = self.notetype.currentData() or ""
        keep = self.field.currentData() or ""
        _fill(self.field, _field_names(self.col, nt), keep if keep in _field_names(self.col, nt) else "")

    def _refresh_sources(self) -> None:
        self.source_list.clear()
        for s in self.sources:
            self.source_list.addItem(f"{s.note_type} → {s.field}")

    def _add_source(self) -> None:
        d = SourceDialog(self, self.col)
        if d.exec() and d.source() and d.source() not in self.sources:
            self.sources.append(d.source())
            self._refresh_sources()

    def _remove_source(self) -> None:
        row = self.source_list.currentRow()
        if 0 <= row < len(self.sources):
            del self.sources[row]
            self._refresh_sources()

    def result_settings(self) -> Settings:
        return Settings(
            deck_name=self.deck.currentData() or "",
            note_type=self.notetype.currentData() or "",
            expression_field=self.field.currentData() or "",
            auto_refresh_daily=self.daily.isChecked(),
            count_sources=tuple(self.sources),
            panel_tags=tuple(dict.fromkeys(self.tag_edit.text().split())),
        )

    def _save(self) -> None:
        if self.on_save(self.result_settings()):
            self.accept()
