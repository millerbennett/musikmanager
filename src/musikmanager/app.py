"""Main Textual App — wires together all widgets, screens, keybindings, and the player."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DirectoryTree, Footer, Header

from musikmanager.audio.pygame_backend import PygameBackend
from musikmanager.audio.player import Player
from musikmanager.config import Config
from musikmanager.fileops.utils import TrashManager
from musikmanager.fileops.watcher import FileWatcher
from musikmanager.models.activity import ActivityLog
from musikmanager.models.library import Library
from musikmanager.models.playlist import Playlist
from musikmanager.models.track import Track
from musikmanager.models.userdata import UserDataStore
from musikmanager.ui.screens.help_screen import HelpScreen
from musikmanager.ui.screens.organize_screen import OrganizeScreen
from musikmanager.ui.screens.playlist_screen import PlaylistScreen
from musikmanager.ui.screens.rename_screen import RenameScreen
from musikmanager.ui.widgets.activity_log import ActivityLogWidget
from musikmanager.ui.widgets.file_browser import MusicDirectoryTree
from musikmanager.ui.widgets.metadata_panel import MetadataPanel
from musikmanager.ui.widgets.now_playing_bar import NowPlayingBar
from musikmanager.ui.widgets.playlist_sidebar import PlaylistSidebar
from musikmanager.ui.widgets.search_bar import SearchBar
from musikmanager.ui.widgets.tag_editor import TagEditor
from musikmanager.ui.widgets.track_table import TrackTable

# Skip interval for quick preview (seconds)
SKIP_INTERVAL = 15


def _data_path(config: Config) -> Path:
    return config.activity_log_path.parent / "userdata.json"


class MusikManagerApp(App):
    """musikmanager — terminal music file manager."""

    TITLE = "musikmanager"
    CSS_PATH = Path(__file__).parent / "ui" / "styles" / "app.tcss"

    # IMPORTANT: Only modifier-key combos get priority=True.
    # Single-letter bindings must NOT be priority, otherwise they
    # intercept keystrokes when Input widgets have focus.
    BINDINGS = [
        # Playback — single keys, no priority (Input gets them when focused)
        Binding("space", "toggle_pause", "Play/Pause"),
        Binding("n", "next_track", "Next"),
        Binding("p", "previous_track", "Prev"),
        Binding("plus", "volume_up", "Vol+", show=False),
        Binding("equal", "volume_up", "Vol+", show=False),
        Binding("minus", "volume_down", "Vol-", show=False),
        Binding("m", "toggle_mute", "Mute", show=False),

        Binding("R", "cycle_repeat", "Repeat", show=False),
        # Quick skip preview
        Binding("right", "skip_forward", ">>"),
        Binding("left", "skip_backward", "<<"),
        # Search
        Binding("slash", "focus_search", "/Search"),
        # Tag editor & metadata
        Binding("e", "open_tag_editor", "Tag"),
        Binding("i", "toggle_metadata", "Info"),
        # File operations
        Binding("o", "open_organize", "Organize"),
        Binding("r", "quick_rename", "Rename"),
        Binding("f2", "open_rename", "BulkRename", show=False),
        Binding("a", "add_to_playlist", "Add to PL"),
        Binding("d", "remove_from_playlist", "Remove from PL"),
        Binding("D", "delete_playlist", "Delete PL"),
        Binding("x", "trash_track", "Trash"),
        Binding("ctrl+z", "undo_trash", "Undo Trash", priority=True),
        # Rating
        Binding("s", "cycle_rate", "Rate"),
        Binding("1", "rate_1", show=False),
        Binding("2", "rate_2", show=False),
        Binding("3", "rate_3", show=False),
        Binding("0", "rate_clear", show=False),
        Binding("backspace", "thumbs_down", show=False),
        # Activity log
        Binding("ctrl+l", "toggle_activity_log", "Activity", priority=True),
        # Help & Quit
        Binding("question_mark", "show_help", "?Help"),
        Binding("f1", "show_help", "Help", show=False),
        Binding("q", "quit_app", "Quit"),
    ]

    def __init__(
        self,
        music_path: Path | None = None,
        playlist_path: Path | None = None,
    ) -> None:
        super().__init__()
        self.config = Config.load()
        self.music_path = music_path or self.config.music_dir

        # Core state
        self.library = Library(root=self.music_path)
        self.activity_log = ActivityLog(log_path=self.config.activity_log_path)
        self.user_data = UserDataStore(_data_path(self.config))
        self.trash_manager = TrashManager(
            self.config.trash_dir,
            undo_seconds=self.config.trash_undo_seconds,
        )

        # Audio
        backend = PygameBackend()
        self.player = Player(backend)
        self.player.set_volume(self.config.volume)

        # State
        self._tag_editor_visible = False
        self._activity_log_visible = False
        self._metadata_visible = True
        self._highlighted_track: Optional[Track] = None
        self._current_playlist: Optional[Playlist] = None  # Set when viewing a playlist
        self._initial_playlist_path = playlist_path

        # File watcher for auto-detecting new files
        self._file_watcher = FileWatcher(self.music_path, self._on_new_file)

    def _set_playlist_context(self, playlist: Optional[Playlist]) -> None:
        """Set the current playlist context and refresh the footer."""
        self._current_playlist = playlist
        try:
            self.refresh_bindings()
        except Exception:
            pass

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main-container"):
            with Vertical(id="left-panel"):
                yield MusicDirectoryTree(
                    str(self.music_path), id="file-browser"
                )
                yield PlaylistSidebar(
                    playlist_dir=self.config.playlist_dir,
                    id="playlist-sidebar",
                )
            with Vertical(id="right-panel"):
                yield SearchBar(id="search-bar")
                yield TrackTable(id="track-table")
                yield MetadataPanel(id="metadata-panel")
                yield ActivityLogWidget(
                    activity_log=self.activity_log,
                    id="activity-log",
                )
        yield NowPlayingBar(id="now-playing-bar")
        yield Footer()

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        """Dynamically show/hide context-dependent bindings."""
        if action in ("remove_from_playlist", "delete_playlist"):
            return self._current_playlist is not None
        return True

    def on_mount(self) -> None:
        self.run_worker(self._scan_library(), thread=False)
        self.set_interval(0.5, self._tick)
        # Focus track table instead of file browser
        try:
            self.query_one("#track-table", TrackTable).focus()
        except Exception:
            pass

    def on_unmount(self) -> None:
        """Clean up resources when app exits."""
        self._file_watcher.stop()
        self.player.stop()

    async def _scan_library(self) -> None:
        self.notify("Scanning library...", timeout=3)

        async def progress(current, total, track):
            if current % 50 == 0 or current == total:
                self.sub_title = f"Scanning... {current}/{total}"

        await self.library.scan(progress_callback=progress)

        # Apply persisted user data (ratings, tags) to scanned tracks
        for track in self.library.tracks:
            self.user_data.apply_to_track(track)

        # Index playlists so tracks know which playlists they belong to
        self.library.index_playlists(self.config.playlist_dir)

        self.sub_title = f"{len(self.library.tracks)} tracks"

        try:
            table = self.query_one("#track-table", TrackTable)
            table.load_tracks(self.library.tracks)
        except Exception:
            pass

        if self._initial_playlist_path:
            pl = Playlist.load_m3u(self._initial_playlist_path)
            try:
                table = self.query_one("#track-table", TrackTable)
                table.load_tracks(pl.tracks)
            except Exception:
                pass

        # Start file watcher after initial scan
        self._file_watcher.start()

    def _on_new_file(self, filepath: Path) -> None:
        """Handle new file detected by watcher."""
        from musikmanager.tags.scanner import scan_single_file
        
        # Scan the new file
        try:
            track = scan_single_file(filepath)
            if track:
                # Add to library
                self.library.add_track(track)
                self.user_data.apply_to_track(track)
                
                # Update UI on main thread
                self.call_from_thread(self._add_track_to_ui, track)
        except Exception:
            pass

    def _add_track_to_ui(self, track: Track) -> None:
        """Add a new track to the UI (called from main thread)."""
        try:
            table = self.query_one("#track-table", TrackTable)
            # Simple approach: reload all tracks
            table.load_tracks(self.library.tracks)
            self.notify(f"New track: {track.display_title}", timeout=3)
            self.sub_title = f"{len(self.library.tracks)} tracks"
        except Exception:
            pass

    def _tick(self) -> None:
        try:
            bar = self.query_one("#now-playing-bar", NowPlayingBar)
            bar.update_from_player(self.player)
        except Exception:
            pass

        # Animate playing track indicator
        try:
            table = self.query_one("#track-table", TrackTable)
            if self.player.is_playing:
                table.animate_playing()
        except Exception:
            pass

        if self.player.check_track_finished():
            track = self.player.current_track
            if track:
                track.last_played = datetime.now()
                self.user_data.set_last_played(track.path)
            try:
                bar = self.query_one("#now-playing-bar", NowPlayingBar)
                bar.update_from_player(self.player)
                table = self.query_one("#track-table", TrackTable)
                table.highlight_playing(self.player.current_track)
            except Exception:
                pass

    # --- Centralized UI sync ---

    def _notify_track_changed(self, track: Track) -> None:
        """Single entry point: a track's data changed, push it to the UI.

        Updates the track table row and the metadata panel (if visible and
        showing this track).  Every action that mutates track data should
        call this instead of reaching into the table directly.
        """
        try:
            table = self.query_one("#track-table", TrackTable)
            table.update_track(track)
        except Exception:
            pass

        if (
            self._metadata_visible
            and self._highlighted_track
            and self._highlighted_track.path == track.path
        ):
            try:
                panel = self.query_one("#metadata-panel", MetadataPanel)
                panel.show_track(track)
            except Exception:
                pass

    # --- Track table events ---

    def on_track_table_track_selected(self, event: TrackTable.TrackSelected) -> None:
        table = self.query_one("#track-table", TrackTable)
        all_tracks = table.get_selected_tracks()
        idx = next((i for i, t in enumerate(all_tracks) if t.path == event.track.path), 0)
        self.player.play_queue(all_tracks, start_index=idx)
        event.track.last_played = datetime.now()
        self.user_data.set_last_played(event.track.path)
        table.highlight_playing(event.track)

    def on_track_table_track_highlighted(self, event: TrackTable.TrackHighlighted) -> None:
        self._highlighted_track = event.track
        if self._metadata_visible:
            try:
                panel = self.query_one("#metadata-panel", MetadataPanel)
                panel.show_track(event.track)
            except Exception:
                pass

    # --- Directory tree events ---

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected) -> None:
        self._set_playlist_context(None)
        filepath = Path(str(event.path))
        parent = filepath.parent
        tracks = self.library.tracks_in_directory(parent)
        if not tracks:
            from musikmanager.tags.scanner import scan_directory_sync
            tracks = scan_directory_sync(parent)
            for t in tracks:
                self.user_data.apply_to_track(t)
                self.library.add_track(t)

        table = self.query_one("#track-table", TrackTable)
        table.load_tracks(tracks)

    def on_directory_tree_directory_selected(self, event: DirectoryTree.DirectorySelected) -> None:
        self._set_playlist_context(None)
        directory = Path(str(event.path))
        tracks = self.library.tracks_under_directory(directory)
        if not tracks:
            from musikmanager.tags.scanner import scan_directory_sync
            tracks = scan_directory_sync(directory)
            for t in tracks:
                self.user_data.apply_to_track(t)
                self.library.add_track(t)

        table = self.query_one("#track-table", TrackTable)
        table.load_tracks(tracks)

    # --- Playlist sidebar events ---

    def on_playlist_sidebar_playlist_selected(self, event: PlaylistSidebar.PlaylistSelected) -> None:
        table = self.query_one("#track-table", TrackTable)
        if event.is_smart:
            self._set_playlist_context(None)
            tracks = self.library.get_smart_playlist(event.name)
            table.load_tracks(tracks)
            self.sub_title = f"{event.name.replace('_', ' ').title()} ({len(tracks)} tracks)"
        elif event.path:
            pl = Playlist.load_m3u(event.path)
            self._set_playlist_context(pl)
            resolved = []
            for t in pl.tracks:
                lib_track = self.library.get_by_path(t.path)
                resolved.append(lib_track if lib_track else t)
            pl.tracks = resolved  # Keep resolved references in the playlist
            table.load_tracks(resolved)
            self.sub_title = f"{event.name} ({len(resolved)} tracks)"

    # --- Search events ---

    def on_search_bar_search_changed(self, event: SearchBar.SearchChanged) -> None:
        self._set_playlist_context(None)
        results = self.library.search(event.query)
        table = self.query_one("#track-table", TrackTable)
        table.load_tracks(results)

    # --- Tag editor events (new quick-tag system) ---

    def on_tag_editor_tag_added(self, event: TagEditor.TagAdded) -> None:
        track = event.track
        track.last_tagged = datetime.now()
        self.user_data.set_tags(track.path, track.user_tags)
        self.library.update_track(track)
        self._notify_track_changed(track)

        self.activity_log.record_tag_edit(
            track.path, {"tag_added": ("", event.tag)}
        )
        self.notify(f"Tagged: +{event.tag}", timeout=2)

    def on_tag_editor_tag_removed(self, event: TagEditor.TagRemoved) -> None:
        track = event.track
        self.user_data.set_tags(track.path, track.user_tags)
        self.library.update_track(track)
        self._notify_track_changed(track)

        self.activity_log.record_tag_edit(
            track.path, {"tag_removed": (event.tag, "")}
        )
        self.notify(f"Untagged: -{event.tag}", timeout=2)

    def on_tag_editor_editor_closed(self, event: TagEditor.EditorClosed) -> None:
        self._remove_tag_editor()

    def _remove_tag_editor(self) -> None:
        self._tag_editor_visible = False
        try:
            editor = self.query_one("#tag-editor", TagEditor)
            editor.remove()
        except Exception:
            pass

    # --- Playback actions ---

    def action_toggle_pause(self) -> None:
        self.player.toggle_pause()
        if self.player.current_track:
            self.player.current_track.last_played = datetime.now()

    def action_next_track(self) -> None:
        self.player.next_track()
        if self.player.current_track:
            self.player.current_track.last_played = datetime.now()
            self.user_data.set_last_played(self.player.current_track.path)
            try:
                table = self.query_one("#track-table", TrackTable)
                table.highlight_playing(self.player.current_track)
            except Exception:
                pass

    def action_previous_track(self) -> None:
        self.player.previous_track()
        if self.player.current_track:
            self.player.current_track.last_played = datetime.now()
            self.user_data.set_last_played(self.player.current_track.path)
            try:
                table = self.query_one("#track-table", TrackTable)
                table.highlight_playing(self.player.current_track)
            except Exception:
                pass

    def action_skip_forward(self) -> None:
        self.player.seek_relative(SKIP_INTERVAL)

    def action_skip_backward(self) -> None:
        self.player.seek_relative(-SKIP_INTERVAL)

    def action_volume_up(self) -> None:
        self.player.volume_up()

    def action_volume_down(self) -> None:
        self.player.volume_down()

    def action_toggle_mute(self) -> None:
        self.player.toggle_mute()



    def action_cycle_repeat(self) -> None:
        self.player.cycle_repeat()
        self.notify(f"Repeat: {self.player.repeat_mode.label}", timeout=2)

    # --- Search ---

    def action_focus_search(self) -> None:
        try:
            search = self.query_one("#search-bar", SearchBar)
            search.focus_input()
        except Exception:
            pass

    # --- Tag editor ---

    def action_open_tag_editor(self) -> None:
        track = self._highlighted_track or self.player.current_track
        if not track:
            self.notify("No track selected", timeout=2)
            return

        self._remove_tag_editor()

        editor = TagEditor(
            track=track,
            known_tags=self.user_data.all_tags,
            id="tag-editor",
        )
        try:
            right_panel = self.query_one("#right-panel")
            right_panel.mount(editor, before="#metadata-panel")
            self._tag_editor_visible = True
        except Exception:
            pass

    # --- Metadata panel ---

    def action_toggle_metadata(self) -> None:
        self._metadata_visible = not self._metadata_visible
        try:
            panel = self.query_one("#metadata-panel", MetadataPanel)
            panel.display = self._metadata_visible
        except Exception:
            pass

    # --- Rating (persisted to sidecar JSON, no file lock issues) ---

    def _rate_track(self, rating: int) -> None:
        track = self._highlighted_track or self.player.current_track
        if not track:
            return
        old_rating = track.rating
        track.rating = rating
        track.last_tagged = datetime.now()
        self.user_data.set_rating(track.path, rating)
        self.library.update_track(track)

        self.activity_log.record_tag_edit(
            track.path, {"rating": (str(old_rating), str(rating))}
        )
        self._notify_track_changed(track)

        labels = {0: "Cleared", 1: "👍", 2: "👍👍", 3: "👍👍👍"}
        self.notify(f"Rated: {labels.get(rating, str(rating))}", timeout=2)

    def action_rate_1(self) -> None:
        self._rate_track(1)

    def action_rate_2(self) -> None:
        self._rate_track(2)

    def action_rate_3(self) -> None:
        self._rate_track(3)

    def action_rate_clear(self) -> None:
        self._rate_track(0)

    def action_cycle_rate(self) -> None:
        """Cycle through ratings: 0 → 1 → 2 → 3 → 0."""
        track = self._highlighted_track or self.player.current_track
        if not track:
            self.notify("No track selected", timeout=2)
            return
        new_rating = (track.rating + 1) % 4
        self._rate_track(new_rating)

    def action_thumbs_down(self) -> None:
        track = self._highlighted_track or self.player.current_track
        if track:
            self._do_trash_track(track)

    # --- File operations ---

    def action_open_organize(self) -> None:
        table = self.query_one("#track-table", TrackTable)
        tracks = table.get_selected_tracks()
        if not tracks:
            self.notify("No tracks to organize", timeout=2)
            return

        def on_result(result):
            if result:
                for r in result:
                    if r["status"] == "moved":
                        Playlist.update_path_in_all(
                            self.config.playlist_dir,
                            Path(r["source"]), Path(r["dest"]),
                        )
                        self.activity_log.record_file_move(
                            Path(r["source"]), Path(r["dest"]), action="organize"
                        )
                self.notify(f"Organized {len(result)} files", timeout=3)
                self.run_worker(self._scan_library(), thread=False)

        self.push_screen(
            OrganizeScreen(
                tracks=tracks,
                target_root=self.music_path,
                default_pattern=self.config.organize_pattern,
            ),
        )

    def action_quick_rename(self) -> None:
        """Inline rename of the current track without interrupting playback."""
        track = self._highlighted_track
        if not track:
            self.notify("No track selected", timeout=2)
            return

        from textual.widgets import Input
        from textual.widget import Widget

        # Create inline rename widget
        class InlineRename(Widget):
            def __init__(self, track, app_ref, **kwargs):
                super().__init__(**kwargs)
                self.track = track
                self.app_ref = app_ref

            def compose(self):
                yield Input(
                    value=self.track.path.stem,
                    placeholder="New filename",
                    id="rename-input",
                )

            def on_mount(self):
                self.query_one("#rename-input", Input).focus()

            def on_input_submitted(self, event: Input.Submitted):
                new_name = event.value.strip()
                if new_name and new_name != self.track.path.stem:
                    self._do_rename(new_name)
                self._close()

            def on_key(self, event):
                if event.key == "escape":
                    self._close()
                    event.stop()

            def _close(self):
                self.remove()
                try:
                    self.app_ref.query_one("#track-table", TrackTable).focus()
                except Exception:
                    pass

            def _do_rename(self, new_name: str):
                from musikmanager.fileops.utils import sanitize_filename
                new_name = sanitize_filename(new_name)
                new_path = self.track.path.parent / (new_name + self.track.extension)

                if new_path.exists() and new_path != self.track.path:
                    self.app_ref.notify(f"File already exists: {new_name}", timeout=3)
                    return

                try:
                    old_path = self.track.path
                    player = self.app_ref.player

                    # Check if this track is currently playing
                    is_playing = (
                        player.current_track
                        and player.current_track.path == old_path
                    )

                    # Release the file handle before renaming
                    resume_pos = 0.0
                    was_paused = False
                    if is_playing:
                        resume_pos = player.backend.position
                        was_paused = player.backend.is_paused
                        player.backend.unload()

                    # Rename the file
                    old_path.rename(new_path)

                    # Preserve user data (ratings, tags) by updating path in store
                    self.app_ref.user_data.rename_path(old_path, new_path)

                    # Update track reference
                    self.track.path = new_path
                    self.app_ref.library.update_track_path(old_path, self.track)

                    # Resume playback from the new path
                    if is_playing:
                        player.backend.load(new_path)
                        player.backend.seek(resume_pos)
                        if was_paused:
                            player.backend.pause()

                    # Update playlist files that reference the old path
                    Playlist.update_path_in_all(
                        self.app_ref.config.playlist_dir, old_path, new_path,
                    )

                    # Log activity
                    self.app_ref.activity_log.record_file_move(
                        old_path, new_path, action="rename"
                    )

                    # Update table display
                    try:
                        from musikmanager.ui.widgets.track_table import TrackTable
                        table = self.app_ref.query_one("#track-table", TrackTable)
                        table.update_track_path(old_path, self.track)
                    except Exception:
                        pass

                    # Refresh the directory tree so renamed file shows up
                    try:
                        tree = self.app_ref.query_one("#file-browser")
                        tree.reload()
                    except Exception:
                        pass

                    self.app_ref.notify(f"Renamed to: {new_name}", timeout=2)
                except Exception as e:
                    self.app_ref.notify(f"Rename failed: {e}", timeout=5)

        # Mount inline rename widget
        try:
            right_panel = self.query_one("#right-panel")
            right_panel.mount(InlineRename(track, self, id="inline-rename"), before="#track-table")
        except Exception:
            pass

    def action_open_rename(self) -> None:
        table = self.query_one("#track-table", TrackTable)
        tracks = table.get_selected_tracks()
        if not tracks:
            self.notify("No tracks to rename", timeout=2)
            return

        def on_result(result):
            if result:
                for r in result:
                    if r["status"] == "renamed":
                        Playlist.update_path_in_all(
                            self.config.playlist_dir,
                            Path(r["source"]), Path(r["dest"]),
                        )
                        self.activity_log.record_file_move(
                            Path(r["source"]), Path(r["dest"]), action="rename"
                        )
                self.notify(f"Renamed {len(result)} files", timeout=3)
                self.run_worker(self._scan_library(), thread=False)

        self.push_screen(
            RenameScreen(
                tracks=tracks,
                default_pattern=self.config.rename_pattern,
            ),
            callback=on_result,
        )


    def action_add_to_playlist(self) -> None:
        track = self._highlighted_track
        if not track:
            self.notify("No track selected", timeout=2)
            return

        def on_result(result):
            if not result:
                return

            # Re-index playlists for both adds and removes
            self.library.index_playlists(self.config.playlist_dir)
            self._notify_track_changed(track)

            try:
                sidebar = self.query_one("#playlist-sidebar", PlaylistSidebar)
                sidebar.refresh_all()
            except Exception:
                pass

        self.push_screen(
            PlaylistScreen(
                tracks=[track],
                save_dir=self.config.playlist_dir,
            ),
            callback=on_result,
        )

    # --- Remove from playlist ---

    def action_remove_from_playlist(self) -> None:
        track = self._highlighted_track
        if not track:
            self.notify("No track selected", timeout=2)
            return

        pl = self._current_playlist
        if not pl or not pl.path:
            self.notify("Not viewing a playlist", timeout=2)
            return

        # Find and remove the track from the playlist
        removed = False
        for i, t in enumerate(pl.tracks):
            if t.path == track.path:
                pl.tracks.pop(i)
                removed = True
                break

        if not removed:
            self.notify("Track not in playlist", timeout=2)
            return

        # Save the updated playlist to disk
        pl.save_m3u(pl.path)

        # Re-index so track.playlists reflects the removal
        self.library.index_playlists(self.config.playlist_dir)
        self._notify_track_changed(track)

        # Remove from the table view
        try:
            table = self.query_one("#track-table", TrackTable)
            table.remove_track(track)
            # Update highlighted track to whatever the cursor landed on
            new_track = table.get_track_at_cursor()
            self._highlighted_track = new_track
        except Exception:
            pass

        self.sub_title = f"{pl.name} ({len(pl.tracks)} tracks)"
        self.notify(
            f"Removed '{track.display_title}' from {pl.name}",
            timeout=3,
        )

    # --- Delete playlist ---

    def action_delete_playlist(self) -> None:
        pl = self._current_playlist
        if not pl or not pl.path:
            self.notify("Not viewing a playlist", timeout=2)
            return

        name = pl.name
        try:
            pl.path.unlink()
        except Exception as e:
            self.notify(f"Delete failed: {e}", timeout=5)
            return

        self._set_playlist_context(None)

        # Re-index playlists to remove stale references
        self.library.index_playlists(self.config.playlist_dir)

        # Refresh sidebar
        try:
            sidebar = self.query_one("#playlist-sidebar", PlaylistSidebar)
            sidebar.refresh_all()
        except Exception:
            pass

        # Reload full library in the table
        try:
            table = self.query_one("#track-table", TrackTable)
            table.load_tracks(self.library.tracks)
        except Exception:
            pass

        self.sub_title = f"{len(self.library.tracks)} tracks"
        self.notify(f"Deleted playlist: {name}", timeout=3)

    # --- Trash ---

    def action_trash_track(self) -> None:
        track = self._highlighted_track
        if not track:
            self.notify("No track selected", timeout=2)
            return
        self._do_trash_track(track)

    def _do_trash_track(self, track: Track) -> None:
        is_playing = (
            self.player.current_track
            and self.player.current_track.path == track.path
        )
        if is_playing:
            # Release the file handle before moving, then advance
            self.player.backend.unload()
            self.player.next_track()

        entry = self.trash_manager.trash(track.path)
        self.library.remove_track(track)
        self.activity_log.record_trash(track.path, entry.trash_path)

        undo_secs = self.config.trash_undo_seconds
        self.notify(
            f"Trashed: {track.display_title} (Ctrl+Z to undo, {undo_secs}s window)",
            timeout=5,
        )

        try:
            table = self.query_one("#track-table", TrackTable)
            table.remove_track(track)
            # Update highlighted track to whatever the cursor landed on
            new_track = table.get_track_at_cursor()
            self._highlighted_track = new_track
        except Exception:
            pass

        # Refresh directory tree
        try:
            self.query_one("#file-browser").reload()
        except Exception:
            pass

    def action_undo_trash(self) -> None:
        entry = self.trash_manager.undo_last()
        if entry:
            self.activity_log.record_restore(entry.original_path)
            self.notify(f"Restored: {entry.original_path.name}", timeout=3)
            self.run_worker(self._scan_library(), thread=False)
        else:
            self.notify("Nothing to undo", timeout=2)

    # --- Activity log ---

    def action_toggle_activity_log(self) -> None:
        self._activity_log_visible = not self._activity_log_visible
        try:
            log_widget = self.query_one("#activity-log", ActivityLogWidget)
            if self._activity_log_visible:
                log_widget.add_class("visible")
                log_widget.refresh_log()
            else:
                log_widget.remove_class("visible")
        except Exception:
            pass

    # --- Help ---

    def action_show_help(self) -> None:
        self.push_screen(HelpScreen())

    # --- Quit ---

    def action_quit_app(self) -> None:
        if self.activity_log.entries:
            summary = self.activity_log.format_session_summary()
            self.notify(summary, timeout=8)

        self.config.volume = self.player.volume

        self.config.repeat_mode = self.player.repeat_mode.name.lower()
        self.config.save()

        self.user_data.save()
        self.trash_manager.cleanup_expired()
        self.player.stop()
        self.exit()
