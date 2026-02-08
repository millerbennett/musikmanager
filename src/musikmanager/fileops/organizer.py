"""Tag-based file organization — plan and execute file moves."""

from __future__ import annotations

from pathlib import Path

from musikmanager.fileops.utils import safe_move, sanitize_filename
from musikmanager.models.track import Track


def plan_organize(
    tracks: list[Track],
    target_root: Path,
    pattern: str = "{artist}/{album}/{track_number:02d} - {title}",
) -> list[tuple[Path, Path]]:
    """Plan file moves based on tag metadata.

    Returns list of (source, destination) pairs. Does NOT move any files.
    """
    moves: list[tuple[Path, Path]] = []

    for track in tracks:
        try:
            new_relative = track.format_filename(pattern)
        except (KeyError, ValueError):
            continue

        # Sanitize each path component
        parts = new_relative.split("/")
        parts = [sanitize_filename(p) for p in parts]
        new_relative = "/".join(parts)

        dest = target_root / (new_relative + track.extension)

        if dest.resolve() != track.path.resolve():
            moves.append((track.path, dest))

    return moves


def execute_organize(
    moves: list[tuple[Path, Path]],
    dry_run: bool = False,
) -> list[dict[str, str]]:
    """Execute planned file moves.

    Args:
        moves: List of (source, destination) pairs from plan_organize.
        dry_run: If True, don't actually move files — just return the plan.

    Returns:
        List of result dicts with "source", "dest", and "status" keys.
    """
    results: list[dict[str, str]] = []

    for src, dest in moves:
        if dry_run:
            results.append({
                "source": str(src),
                "dest": str(dest),
                "status": "planned",
            })
            continue

        try:
            actual_dest = safe_move(src, dest)
            results.append({
                "source": str(src),
                "dest": str(actual_dest),
                "status": "moved",
            })
        except Exception as e:
            results.append({
                "source": str(src),
                "dest": str(dest),
                "status": f"error: {e}",
            })

    return results
