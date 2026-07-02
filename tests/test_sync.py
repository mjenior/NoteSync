from pathlib import Path
from unittest import mock

import pytest

from notesync.sync import SyncError, build_command, run_sync


def test_build_command_copy():
    cmd = build_command("gdrive:Note", Path("/data/notes"))
    assert cmd[:4] == ["rclone", "copy", "gdrive:Note", "/data/notes"]
    assert "--include" in cmd
    assert cmd[cmd.index("--include") + 1] == "*.note"
    assert "--dry-run" not in cmd


def test_build_command_sync_dry_run_verbose():
    cmd = build_command("r:p", Path("/d"), mode="sync", dry_run=True, verbose=True)
    assert cmd[1] == "sync"
    assert "--dry-run" in cmd
    assert "-v" in cmd


def test_build_command_rejects_bad_mode():
    with pytest.raises(ValueError):
        build_command("r:p", Path("/d"), mode="mirror")


def test_run_sync_requires_remote(tmp_path):
    with pytest.raises(SyncError, match="No remote configured"):
        run_sync("", tmp_path)


def test_run_sync_requires_rclone(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(SyncError, match="rclone not found"):
        run_sync("r:p", tmp_path)


def test_run_sync_invokes_rclone(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/rclone")
    completed = mock.Mock(returncode=0)
    with mock.patch("subprocess.run", return_value=completed) as run:
        run_sync("r:p", tmp_path / "notes")
    cmd = run.call_args[0][0]
    assert cmd[0] == "rclone"
    assert (tmp_path / "notes").is_dir()


def test_run_sync_raises_on_nonzero_exit(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/rclone")
    completed = mock.Mock(returncode=3)
    with mock.patch("subprocess.run", return_value=completed):
        with pytest.raises(SyncError, match="exited with code 3"):
            run_sync("r:p", tmp_path)
