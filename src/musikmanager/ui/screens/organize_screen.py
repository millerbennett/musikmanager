"""Organize screen — modal for tag-based file organization with dry-run preview."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Footer, Input, Label, Static

from musikmanager.fileops.organizer import execute_organize, plan_organize
from musikmanager.models.track import Track


class OrganizeScreen(ModalScreen):
    """Modal screen for organizing files by tags."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
    ]

    class OrganizeComplete(Message):
        def __init__(self, results: list[dict[str, str]]) -> None:
            super().__init__()
            self.results = results

    def __init__(
        self,
        tracks: list[Track],
        target_root: Path,
        default_pattern: str = "{artist}/{album}/{track_number:02d} - {title}",
    ) -> None:
        super().__init__()
        self._tracks = tracks
        self._target_root = target_root
        self._default_pattern = default_pattern

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-dialog"):
            yield Static("Organize Files by Tags", classes="modal-title")
            yield Label("Pattern:")
            yield Input(
                value=self._default_pattern,
                placeholder="e.g., {artist}/{album}/{track_number:02d} - {title}",
                id="organize-pattern",
            )
            yield Label("Target directory:")
            yield Input(
                value=str(self._target_root),
                id="organize-target",
            )
            yield Static("Preview:", classes="label")
            yield DataTable(id="organize-preview")
            with Horizontal(classes="modal-buttons"):
                yield Button("Preview", variant="default", id="btn-preview")
                yield Button("Execute", variant="success", id="btn-execute")
                yield Button("Cancel", variant="error", id="btn-cancel")
            yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#organize-preview", DataTable)
        table.add_columns("Source", "Destination")
        self._update_preview()

    def _update_preview(self) -> None:
        pattern = self.query_one("#organize-pattern", Input).value
        target = Path(self.query_one("#organize-target", Input).value)
        moves = plan_organize(self._tracks, target, pattern)

        table = self.query_one("#organize-preview", DataTable)
        table.clear()
        for src, dest in moves:
            table.add_row(src.name, str(dest.relative_to(target)))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-preview":
            self._update_preview()
        elif event.button.id == "btn-execute":
            self._execute()
        elif event.button.id == "btn-cancel":
            self.dismiss(None)

    def _execute(self) -> None:
        pattern = self.query_one("#organize-pattern", Input).value
        target = Path(self.query_one("#organize-target", Input).value)
        moves = plan_organize(self._tracks, target, pattern)
        results = execute_organize(moves)
        self.dismiss(results)

    def action_cancel(self) -> None:
        self.dismiss(None)
