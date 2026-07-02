"""notesync command-line interface."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer

from . import audio as audio_module
from . import config as config_module
from . import convert as convert_module
from . import sync as sync_module

app = typer.Typer(
    help="Sync Supernote .note files via rclone and render their pages to .png images.",
    no_args_is_help=True,
)


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(message)s",
    )


def _load_config() -> config_module.Config:
    try:
        return config_module.load_config()
    except config_module.ConfigError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)


def _resolve(
    cfg: config_module.Config,
    remote: Optional[str],
    local_dir: Optional[Path],
    output_dir: Optional[Path],
    audio_source_dir: Optional[Path] = None,
) -> config_module.Config:
    if remote is not None:
        cfg.sync.remote = remote
    if local_dir is not None:
        cfg.sync.local_dir = local_dir.expanduser()
    if output_dir is not None:
        cfg.convert.output_dir = output_dir.expanduser()
    if audio_source_dir is not None:
        cfg.audio.source_dir = audio_source_dir.expanduser()
    return cfg


def _do_sync(cfg: config_module.Config, dry_run: bool, verbose: bool) -> None:
    try:
        sync_module.run_sync(
            cfg.sync.remote,
            cfg.sync.local_dir,
            mode=cfg.sync.mode,
            dry_run=dry_run,
            verbose=verbose,
        )
    except sync_module.SyncError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)


def _do_audio(cfg: config_module.Config, dry_run: bool, verbose: bool) -> None:
    try:
        result = audio_module.copy_audio(
            cfg.audio.source_dir,
            cfg.sync.local_dir,
            exts=cfg.audio.exts,
            dry_run=dry_run,
            verbose=verbose,
        )
    except audio_module.AudioError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    verb = "would copy" if dry_run else "copied"
    typer.echo(
        f"audio {verb}: {len(result.copied)}, up to date: {len(result.skipped_up_to_date)}"
    )


def _do_convert(
    cfg: config_module.Config, force: bool, dry_run: bool
) -> convert_module.ConvertResult:
    if not cfg.sync.local_dir.exists():
        typer.secho(
            f"Local directory {cfg.sync.local_dir} does not exist. Run 'notesync sync' first.",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(code=1)
    result = convert_module.convert_all(
        cfg.sync.local_dir,
        output_dir=cfg.convert.output_dir,
        policy=cfg.convert.policy,
        force=force,
        dry_run=dry_run,
    )
    verb = "would convert" if dry_run else "converted"
    typer.echo(
        f"{verb}: {len(result.converted)}, up to date: {len(result.skipped_up_to_date)}, "
        f"failed: {len(result.failed)}"
    )
    return result


@app.command()
def init(
    remote: Optional[str] = typer.Option(None, help="rclone remote:path, e.g. gdrive:Supernote/Note"),
    local_dir: Optional[str] = typer.Option(None, help="Local directory for .note files"),
    output_dir: Optional[str] = typer.Option(None, help="Directory for .png output (blank: alongside notes)"),
    audio_source_dir: Optional[str] = typer.Option(
        None, help="USB directory to copy audio from (blank: disabled)"
    ),
) -> None:
    """Create the notesync .env config file interactively."""
    path = config_module.config_path()
    if path.exists() and not typer.confirm(f"{path} already exists. Overwrite?"):
        raise typer.Exit()

    if remote is None:
        typer.echo("Configured rclone remotes:")
        try:
            sync_module.check_rclone()
            import subprocess

            subprocess.run(["rclone", "listremotes"])
        except sync_module.SyncError as e:
            typer.secho(f"  ({e})", fg=typer.colors.YELLOW)
        remote = typer.prompt("Remote path (e.g. gdrive:Supernote/Note)")
    if local_dir is None:
        local_dir = typer.prompt("Local notes directory", default="~/Supernote/notes")
    if output_dir is None:
        output_dir = typer.prompt(
            "Output directory for .png files (blank: alongside notes)", default=""
        )
    if audio_source_dir is None:
        audio_source_dir = typer.prompt(
            "Audio source directory on USB device (blank: disabled)", default=""
        )

    written = config_module.write_config(
        remote, local_dir, output_dir, audio_source_dir=audio_source_dir
    )
    typer.secho(f"Wrote {written}", fg=typer.colors.GREEN)


@app.command()
def sync(
    remote: Optional[str] = typer.Option(None, help="Override configured remote:path"),
    local_dir: Optional[Path] = typer.Option(None, help="Override configured local directory"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what rclone would transfer"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Pull .note files from the remote via rclone."""
    _setup_logging(verbose)
    cfg = _resolve(_load_config(), remote, local_dir, None)
    _do_sync(cfg, dry_run, verbose)


@app.command()
def convert(
    local_dir: Optional[Path] = typer.Option(None, help="Override configured local directory"),
    output_dir: Optional[Path] = typer.Option(None, help="Override configured output directory"),
    force: bool = typer.Option(False, "--force", help="Reconvert even if .png images are up to date"),
    dry_run: bool = typer.Option(False, "--dry-run", help="List files that would be converted"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Convert local .note files to .png images, one per page."""
    _setup_logging(verbose)
    cfg = _resolve(_load_config(), None, local_dir, output_dir)
    result = _do_convert(cfg, force, dry_run)
    if result.failed:
        raise typer.Exit(code=1)


@app.command()
def audio(
    source_dir: Optional[Path] = typer.Option(
        None, help="Override audio source directory on the USB device"
    ),
    local_dir: Optional[Path] = typer.Option(None, help="Override configured local directory"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be copied"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Copy audio recordings from a plugged-in USB device into the local notes directory."""
    _setup_logging(verbose)
    cfg = _resolve(_load_config(), None, local_dir, None, source_dir)
    if cfg.audio.source_dir is None:
        typer.secho(
            "No audio source directory configured. Set NOTESYNC_AUDIO_SOURCE_DIR "
            "or pass --source-dir.",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(code=1)
    _do_audio(cfg, dry_run, verbose)


@app.command()
def run(
    remote: Optional[str] = typer.Option(None, help="Override configured remote:path"),
    local_dir: Optional[Path] = typer.Option(None, help="Override configured local directory"),
    output_dir: Optional[Path] = typer.Option(None, help="Override configured output directory"),
    force: bool = typer.Option(False, "--force", help="Reconvert even if .png images are up to date"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview sync and conversion"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Sync (and optionally copy USB audio) then convert: the full pipeline."""
    _setup_logging(verbose)
    cfg = _resolve(_load_config(), remote, local_dir, output_dir)
    _do_sync(cfg, dry_run, verbose)
    if cfg.audio.source_dir is not None:
        _do_audio(cfg, dry_run, verbose)
    result = _do_convert(cfg, force, dry_run)
    if result.failed:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
