# musikmanager

A terminal-based music manager with integrated playback, metadata editing, file organization, and playlist management — all from your terminal.

Built to quickly sort through and curate AI-generated audio output from [ComfyUI](https://github.com/comfyanonymous/ComfyUI) — listen, rate, tag, and organize tracks without leaving the terminal.

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Version](https://img.shields.io/badge/version-0.1.0-orange)

![musikmanager screenshot](assets/screenshot.png)

## Features

- **Audio Playback** — Play MP3, FLAC, OGG, M4A, WAV, OPUS, AIFF, and WMA files with queue management, shuffle, and repeat modes
- **File Browser** — Navigate your music library with an interactive directory tree
- **Metadata Editing** — Read and write tags (title, artist, album, genre, etc.) powered by mutagen
- **Ratings & Tags** — Rate tracks (1–3) and apply custom tags like "chill", "workout", "90s"
- **Smart Playlists** — Auto-generated playlists: recently added, top rated, untagged, needs attention, and more
- **M3U Playlists** — Create, edit, and manage standard M3U playlist files
- **Bulk Organize** — Reorganize files into folders using tag-based patterns (e.g. `{artist}/{album}/{title}`)
- **Bulk Rename** — Rename files using patterns or regex
- **Search & Filter** — Full-text search across title, artist, album, genre, filename, and user tags
- **Trash & Undo** — Soft-delete files with time-limited undo support
- **File Watcher** — Automatically detects new music files added to your library
- **Activity Log** — Track all file operations, tag edits, and session activity

## Installation

Requires **Python 3.10** or newer.

```bash
# Clone the repository
git clone https://github.com/yourusername/musikmanager.git
cd musikmanager

# Install
pip install .

# Or install in editable/development mode
pip install -e ".[dev]"
```

## Usage

```bash
# Launch with your default music directory
musik

# Point to a specific music directory
musik --path /path/to/your/music

# Open directly into a playlist
musik --playlist ~/playlists/favorites.m3u
```

You can also run it as a Python module:

```bash
python -m musikmanager
```

## Keyboard Shortcuts

### Playback

| Key | Action |
|-----|--------|
| `Space` | Play / Pause |
| `N` | Next track |
| `P` | Previous track |
| `+` / `-` | Volume up / down |
| `M` | Mute |
| `R` | Cycle repeat (Off / One / All) |
| `Left` / `Right` | Skip backward / forward 15s |

### Library & Metadata

| Key | Action |
|-----|--------|
| `/` | Search |
| `E` | Open tag editor |
| `I` | Toggle metadata panel |
| `S` | Cycle rating (0 → 1 → 2 → 3) |
| `1` `2` `3` | Set rating directly |
| `0` | Clear rating |

### File Operations

| Key | Action |
|-----|--------|
| `O` | Organize selected tracks |
| `F2` | Bulk rename screen |
| `X` | Trash selected track |
| `Ctrl+Z` | Undo trash |

### Playlists

| Key | Action |
|-----|--------|
| `A` | Add to playlist |
| `D` | Remove from playlist |

### General

| Key | Action |
|-----|--------|
| `Ctrl+L` | Toggle activity log |
| `?` / `F1` | Help |
| `Q` | Quit |

## Configuration

Configuration is stored at:

- **Windows:** `%APPDATA%\musikmanager\config.json`
- **Linux / macOS:** `~/.config/musikmanager/config.json`

Example configuration:

```json
{
  "music_dir": "/home/user/Music",
  "playlist_dir": "~/.config/musikmanager/playlists",
  "trash_dir": "~/.local/share/musikmanager/trash",
  "volume": 0.8,
  "shuffle": false,
  "repeat_mode": "off",
  "organize_pattern": "{artist}/{album}/{track_number:02d} - {title}",
  "rename_pattern": "{track_number:02d} - {title}",
  "trash_undo_seconds": 300
}
```

### Pattern Variables

File organization and rename patterns support these variables:

| Variable | Description |
|----------|-------------|
| `{title}` | Track title |
| `{artist}` | Artist |
| `{album}` | Album |
| `{album_artist}` | Album artist |
| `{genre}` | Genre |
| `{track_number}` | Track number (supports formatting, e.g. `{track_number:02d}`) |
| `{disc_number}` | Disc number |
| `{year}` | Year |

## Smart Playlists

These are generated dynamically based on your library activity:

| Playlist | Description |
|----------|-------------|
| Today | Tracks played or tagged today |
| This Week | Activity in the last 7 days |
| Recently Added | Added in the last 7 days |
| Recently Played | Played in the last 24 hours |
| Top Rated | All 3-star tracks |
| Liked | Tracks rated 2 or higher |
| Untagged | Missing artist or title metadata |
| Needs Attention | Played but not yet rated or tagged |

## Supported Formats

MP3, FLAC, OGG, M4A, AIFF, WAV, WMA, OPUS

## Tech Stack

| Component | Technology |
|-----------|-----------|
| UI | [Textual](https://github.com/Textualize/textual) |
| Audio | [pygame-ce](https://pyga.me/) |
| Metadata | [mutagen](https://mutagen.readthedocs.io/) |
| CLI | [Click](https://click.palletsprojects.com/) |
| File Watching | [watchdog](https://github.com/gorakhargosh/watchdog) |

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check src/

# Format
ruff format src/
```

## License

MIT
