"""Parse mdBook `SUMMARY.md` into parts and chapters."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_PART_RE = re.compile(r"^#\s+(.+?)\s*$")
_CHAPTER_RE = re.compile(r"^(\s*)[-*+]\s+\[([^\]]+)\]\(([^)]*)\)\s*$")


@dataclass(frozen=True)
class SummaryItem:
    kind: str  # "part" or "chapter"
    title: str
    rel_path: str | None = None  # relative to src_dir, e.g. "main/01_intro.md"
    indent: int = 0


def slugify_rel_md(rel_path: str) -> str:
    """Convert a relative `.md` path like `main/01_intro.md` into `chapters/main/01-intro.typ`."""
    p = Path(rel_path)
    parts = [re.sub(r"[^a-z0-9-]+", "-", part.lower().replace("_", "-")).strip("-") or "sec" for part in p.with_suffix("").parts]
    return "chapters/" + "/".join(parts) + ".typ"


def _clean_title(raw: str) -> str:
    return raw.replace("`", "").strip()


def parse_summary(summary_md: Path) -> list[SummaryItem]:
    """Parse `SUMMARY.md` into ordered `SummaryItem`s."""
    text = _COMMENT_RE.sub("", summary_md.read_text(encoding="utf-8"))
    items: list[SummaryItem] = []
    seen_any = False

    for line in text.splitlines():
        if not line.strip():
            continue

        m_part = _PART_RE.match(line)
        if m_part:
            heading = _clean_title(m_part.group(1))
            if not seen_any and heading.lower() in ("summary", "目录"):
                seen_any = True
                continue
            seen_any = True
            items.append(SummaryItem(kind="part", title=heading))
            continue

        m_chap = _CHAPTER_RE.match(line)
        if m_chap:
            seen_any = True
            indent = len(m_chap.group(1))
            title = _clean_title(m_chap.group(2))
            href = m_chap.group(3).strip()
            if not href:
                continue
            norm_rel = Path(href).as_posix().lstrip("./")
            items.append(SummaryItem(kind="chapter", title=title, rel_path=norm_rel, indent=indent))

    return items
