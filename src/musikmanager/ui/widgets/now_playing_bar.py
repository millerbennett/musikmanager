"""Now-playing bar — bottom bar showing track info, progress, and controls."""

from __future__ import annotations

from typing import Optional

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Label, Static

from musikmanager.audio.player import Player, RepeatMode
from musikmanager.models.track import Track

RATING_DISPLAY = {0: "", 1: "👍", 2: "👍👍", 3: "👍👍👍"}


class NowPlayingBar(Widget):
    """Bottom bar: track info + progress bar + playback controls."""

    track_text: reactive[str] = reactive("No track loaded")
    time_text: reactive[str] = reactive("0:00 / 0:00")
    progress: reactive[float] = reactive(0.0)
    controls_text: reactive[str] = reactive("[Stopped]")
    volume_text: reactive[str] = reactive("Vol: 80%")

    def compose(self) -> ComposeResult:
        with Horizontal(id="now-playing-info"):
            yield Label(self.track_text, id="now-playing-track")
            yield Label("", id="rating-display")
            yield Label(self.time_text, id="now-playing-time")
        with Horizontal(id="now-playing-controls"):
            yield Static("", id="progress-bar")
            yield Label(self.controls_text, id="now-playing-status")
            yield Label(self.volume_text, id="volume-display")

    def update_from_player(self, player: Player) -> None:
        """Update all display elements from the current player state."""
        track = player.current_track
        if track:
            # Show playlist instead of artist, or just title if no playlist
            if track.playlists:
                self.track_text = f"[{track.playlists[0]}] {track.display_title}"
            else:
                self.track_text = track.display_title
            rating_label = self.query_one("#rating-display", Label)
            rating_label.update(RATING_DISPLAY.get(track.rating, ""))
        else:
            self.track_text = "No track loaded"
            rating_label = self.query_one("#rating-display", Label)
            rating_label.update("")

        # Time
        pos = player.position
        dur = player.duration
        pos_m, pos_s = divmod(int(pos), 60)
        dur_m, dur_s = divmod(int(dur), 60)
        self.time_text = f"{pos_m}:{pos_s:02d} / {dur_m}:{dur_s:02d}"

        # Dynamic full-width audio visualizer
        bar = self.query_one("#progress-bar", Static)
        
        # Get available width (use widget size or estimate)
        try:
            bar_width = bar.size.width - 2  # Account for padding
            if bar_width < 10:
                bar_width = 50
        except Exception:
            bar_width = 50
        
        if dur > 0:
            progress_pos = int(pos / dur * bar_width)
        else:
            progress_pos = 0
        
        import random
        import math
        
        # Wave-based visualizer for more musical feel
        viz_chars = "▁▂▃▄▅▆▇█"
        bars = []
        
        # Use position as seed for consistent wave patterns
        t = pos * 2  # Time factor for wave speed
        
        for i in range(bar_width):
            if i < progress_pos:
                if player.is_playing:
                    # Multiple overlapping waves for rich visualization
                    wave1 = math.sin(i * 0.3 + t) * 0.5 + 0.5
                    wave2 = math.sin(i * 0.7 + t * 1.5) * 0.3 + 0.3
                    wave3 = math.sin(i * 0.1 + t * 0.5) * 0.2 + 0.2
                    
                    # Add randomness for "audio reactivity"
                    noise = random.random() * 0.3
                    
                    # Combine waves (0-1 range) and map to char index (0-7)
                    combined = min(1.0, wave1 + wave2 + wave3 + noise)
                    height = int(combined * 7)
                    height = max(2, min(7, height))  # Clamp to 2-7
                else:
                    # Paused: static medium height
                    height = 4
                bars.append(viz_chars[height])
            elif i == progress_pos:
                # Current position - bright marker
                bars.append("▌")
            else:
                # Unplayed - subtle low bars
                bars.append(viz_chars[0])
        
        bar.update("".join(bars))

        # Status
        if player.is_playing:
            status = "▶"
        elif player.is_paused:
            status = "⏸"
        else:
            status = "⏹"

        repeat_str = {
            RepeatMode.OFF: "",
            RepeatMode.ONE: "🔂",
            RepeatMode.ALL: "🔁",
        }.get(player.repeat_mode, "")

        mute_str = "🔇" if player.is_muted else ""

        parts = [status, repeat_str, mute_str]
        self.controls_text = " ".join(p for p in parts if p)

        # Volume
        vol_pct = int(player.volume * 100)
        self.volume_text = f"Vol: {vol_pct}%"

        # Update labels
        self.query_one("#now-playing-track", Label).update(self.track_text)
        self.query_one("#now-playing-time", Label).update(self.time_text)
        self.query_one("#now-playing-status", Label).update(self.controls_text)
        self.query_one("#volume-display", Label).update(self.volume_text)
