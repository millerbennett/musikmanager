"""Quick-tag bar — single input to slap a tag on a song, with autocomplete."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.message import Message
from textual.suggester import Suggester
from textual.widget import Widget
from textual.widgets import Input, Label, Static

from musikmanager.models.track import Track


class TagSuggester(Suggester):
    """Autocomplete from the set of all existing user tags."""

    def __init__(self, known_tags: set[str]) -> None:
        super().__init__(use_cache=False, case_sensitive=False)
        self.known_tags = known_tags

    async def get_suggestion(self, value: str) -> str | None:
        if not value:
            return None
        v = value.lower()
        matches = sorted(t for t in self.known_tags if t.startswith(v))
        return matches[0] if matches else None


class TagEditor(Widget):
    """Quick-tag bar: type a tag, press Enter to apply. Escape to close.

    Shows current tags on the track and a single input field.
    """

    BINDINGS = [
        Binding("escape", "close", "Close", show=True, priority=True),
    ]

    class TagAdded(Message):
        def __init__(self, track: Track, tag: str) -> None:
            super().__init__()
            self.track = track
            self.tag = tag

    class TagRemoved(Message):
        def __init__(self, track: Track, tag: str) -> None:
            super().__init__()
            self.track = track
            self.tag = tag

    class EditorClosed(Message):
        pass

    def __init__(self, track: Track, known_tags: set[str], **kwargs) -> None:
        super().__init__(**kwargs)
        self._track = track
        self._known_tags = known_tags

    def compose(self) -> ComposeResult:
        tags_str = self._track.tags_display or "(none)"
        yield Static(
            f"Tag: {self._track.display_title}  |  Current: {tags_str}  |  "
            f"Prefix with - to remove  |  Enter: add  |  Esc: close",
            id="tag-prompt",
        )
        yield Input(
            placeholder="Type a tag and press Enter...",
            id="tag-input",
            suggester=TagSuggester(self._known_tags),
        )

    def on_mount(self) -> None:
        self.query_one("#tag-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        value = event.value.strip()
        if not value:
            return

        inp = self.query_one("#tag-input", Input)

        if value.startswith("-"):
            # Remove tag
            tag = value[1:].strip().lower()
            if tag and self._track.remove_tag(tag):
                self.post_message(self.TagRemoved(self._track, tag))
        else:
            # Add tag
            tag = value.lower()
            if self._track.add_tag(tag):
                self._known_tags.add(tag)
                self.post_message(self.TagAdded(self._track, tag))

        # Update display and clear input for next tag
        tags_str = self._track.tags_display or "(none)"
        self.query_one("#tag-prompt", Static).update(
            f"Tag: {self._track.display_title}  |  Current: {tags_str}  |  "
            f"Prefix with - to remove  |  Enter: add  |  Esc: close"
        )
        inp.value = ""

    def action_close(self) -> None:
        self.post_message(self.EditorClosed())
