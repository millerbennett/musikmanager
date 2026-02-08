"""Search bar widget with debounced filtering."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.message import Message
from textual.timer import Timer
from textual.widget import Widget
from textual.widgets import Input


class SearchBar(Widget):
    """Search/filter input with debounced change events."""

    class SearchChanged(Message):
        def __init__(self, query: str) -> None:
            super().__init__()
            self.query = query

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._debounce_timer: Timer | None = None

    def compose(self) -> ComposeResult:
        yield Input(placeholder="Search tracks... (/ to focus)", id="search-input")

    def on_input_changed(self, event: Input.Changed) -> None:
        if self._debounce_timer:
            self._debounce_timer.stop()
        self._debounce_timer = self.set_timer(0.3, self._emit_search)

    def _emit_search(self) -> None:
        query = self.query_one("#search-input", Input).value
        self.post_message(self.SearchChanged(query))

    def on_key(self, event) -> None:
        if event.key == "escape":
            inp = self.query_one("#search-input", Input)
            if inp.has_focus:
                self.app.query_one("#track-table").focus()
                event.prevent_default()
                event.stop()

    def focus_input(self) -> None:
        self.query_one("#search-input", Input).focus()

    def clear(self) -> None:
        self.query_one("#search-input", Input).value = ""
