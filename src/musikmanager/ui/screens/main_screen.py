"""Main screen — primary layout composing all panels."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header

from musikmanager.ui.widgets.activity_log import ActivityLogWidget
from musikmanager.ui.widgets.file_browser import MusicDirectoryTree
from musikmanager.ui.widgets.metadata_panel import MetadataPanel
from musikmanager.ui.widgets.now_playing_bar import NowPlayingBar
from musikmanager.ui.widgets.playlist_sidebar import PlaylistSidebar
from musikmanager.ui.widgets.search_bar import SearchBar
from musikmanager.ui.widgets.track_table import TrackTable


class MainScreen(Screen):
    """Primary screen: file browser + track table + now-playing bar."""

    def __init__(self, music_path, playlist_dir, activity_log, **kwargs):
        super().__init__(**kwargs)
        self._music_path = music_path
        self._playlist_dir = playlist_dir
        self._activity_log = activity_log

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main-container"):
            with Vertical(id="left-panel"):
                yield MusicDirectoryTree(
                    str(self._music_path), id="file-browser"
                )
                yield PlaylistSidebar(
                    playlist_dir=self._playlist_dir,
                    id="playlist-sidebar",
                )
            with Vertical(id="right-panel"):
                yield SearchBar(id="search-bar")
                yield TrackTable(id="track-table")
                yield MetadataPanel(id="metadata-panel")
                yield ActivityLogWidget(
                    activity_log=self._activity_log,
                    id="activity-log",
                )
        yield NowPlayingBar(id="now-playing-bar")
        yield Footer()
