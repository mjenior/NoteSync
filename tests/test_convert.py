import os
from pathlib import Path
from unittest import mock

from notesync.convert import convert_all, find_note_files, output_dir_for, page_image_path


def make_note(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fake note data")
    return path


class FakeImage:
    """Stand-in for a PIL image that records where it was saved."""

    def __init__(self, saved):
        self._saved = saved

    def save(self, path, format=None):
        self._saved.append((str(path), format))
        Path(path).write_bytes(b"\x89PNG")


def fake_pages(n, saved):
    return [FakeImage(saved) for _ in range(n)]


def test_find_note_files_recursive(tmp_path):
    a = make_note(tmp_path / "a.note")
    b = make_note(tmp_path / "sub" / "b.note")
    (tmp_path / "other.pdf").write_bytes(b"x")
    assert find_note_files(tmp_path) == [a, b]


def test_output_dir_alongside():
    assert output_dir_for(Path("/d/sub/a.note"), Path("/d"), None) == Path("/d/sub")


def test_output_dir_separate_preserves_structure():
    assert output_dir_for(Path("/d/sub/a.note"), Path("/d"), Path("/out")) == Path("/out/sub")


def test_page_image_path_numbering():
    assert page_image_path(Path("/d/a.note"), Path("/d"), None, 1) == Path("/d/a-01.png")
    assert page_image_path(Path("/d/a.note"), Path("/d"), Path("/out"), 12) == Path(
        "/out/a-12.png"
    )


def test_convert_all_writes_one_png_per_page(tmp_path):
    make_note(tmp_path / "a.note")
    saved = []
    with mock.patch("notesync.convert.render_pages", return_value=fake_pages(2, saved)):
        result = convert_all(tmp_path)
    assert result.converted == [tmp_path / "a.note"]
    assert (tmp_path / "a-01.png").exists()
    assert (tmp_path / "a-02.png").exists()
    assert [fmt for _, fmt in saved] == ["PNG", "PNG"]


def test_convert_all_skips_up_to_date(tmp_path):
    note = make_note(tmp_path / "a.note")
    png = tmp_path / "a-01.png"
    png.write_bytes(b"old")
    os.utime(png, (note.stat().st_mtime + 10, note.stat().st_mtime + 10))
    with mock.patch("notesync.convert.render_pages") as render:
        result = convert_all(tmp_path)
    render.assert_not_called()
    assert result.skipped_up_to_date == [note]


def test_convert_all_force_reconverts(tmp_path):
    note = make_note(tmp_path / "a.note")
    png = tmp_path / "a-01.png"
    png.write_bytes(b"old")
    os.utime(png, (note.stat().st_mtime + 10, note.stat().st_mtime + 10))
    saved = []
    with mock.patch("notesync.convert.render_pages", return_value=fake_pages(1, saved)):
        result = convert_all(tmp_path, force=True)
    assert result.converted == [note]
    assert png.read_bytes() == b"\x89PNG"


def test_convert_all_isolates_failures(tmp_path):
    make_note(tmp_path / "a.note")
    make_note(tmp_path / "b.note")
    saved = []

    def render(path, **kwargs):
        if path.name == "a.note":
            raise ValueError("corrupt")
        return fake_pages(1, saved)

    with mock.patch("notesync.convert.render_pages", side_effect=render):
        result = convert_all(tmp_path)
    assert result.failed == [tmp_path / "a.note"]
    assert result.converted == [tmp_path / "b.note"]
    assert (tmp_path / "b-01.png").exists()


def test_convert_all_dry_run_writes_nothing(tmp_path):
    make_note(tmp_path / "a.note")
    with mock.patch("notesync.convert.render_pages") as render:
        result = convert_all(tmp_path, dry_run=True)
    render.assert_not_called()
    assert result.converted == [tmp_path / "a.note"]
    assert not (tmp_path / "a-01.png").exists()


def test_convert_all_separate_output_dir(tmp_path):
    make_note(tmp_path / "notes" / "sub" / "a.note")
    out = tmp_path / "png"
    saved = []
    with mock.patch("notesync.convert.render_pages", return_value=fake_pages(1, saved)):
        convert_all(tmp_path / "notes", output_dir=out)
    assert (out / "sub" / "a-01.png").exists()
