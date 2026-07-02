from pathlib import Path

import pytest

from notesync.config import Config, ConfigError, load_config, write_config


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Keep the process environment from leaking NOTESYNC_* vars into tests."""
    for key in list(__import__("os").environ):
        if key.startswith("NOTESYNC_"):
            monkeypatch.delenv(key)


def test_load_missing_file_returns_defaults(tmp_path):
    cfg = load_config(tmp_path / "nope.env")
    assert isinstance(cfg, Config)
    assert cfg.sync.remote == ""
    assert cfg.sync.mode == "copy"
    assert cfg.convert.output_dir is None
    assert cfg.convert.policy == "strict"
    assert cfg.audio.source_dir is None
    assert cfg.audio.exts == (".mp3", ".wav")


def test_load_audio_settings(tmp_path):
    path = tmp_path / ".env"
    path.write_text(
        "NOTESYNC_AUDIO_SOURCE_DIR=~/usb/EXPORT\n"
        "NOTESYNC_AUDIO_EXTS=mp3, .WAV ,m4a\n"
    )
    cfg = load_config(path)
    assert cfg.audio.source_dir == Path("~/usb/EXPORT").expanduser()
    # extensions are normalized to lowercase, dot-prefixed
    assert cfg.audio.exts == (".mp3", ".wav", ".m4a")


def test_empty_audio_exts_raises(tmp_path):
    path = tmp_path / ".env"
    path.write_text("NOTESYNC_AUDIO_EXTS=,\n")
    with pytest.raises(ConfigError):
        load_config(path)


def test_write_config_with_audio_source(tmp_path):
    path = tmp_path / ".env"
    write_config("gdrive:Note", "~/notes", audio_source_dir="/media/x/EXPORT", path=path)
    cfg = load_config(path)
    assert cfg.audio.source_dir == Path("/media/x/EXPORT")


def test_load_full_env_file(tmp_path):
    path = tmp_path / ".env"
    path.write_text(
        "NOTESYNC_REMOTE=gdrive:Supernote/Note\n"
        "NOTESYNC_LOCAL_DIR=/data/notes\n"
        "NOTESYNC_SYNC_MODE=sync\n"
        "NOTESYNC_OUTPUT_DIR=/data/txt\n"
        "NOTESYNC_POLICY=loose\n"
    )
    cfg = load_config(path)
    assert cfg.sync.remote == "gdrive:Supernote/Note"
    assert cfg.sync.local_dir == Path("/data/notes")
    assert cfg.sync.mode == "sync"
    assert cfg.convert.output_dir == Path("/data/txt")
    assert cfg.convert.policy == "loose"


def test_tilde_expansion(tmp_path):
    path = tmp_path / ".env"
    path.write_text("NOTESYNC_LOCAL_DIR=~/notes\n")
    cfg = load_config(path)
    assert "~" not in str(cfg.sync.local_dir)


def test_environment_overrides_env_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("NOTESYNC_REMOTE=file:remote\n")
    monkeypatch.setenv("NOTESYNC_REMOTE", "env:remote")
    cfg = load_config(path)
    assert cfg.sync.remote == "env:remote"


def test_environment_alone_without_file(tmp_path, monkeypatch):
    monkeypatch.setenv("NOTESYNC_REMOTE", "env:remote")
    cfg = load_config(tmp_path / "nope.env")
    assert cfg.sync.remote == "env:remote"


def test_invalid_mode_raises(tmp_path):
    path = tmp_path / ".env"
    path.write_text("NOTESYNC_SYNC_MODE=mirror\n")
    with pytest.raises(ConfigError):
        load_config(path)


def test_invalid_policy_raises(tmp_path):
    path = tmp_path / ".env"
    path.write_text("NOTESYNC_POLICY=fuzzy\n")
    with pytest.raises(ConfigError):
        load_config(path)


def test_write_config_roundtrip(tmp_path):
    path = tmp_path / "sub" / ".env"
    write_config("gdrive:Note", "~/notes", "~/txt", path=path)
    cfg = load_config(path)
    assert cfg.sync.remote == "gdrive:Note"
    assert cfg.convert.output_dir == Path("~/txt").expanduser()


def test_write_config_without_output_dir(tmp_path):
    path = tmp_path / ".env"
    write_config("gdrive:Note", "~/notes", path=path)
    cfg = load_config(path)
    assert cfg.convert.output_dir is None
