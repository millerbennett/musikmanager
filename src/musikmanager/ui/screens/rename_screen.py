"""Rename screen — modal for bulk rename with pattern or regex."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Footer, Input, Label, RadioButton, RadioSet, Static

from musikmanager.fileops.renamer import execute_renames, plan_regex_rename, plan_rename
from musikmanager.models.track import Track


class RenameScreen(ModalScreen):
    """Modal screen for bulk renaming files."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
    ]

    class RenameComplete(Message):
        def __init__(self, results: list[dict[str, str]]) -> None:
            super().__init__()
            self.results = results

    def __init__(self, tracks: list[Track], default_pattern: str = "{track_number:02d} - {title}") -> None:
        super().__init__()
        self._tracks = tracks
        self._default_pattern = default_pattern

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-dialog"):
            yield Static("Bulk Rename", classes="modal-title")
            with RadioSet(id="rename-mode"):
                yield RadioButton("Pattern (tag-based)", value=True, id="mode-pattern")
                yield RadioButton("Regex (find/replace)", id="mode-regex")

            yield Label("Pattern:")
            yield Input(
                value=self._default_pattern,
                placeholder="e.g., {artist} - {title}",
                id="rename-pattern",
            )

            yield Label("Regex Find:")
            yield Input(placeholder="Regular expression", id="rename-find")
            yield Label("Regex Replace:")
            yield Input(placeholder="Replacement string", id="rename-replace")

            yield Static("Preview:", classes="label")
            yield DataTable(id="rename-preview")
            with Horizontal(classes="modal-buttons"):
                yield Button("Preview", variant="default", id="btn-preview")
                yield Button("Execute", variant="success", id="btn-execute")
                yield Button("Cancel", variant="error", id="btn-cancel")
            yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#rename-preview", DataTable)
        table.add_columns("Old Name", "New Name")
        self._update_preview()

    def _get_planned_renames(self) -> list[tuple]:
        mode_pattern = self.query_one("#mode-pattern", RadioButton)
        if mode_pattern.value:
            pattern = self.query_one("#rename-pattern", Input).value
            return plan_rename(self._tracks, pattern)
        else:
            find = self.query_one("#rename-find", Input).value
            replace = self.query_one("#rename-replace", Input).value
            if find:
                return plan_regex_rename(self._tracks, find, replace)
            return []

    def _update_preview(self) -> None:
        renames = self._get_planned_renames()
        table = self.query_one("#rename-preview", DataTable)
        table.clear()
        for old_path, new_path in renames:
            table.add_row(old_path.name, new_path.name)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-preview":
            self._update_preview()
        elif event.button.id == "btn-execute":
            self._execute()
        elif event.button.id == "btn-cancel":
            self.dismiss(None)

    def _execute(self) -> None:
        renames = self._get_planned_renames()
        results = execute_renames(renames)
        self.dismiss(results)

    def action_cancel(self) -> None:
        self.dismiss(None)
