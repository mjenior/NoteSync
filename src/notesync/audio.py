"""Copy audio recordings from a plugged-in USB device into the local notes dir.

Unlike sync.py (which pulls .note files from a cloud remote via rclone), a USB
device mounts as an ordinary local filesystem, so this is a plain incremental
file copy. Copies preserve mtimes (shutil.copy2) so a re-run skips files that
are already present and up to date.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

logger = logging.getLogger(__name__)


class AudioError(Exception):
    """Raised when the audio source directory is missing or unreadable."""


@dataclass
class AudioResult:
    copied: List[Path] = field(default_factory=list)
    skipped_up_to_date: List[Path] = field(default_factory=list)


def check_source(source_dir: Path) -> None:
    """Verify the USB source directory exists and is readable."""
    if not source_dir.exists():
        raise AudioError(
            f"Audio source directory {source_dir} not found. "
            "Is the USB device plugged in and mounted?"
        )
    if not source_dir.is_dir():
        raise AudioError(f"Audio source {source_dir} is not a directory.")


def find_audio_files(source_dir: Path, exts: Tuple[str, ...]) -> List[Path]:
    """Return audio files under source_dir matching any of the given extensions."""
    wanted = {e.lower() for e in exts}
    return sorted(
        p for p in source_dir.rglob("*") if p.is_file() and p.suffix.lower() in wanted
    )


def copy_audio(
    source_dir: Path,
    dest_dir: Path,
    exts: Tuple[str, ...] = (".mp3", ".wav"),
    dry_run: bool = False,
    verbose: bool = False,
) -> AudioResult:
    """Copy audio files from source_dir (USB) into dest_dir, incrementally.

    A file is skipped when a same-named copy already exists in dest_dir and is
    at least as new as the source. Files are flattened into dest_dir.
    """
    check_source(source_dir)
    result = AudioResult()

    files = find_audio_files(source_dir, exts)
    if not dry_run:
        dest_dir.mkdir(parents=True, exist_ok=True)

    for src in files:
        dest = dest_dir / src.name
        if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
            result.skipped_up_to_date.append(src)
            if verbose:
                logger.debug("up to date, skipping %s", src)
            continue

        if dry_run:
            logger.info("would copy %s -> %s", src, dest)
            result.copied.append(src)
            continue

        shutil.copy2(src, dest)
        logger.info("copied %s -> %s", src, dest)
        result.copied.append(src)

    return result
