"""Convert Supernote .note files to .png images using supernotelib.

Renders each notebook page to a PNG. Unlike text extraction, this works
for every note regardless of whether it was created with real-time
recognition, since it rasterizes the handwriting itself.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ConvertResult:
    converted: List[Path] = field(default_factory=list)
    skipped_up_to_date: List[Path] = field(default_factory=list)
    failed: List[Path] = field(default_factory=list)


def find_note_files(local_dir: Path) -> List[Path]:
    return sorted(local_dir.rglob("*.note"))


def output_dir_for(note_path: Path, local_dir: Path, output_dir: Optional[Path]) -> Path:
    """Return the directory that a note's page images are written into.

    When output_dir is None, images go alongside the .note file. Otherwise
    they mirror the note's subdirectory structure under output_dir.
    """
    if output_dir is None:
        return note_path.parent
    return (output_dir / note_path.relative_to(local_dir)).parent


def page_image_path(
    note_path: Path, local_dir: Path, output_dir: Optional[Path], page: int
) -> Path:
    """Map a .note path and 1-based page number to its .png path."""
    directory = output_dir_for(note_path, local_dir, output_dir)
    return directory / f"{note_path.stem}-{page:02d}.png"


def render_pages(note_path: Path, policy: str) -> List["object"]:
    """Render every page of a notebook to a list of PIL images."""
    # Imported lazily so the sync-only path works without supernotelib
    # and tests can substitute a fake module.
    import supernotelib
    from supernotelib.converter import ImageConverter

    notebook = supernotelib.load_notebook(str(note_path), policy=policy)
    converter = ImageConverter(notebook)
    return [converter.convert(page_number) for page_number in range(notebook.get_total_pages())]


def convert_all(
    local_dir: Path,
    output_dir: Optional[Path] = None,
    policy: str = "strict",
    force: bool = False,
    dry_run: bool = False,
) -> ConvertResult:
    """Convert every .note under local_dir to page images, incrementally unless force is set."""
    result = ConvertResult()
    for note_path in find_note_files(local_dir):
        first_page = page_image_path(note_path, local_dir, output_dir, 1)

        if (
            not force
            and first_page.exists()
            and first_page.stat().st_mtime >= note_path.stat().st_mtime
        ):
            result.skipped_up_to_date.append(note_path)
            continue

        if dry_run:
            logger.info("would convert %s -> %s", note_path, first_page.parent)
            result.converted.append(note_path)
            continue

        try:
            images = render_pages(note_path, policy=policy)
        except Exception as e:
            logger.warning("failed to read %s: %s", note_path, e)
            result.failed.append(note_path)
            continue

        first_page.parent.mkdir(parents=True, exist_ok=True)
        for page_number, image in enumerate(images, start=1):
            png_path = page_image_path(note_path, local_dir, output_dir, page_number)
            image.save(str(png_path), format="PNG")
        logger.info("converted %s -> %d page(s)", note_path, len(images))
        result.converted.append(note_path)

    return result
