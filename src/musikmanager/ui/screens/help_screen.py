"""Help screen — full keybinding reference."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import DataTable, Footer, Static


KEYBINDINGS = [
    ("Global", "Space", "Play / Pause"),
    ("Global", "n", "Next track"),
    ("Global", "p", "Previous track"),
    ("Global", "← / →", "Skip 15 seconds"),
    ("Global", "+ / =", "Volume up 5%"),
    ("Global", "-", "Volume down 5%"),
    ("Global", "m", "Mute / Unmute"),
    ("Global", "r", "Cycle repeat (Off / One / All)"),
    ("Global", "/", "Focus search bar"),
    ("Global", "Ctrl+L", "Toggle activity log"),
    ("Global", "Ctrl+Z", "Undo last trash"),
    ("Global", "q", "Quit"),
    ("Global", "? / F1", "This help screen"),
    ("", "", ""),
    ("Track List", "Enter", "Play highlighted track"),
    ("Track List", "s", "Cycle rating (0 → 1 → 2 → 3)"),
    ("Track List", "1 / 2 / 3", "Rate: thumbs up (1-3)"),
    ("Track List", "0", "Clear rating"),
    ("Track List", "Backspace", "Thumbs down (auto-trash)"),
    ("Track List", "e", "Edit tags (inline)"),
    ("Track List", "i", "Toggle metadata panel"),
    ("Track List", "r", "Rename track"),
    ("Track List", "F2", "Bulk rename files"),
    ("Track List", "o", "Organize files by tags"),
    ("Track List", "a", "Add to playlist"),
    ("Track List", "x", "Trash file (with undo)"),
    ("", "", ""),
    ("Tag Editor", "Enter", "Save and close"),
    ("Tag Editor", "Escape", "Cancel and close"),
    ("", "", ""),
    ("File Browser", "Enter", "Open directory / select file"),
    ("", "", ""),
    ("Playlist Editor", "j / k", "Move track down / up"),
    ("Playlist Editor", "d", "Remove track from playlist"),
]


class HelpScreen(ModalScreen):
    """Modal help screen showing all keybindings."""

    BINDINGS = [
        Binding("escape", "dismiss", "Close"),
        Binding("question_mark", "dismiss", "Close"),
        Binding("f1", "dismiss", "Close"),
    ]

    def compose(self) -> ComposeResult:
        yield Static("Keybinding Reference", classes="modal-title")
        yield DataTable(id="help-table")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#help-table", DataTable)
        table.cursor_type = "row"
        table.add_columns("Scope", "Key", "Action")
        for scope, key, action in KEYBINDINGS:
            table.add_row(scope, key, action)

    def action_dismiss(self) -> None:
        self.app.pop_screen()
