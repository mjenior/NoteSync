"""Convert Supernote .note files to .txt using supernotelib.

Extracts the real-time recognition text layer. Notes created without
real-time recognition have no text and are skipped with a warning.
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
    skipped_no_text: List[Path] = field(default_factory=list)
    failed: List[Path] = field(default_factory=list)


def find_note_files(local_dir: Path) -> List[Path]:
    return sorted(local_dir.rglob("*.note"))


def output_path_for(note_path: Path, local_dir: Path, output_dir: Optional[Path]) -> Path:
    """Map a .note path to its .txt path, preserving subdirectory structure."""
    if output_dir is None:
        return note_path.with_suffix(".txt")
    return (output_dir / note_path.relative_to(local_dir)).with_suffix(".txt")


def extract_text(note_path: Path, policy: str, page_separator: str) -> Optional[str]:
    """Return the recognition text of a notebook, or None if it has none."""
    # Imported lazily so the sync-only path works without supernotelib
    # and tests can substitute a fake module.
    import supernotelib
    from supernotelib.converter import TextConverter

    notebook = supernotelib.load_notebook(str(note_path), policy=policy)
    converter = TextConverter(notebook)
    pages = []
    for page_number in range(notebook.get_total_pages()):
        try:
            text = converter.convert(page_number)
        except Exception:
            text = None
        if text:
            pages.append((page_number + 1, text.strip()))

    if not pages:
        return None
    return "".join(
        (page_separator.format(page=page) if i > 0 else f"--- page {page} ---\n\n") + text
        for i, (page, text) in enumerate(pages)
    ) + "\n"


def convert_all(
    local_dir: Path,
    output_dir: Optional[Path] = None,
    policy: str = "strict",
    page_separator: str = "\n\n--- page {page} ---\n\n",
    force: bool = False,
    dry_run: bool = False,
) -> ConvertResult:
    """Convert every .note under local_dir, incrementally unless force is set."""
    result = ConvertResult()
    for note_path in find_note_files(local_dir):
        txt_path = output_path_for(note_path, local_dir, output_dir)

        if (
            not force
            and txt_path.exists()
            and txt_path.stat().st_mtime >= note_path.stat().st_mtime
        ):
            result.skipped_up_to_date.append(note_path)
            continue

        if dry_run:
            logger.info("would convert %s -> %s", note_path, txt_path)
            result.converted.append(note_path)
            continue

        try:
            text = extract_text(note_path, policy=policy, page_separator=page_separator)
        except Exception as e:
            logger.warning("failed to read %s: %s", note_path, e)
            result.failed.append(note_path)
            continue

        if text is None:
            logger.warning(
                "no recognition text in %s (was it created with real-time recognition?)",
                note_path,
            )
            result.skipped_no_text.append(note_path)
            continue

        txt_path.parent.mkdir(parents=True, exist_ok=True)
        txt_path.write_text(text, encoding="utf-8")
        logger.info("converted %s -> %s", note_path, txt_path)
        result.converted.append(note_path)

    return result
