"""Configuration loading and initialization for notesync.

Settings come from NOTESYNC_* variables, resolved in precedence order:
process environment > .env file > defaults. The .env file is looked up
in the current directory first, then ~/.config/notesync/.env
(or $XDG_CONFIG_HOME/notesync/.env). CLI flags override everything.

Recognized variables:
    NOTESYNC_REMOTE            rclone remote:path, e.g. gdrive:Supernote/Note
    NOTESYNC_LOCAL_DIR         local directory for .note files
    NOTESYNC_SYNC_MODE         "copy" (default, non-destructive) or "sync"
    NOTESYNC_OUTPUT_DIR        directory for .png output (unset: alongside notes)
    NOTESYNC_POLICY            supernotelib parsing policy: "strict" or "loose"
    NOTESYNC_AUDIO_SOURCE_DIR  directory on a plugged-in USB device to copy audio from
    NOTESYNC_AUDIO_EXTS        comma-separated audio extensions (default: .mp3,.wav)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, Tuple

from dotenv import dotenv_values


class ConfigError(Exception):
    """Raised when configuration values are invalid."""


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME", "~/.config")
    return Path(base).expanduser() / "notesync" / ".env"


def find_env_file() -> Optional[Path]:
    """Return the .env file to use: ./.env if present, else the user config file."""
    local = Path(".env")
    if local.is_file():
        return local
    user = config_path()
    if user.is_file():
        return user
    return None


@dataclass
class SyncConfig:
    remote: str = ""
    local_dir: Path = Path("~/Supernote/notes").expanduser()
    # "copy" never deletes local files; "sync" mirrors remote deletions.
    mode: str = "copy"


@dataclass
class ConvertConfig:
    output_dir: Optional[Path] = None  # None: write .png next to each .note
    policy: str = "strict"


@dataclass
class AudioConfig:
    # Directory on a plugged-in USB device to copy audio recordings from.
    # None disables audio copying. Files are copied into SyncConfig.local_dir.
    source_dir: Optional[Path] = None
    exts: Tuple[str, ...] = (".mp3", ".wav")


@dataclass
class Config:
    sync: SyncConfig = field(default_factory=SyncConfig)
    convert: ConvertConfig = field(default_factory=ConvertConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)


def _parse_exts(raw: str) -> Tuple[str, ...]:
    """Normalize a comma-separated extension list to lowercase, dot-prefixed."""
    exts = []
    for part in raw.split(","):
        ext = part.strip().lower()
        if not ext:
            continue
        if not ext.startswith("."):
            ext = "." + ext
        exts.append(ext)
    return tuple(exts)


def _merged_values(path: Optional[Path]) -> Dict[str, str]:
    """Merge .env file values with the process environment (environment wins)."""
    values: Dict[str, str] = {}
    if path is not None and path.is_file():
        values.update({k: v for k, v in dotenv_values(path).items() if v is not None})
    for key, value in os.environ.items():
        if key.startswith("NOTESYNC_"):
            values[key] = value
    return values


def load_config(path: Optional[Path] = None) -> Config:
    """Build config from the .env file and NOTESYNC_* environment variables."""
    path = path if path is not None else find_env_file()
    values = _merged_values(path)
    cfg = Config()

    if values.get("NOTESYNC_REMOTE"):
        cfg.sync.remote = values["NOTESYNC_REMOTE"]
    if values.get("NOTESYNC_LOCAL_DIR"):
        cfg.sync.local_dir = Path(values["NOTESYNC_LOCAL_DIR"]).expanduser()
    if values.get("NOTESYNC_SYNC_MODE"):
        mode = values["NOTESYNC_SYNC_MODE"]
        if mode not in ("copy", "sync"):
            raise ConfigError(f"NOTESYNC_SYNC_MODE must be 'copy' or 'sync', got {mode!r}")
        cfg.sync.mode = mode
    if values.get("NOTESYNC_OUTPUT_DIR"):
        cfg.convert.output_dir = Path(values["NOTESYNC_OUTPUT_DIR"]).expanduser()
    if values.get("NOTESYNC_POLICY"):
        policy = values["NOTESYNC_POLICY"]
        if policy not in ("strict", "loose"):
            raise ConfigError(f"NOTESYNC_POLICY must be 'strict' or 'loose', got {policy!r}")
        cfg.convert.policy = policy
    if values.get("NOTESYNC_AUDIO_SOURCE_DIR"):
        cfg.audio.source_dir = Path(values["NOTESYNC_AUDIO_SOURCE_DIR"]).expanduser()
    if values.get("NOTESYNC_AUDIO_EXTS"):
        exts = _parse_exts(values["NOTESYNC_AUDIO_EXTS"])
        if not exts:
            raise ConfigError("NOTESYNC_AUDIO_EXTS must list at least one extension")
        cfg.audio.exts = exts

    return cfg


def write_config(
    remote: str,
    local_dir: str,
    output_dir: str = "",
    mode: str = "copy",
    audio_source_dir: str = "",
    path: Optional[Path] = None,
) -> Path:
    """Write a .env config file, creating parent directories as needed."""
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "# notesync configuration",
        f"NOTESYNC_REMOTE={remote}",
        f"NOTESYNC_LOCAL_DIR={local_dir}",
        f"NOTESYNC_SYNC_MODE={mode}",
    ]
    if output_dir:
        lines.append(f"NOTESYNC_OUTPUT_DIR={output_dir}")
    else:
        lines.append("# NOTESYNC_OUTPUT_DIR=~/Supernote/png  # default: alongside .note files")
    lines.append("NOTESYNC_POLICY=strict")
    if audio_source_dir:
        lines.append(f"NOTESYNC_AUDIO_SOURCE_DIR={audio_source_dir}")
    else:
        lines.append(
            "# NOTESYNC_AUDIO_SOURCE_DIR=/media/you/SUPERNOTE/EXPORT  "
            "# USB directory to copy audio from"
        )
    lines.append("# NOTESYNC_AUDIO_EXTS=.mp3,.wav")
    lines.append("")

    path.write_text("\n".join(lines))
    return path
