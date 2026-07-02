import os
from pathlib import Path
from unittest import mock

from notesync.convert import convert_all, find_note_files, output_path_for


def make_note(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fake note data")
    return path


def test_find_note_files_recursive(tmp_path):
    a = make_note(tmp_path / "a.note")
    b = make_note(tmp_path / "sub" / "b.note")
    (tmp_path / "other.pdf").write_bytes(b"x")
    assert find_note_files(tmp_path) == [a, b]


def test_output_path_alongside():
    assert output_path_for(Path("/d/sub/a.note"), Path("/d"), None) == Path("/d/sub/a.txt")


def test_output_path_separate_dir_preserves_structure():
    out = output_path_for(Path("/d/sub/a.note"), Path("/d"), Path("/out"))
    assert out == Path("/out/sub/a.txt")


def test_convert_all_writes_text(tmp_path):
    make_note(tmp_path / "a.note")
    with mock.patch("notesync.convert.extract_text", return_value="hello\n"):
        result = convert_all(tmp_path)
    assert result.converted == [tmp_path / "a.note"]
    assert (tmp_path / "a.txt").read_text() == "hello\n"


def test_convert_all_skips_up_to_date(tmp_path):
    note = make_note(tmp_path / "a.note")
    txt = tmp_path / "a.txt"
    txt.write_text("old")
    os.utime(txt, (note.stat().st_mtime + 10, note.stat().st_mtime + 10))
    with mock.patch("notesync.convert.extract_text") as extract:
        result = convert_all(tmp_path)
    extract.assert_not_called()
    assert result.skipped_up_to_date == [note]


def test_convert_all_force_reconverts(tmp_path):
    note = make_note(tmp_path / "a.note")
    txt = tmp_path / "a.txt"
    txt.write_text("old")
    os.utime(txt, (note.stat().st_mtime + 10, note.stat().st_mtime + 10))
    with mock.patch("notesync.convert.extract_text", return_value="new\n"):
        result = convert_all(tmp_path, force=True)
    assert result.converted == [note]
    assert txt.read_text() == "new\n"


def test_convert_all_handles_no_text(tmp_path):
    note = make_note(tmp_path / "a.note")
    with mock.patch("notesync.convert.extract_text", return_value=None):
        result = convert_all(tmp_path)
    assert result.skipped_no_text == [note]
    assert not (tmp_path / "a.txt").exists()


def test_convert_all_isolates_failures(tmp_path):
    make_note(tmp_path / "a.note")
    make_note(tmp_path / "b.note")

    def extract(path, **kwargs):
        if path.name == "a.note":
            raise ValueError("corrupt")
        return "ok\n"

    with mock.patch("notesync.convert.extract_text", side_effect=extract):
        result = convert_all(tmp_path)
    assert result.failed == [tmp_path / "a.note"]
    assert result.converted == [tmp_path / "b.note"]
    assert (tmp_path / "b.txt").read_text() == "ok\n"


def test_convert_all_dry_run_writes_nothing(tmp_path):
    make_note(tmp_path / "a.note")
    with mock.patch("notesync.convert.extract_text") as extract:
        result = convert_all(tmp_path, dry_run=True)
    extract.assert_not_called()
    assert result.converted == [tmp_path / "a.note"]
    assert not (tmp_path / "a.txt").exists()


def test_convert_all_separate_output_dir(tmp_path):
    make_note(tmp_path / "notes" / "sub" / "a.note")
    out = tmp_path / "txt"
    with mock.patch("notesync.convert.extract_text", return_value="hi\n"):
        convert_all(tmp_path / "notes", output_dir=out)
    assert (out / "sub" / "a.txt").read_text() == "hi\n"
