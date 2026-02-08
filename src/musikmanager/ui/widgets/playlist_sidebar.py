"""Playlist sidebar — list of saved playlists and smart tags."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from textual.app import ComposeResult
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Label, ListItem, ListView, Static


class PlaylistSidebar(Widget):
    """Sidebar showing saved playlists and smart tag collections."""

    class PlaylistSelected(Message):
        def __init__(self, name: str, path: Optional[Path] = None, is_smart: bool = False) -> None:
            super().__init__()
            self.name = name
            self.path = path
            self.is_smart = is_smart

    def __init__(self, playlist_dir: Path | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._playlist_dir = playlist_dir
        self._smart_tags = [
            "today", "this_week", "recently_added", "recently_played",
            "needs_attention", "untagged", "top_rated", "liked", "rated", "unrated",
        ]

    def compose(self) -> ComposeResult:
        yield Static("Smart Tags", classes="label")
        yield ListView(id="smart-tag-list")
        yield Static("Playlists", classes="label")
        yield ListView(id="playlist-list")

    def on_mount(self) -> None:
        self._refresh_smart_tags()
        self._refresh_playlists()

    def _refresh_smart_tags(self) -> None:
        tag_list = self.query_one("#smart-tag-list", ListView)
        tag_list.clear()
        icons = {
            "today": "📅", "this_week": "📆", "recently_added": "🆕",
            "recently_played": "🎧", "untagged": "❓",
            "needs_attention": "📋", "top_rated": "⭐", "liked": "👍",
            "rated": "📊", "unrated": "⬜",
        }
        for tag in self._smart_tags:
            icon = icons.get(tag, "🏷")
            label = tag.replace("_", " ").title()
            tag_list.append(ListItem(Label(f"{icon} {label}"), name=tag))

    def _refresh_playlists(self) -> None:
        pl_list = self.query_one("#playlist-list", ListView)
        pl_list.clear()
        if self._playlist_dir and self._playlist_dir.exists():
            for m3u in sorted(self._playlist_dir.glob("*.m3u")):
                pl_list.append(ListItem(Label(f"🎵 {m3u.stem}"), name=str(m3u)))

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        name = item.name or ""

        if event.list_view.id == "smart-tag-list":
            self.post_message(self.PlaylistSelected(name=name, is_smart=True))
        elif event.list_view.id == "playlist-list":
            self.post_message(self.PlaylistSelected(name=Path(name).stem, path=Path(name)))

    def refresh_all(self) -> None:
        self._refresh_playlists()
