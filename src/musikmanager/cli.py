"""CLI entry point for musikmanager."""

from pathlib import Path

import click


@click.command()
@click.option(
    "--path", "-p",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=".",
    help="Starting directory to browse.",
)
@click.option(
    "--playlist",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
    help="Open directly into a .m3u playlist file.",
)
@click.version_option(package_name="musikmanager")
def main(path: Path, playlist: Path | None) -> None:
    """musikmanager - A kick-ass terminal music file manager."""
    from musikmanager.app import MusikManagerApp

    app = MusikManagerApp(music_path=path.resolve(), playlist_path=playlist)
    app.run()
