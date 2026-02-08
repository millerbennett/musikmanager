"""Activity log widget — diff-style change summary panel."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import RichLog

from musikmanager.models.activity import ActivityLog


class ActivityLogWidget(Widget):
    """Scrollable activity feed showing recent operations in diff style."""

    def __init__(self, activity_log: ActivityLog, **kwargs) -> None:
        super().__init__(**kwargs)
        self._log = activity_log
        self._last_count = 0

    def compose(self) -> ComposeResult:
        yield RichLog(highlight=True, markup=True, id="activity-richlog")

    def refresh_log(self) -> None:
        """Add any new entries since last refresh."""
        richlog = self.query_one("#activity-richlog", RichLog)

        new_entries = self._log.entries[self._last_count:]
        for entry in new_entries:
            diff_text = entry.format_diff()
            richlog.write(diff_text)
            richlog.write("")  # blank line between entries

        self._last_count = len(self._log.entries)

    def write_session_summary(self) -> None:
        """Write the session summary to the log."""
        richlog = self.query_one("#activity-richlog", RichLog)
        richlog.write("")
        richlog.write(self._log.format_session_summary())
