"""Bulk rename engine — pattern-based and regex-based renaming."""

from __future__ import annotations

import re
from pathlib import Path

from musikmanager.fileops.utils import resolve_conflict, sanitize_filename
from musikmanager.models.track import Track


def plan_rename(
    tracks: list[Track],
    pattern: str = "{track_number:02d} - {title}",
) -> list[tuple[Path, Path]]:
    """Plan renames using tag metadata patterns.

    Returns list of (old_path, new_path) pairs.
    """
    renames: list[tuple[Path, Path]] = []

    for track in tracks:
        try:
            new_stem = track.format_filename(pattern)
        except (KeyError, ValueError):
            continue

        new_stem = sanitize_filename(new_stem)
        new_path = track.path.parent / (new_stem + track.extension)

        if new_path != track.path:
            renames.append((track.path, new_path))

    return renames


def plan_regex_rename(
    tracks: list[Track],
    find: str,
    replace: str,
) -> list[tuple[Path, Path]]:
    """Plan renames using regex find/replace on filenames.

    Returns list of (old_path, new_path) pairs.
    """
    try:
        pattern = re.compile(find)
    except re.error:
        return []

    renames: list[tuple[Path, Path]] = []

    for track in tracks:
        old_name = track.path.stem
        new_name = pattern.sub(replace, old_name)

        if new_name != old_name:
            new_name = sanitize_filename(new_name)
            new_path = track.path.parent / (new_name + track.extension)
            renames.append((track.path, new_path))

    return renames


def execute_renames(
    renames: list[tuple[Path, Path]],
    dry_run: bool = False,
) -> list[dict[str, str]]:
    """Execute planned renames.

    Returns list of result dicts with "source", "dest", and "status" keys.
    """
    results: list[dict[str, str]] = []

    for old_path, new_path in renames:
        if dry_run:
            results.append({
                "source": str(old_path),
                "dest": str(new_path),
                "status": "planned",
            })
            continue

        try:
            actual_dest = resolve_conflict(new_path)
            old_path.rename(actual_dest)
            results.append({
                "source": str(old_path),
                "dest": str(actual_dest),
                "status": "renamed",
            })
        except Exception as e:
            results.append({
                "source": str(old_path),
                "dest": str(new_path),
                "status": f"error: {e}",
            })

    return results
