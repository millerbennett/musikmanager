"""Metadata panel — read-only display of track tags."""

from __future__ import annotations

from typing import Optional

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Label, Static

from musikmanager.models.track import Track

RATING_DISPLAY = {0: "Unrated", 1: "👍", 2: "👍👍", 3: "👍👍👍"}


class MetadataPanel(Widget):
    """Collapsible panel showing full tag details for a track."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._track: Optional[Track] = None

    def compose(self) -> ComposeResult:
        yield Static("No track selected", id="metadata-content")

    def show_track(self, track: Track) -> None:
        self._track = track
        content = self.query_one("#metadata-content", Static)

        lines = [
            f"Title:   {track.display_title}",
        ]
        if track.genre:
            lines.append(f"Genre:   {track.genre}")
        if track.year:
            lines.append(f"Year:    {track.year}")
        if track.track_number:
            tn = f"{track.track_number}"
            if track.track_total:
                tn += f"/{track.track_total}"
            lines.append(f"Track:   {tn}")
        if track.bitrate:
            lines.append(f"Bitrate: {track.bitrate // 1000}kbps")
        lines.append(f"Rating:  {RATING_DISPLAY.get(track.rating, 'Unrated')}")
        lines.append(f"File:    {track.path.name}")

        content.update("\n".join(lines))

    def clear(self) -> None:
        self._track = None
        content = self.query_one("#metadata-content", Static)
        content.update("No track selected")
