import os

import pytest

from notesync.audio import AudioError, copy_audio, find_audio_files


def _write(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_check_source_missing(tmp_path):
    with pytest.raises(AudioError, match="not found"):
        copy_audio(tmp_path / "nope", tmp_path / "dest")


def test_check_source_not_a_directory(tmp_path):
    src = _write(tmp_path / "file")
    with pytest.raises(AudioError, match="not a directory"):
        copy_audio(src, tmp_path / "dest")


def test_find_audio_files_filters_by_extension(tmp_path):
    _write(tmp_path / "a.mp3")
    _write(tmp_path / "b.WAV")
    _write(tmp_path / "c.note")
    _write(tmp_path / "sub" / "d.mp3")
    found = find_audio_files(tmp_path, (".mp3", ".wav"))
    names = {p.name for p in found}
    assert names == {"a.mp3", "b.WAV", "d.mp3"}


def test_copy_audio_copies_matching_files(tmp_path):
    src = tmp_path / "usb"
    dest = tmp_path / "notes"
    _write(src / "rec1.mp3", b"one")
    _write(src / "rec2.wav", b"two")
    _write(src / "skip.txt", b"no")

    result = copy_audio(src, dest)

    assert len(result.copied) == 2
    assert (dest / "rec1.mp3").read_bytes() == b"one"
    assert (dest / "rec2.wav").read_bytes() == b"two"
    assert not (dest / "skip.txt").exists()


def test_copy_audio_is_incremental(tmp_path):
    src = tmp_path / "usb"
    dest = tmp_path / "notes"
    _write(src / "rec.mp3", b"one")

    first = copy_audio(src, dest)
    assert len(first.copied) == 1

    second = copy_audio(src, dest)
    assert len(second.copied) == 0
    assert len(second.skipped_up_to_date) == 1


def test_copy_audio_recopies_when_source_newer(tmp_path):
    src = tmp_path / "usb"
    dest = tmp_path / "notes"
    _write(src / "rec.mp3", b"one")
    copy_audio(src, dest)

    # Make the source strictly newer than the copied file.
    newer = os.stat(dest / "rec.mp3").st_mtime + 10
    os.utime(src / "rec.mp3", (newer, newer))

    result = copy_audio(src, dest)
    assert len(result.copied) == 1


def test_copy_audio_dry_run_writes_nothing(tmp_path):
    src = tmp_path / "usb"
    dest = tmp_path / "notes"
    _write(src / "rec.mp3", b"one")

    result = copy_audio(src, dest, dry_run=True)
    assert len(result.copied) == 1
    assert not dest.exists()


def test_copy_audio_custom_extensions(tmp_path):
    src = tmp_path / "usb"
    dest = tmp_path / "notes"
    _write(src / "rec.m4a", b"one")
    _write(src / "rec.mp3", b"two")

    result = copy_audio(src, dest, exts=(".m4a",))
    assert len(result.copied) == 1
    assert (dest / "rec.m4a").exists()
    assert not (dest / "rec.mp3").exists()
