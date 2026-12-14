"""Parse mdBook `book.toml` metadata using Python's built-in `tomllib`."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class MdBookConfig:
    title: str
    authors: list[str] = field(default_factory=list)
    src: str = "src"
    repository: str | None = None
    language: str = "en"
    no_section_label: bool = False


def load_mdbook_config(book_root: Path) -> MdBookConfig:
    """Load `book.toml` from `book_root`."""
    toml_path = book_root / "book.toml"
    if not toml_path.exists():
        raise FileNotFoundError(f"book.toml not found in {book_root}")

    data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    book_sec = data.get("book", {})
    html_sec = data.get("output", {}).get("html", {})

    title = book_sec.get("title") or book_root.name
    raw_authors = book_sec.get("authors") or []
    authors: list[str] = []
    for a in raw_authors:
        if isinstance(a, str):
            # Some mdBooks put comma-separated names inside a single string
            authors.extend(p.strip() for p in a.split(",") if p.strip())

    src = book_sec.get("src", "src")
    repository = html_sec.get("git-repository-url")
    language = book_sec.get("language", "en")
    no_section_label = bool(html_sec.get("no-section-label", False))

    return MdBookConfig(
        title=title,
        authors=authors,
        src=src,
        repository=repository,
        language=language,
        no_section_label=no_section_label,
    )
