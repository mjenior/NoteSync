"""rclone wrapper for pulling .note files from a remote."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class SyncError(Exception):
    """Raised when rclone is unavailable or exits non-zero."""


def check_rclone() -> str:
    rclone = shutil.which("rclone")
    if rclone is None:
        raise SyncError(
            "rclone not found on PATH. Install it (https://rclone.org/install/) "
            "and configure a remote with 'rclone config'."
        )
    return rclone


def build_command(
    remote: str,
    local_dir: Path,
    mode: str = "copy",
    dry_run: bool = False,
    verbose: bool = False,
) -> list:
    if mode not in ("copy", "sync"):
        raise ValueError(f"mode must be 'copy' or 'sync', got {mode!r}")
    cmd = [
        "rclone",
        mode,
        remote,
        str(local_dir),
        "--include",
        "*.note",
    ]
    if dry_run:
        cmd.append("--dry-run")
    cmd.append("-v" if verbose else "--stats-one-line")
    return cmd


def run_sync(
    remote: str,
    local_dir: Path,
    mode: str = "copy",
    dry_run: bool = False,
    verbose: bool = False,
) -> None:
    """Pull .note files from remote into local_dir via rclone."""
    if not remote:
        raise SyncError(
            "No remote configured. Run 'notesync init' or pass --remote "
            "(e.g. gdrive:Supernote/Note)."
        )
    check_rclone()
    local_dir.mkdir(parents=True, exist_ok=True)
    cmd = build_command(remote, local_dir, mode=mode, dry_run=dry_run, verbose=verbose)
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise SyncError(f"rclone exited with code {result.returncode}")
