"""Convert an mdBook project into a Shiroa Typst book directory."""

from __future__ import annotations

import json
import posixpath
import re
import shutil
import subprocess
from pathlib import Path

from mdbook2shiroa.config import MdBookConfig, load_mdbook_config
from mdbook2shiroa.summary import parse_summary, slugify_rel_md
from mdbook2shiroa.typst_emit import TypstEmitter, _escape_typst_str, slugify


def find_pandoc() -> str:
    """Locate Pandoc (system PATH or Quarto's bundled Pandoc)."""
    sys_pandoc = shutil.which("pandoc")
    if sys_pandoc:
        return sys_pandoc
    candidates = [
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "x86_64" / "pandoc",
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "pandoc",
        Path("/opt/quarto/bin/tools/x86_64/pandoc"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError("pandoc executable not found in PATH or Quarto installation.")


def md_to_pandoc_json(md_text: str, pandoc_bin: str) -> dict:
    """Convert Markdown text to Pandoc JSON AST."""
    res = subprocess.run(
        [pandoc_bin, "-f", "markdown-smart", "-t", "json"],
        input=md_text,
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(res.stdout)


class MdBookTypstEmitter(TypstEmitter):
    """TypstEmitter with mdBook relative `.md` cross-link resolution and section numbering."""

    def __init__(
        self,
        md_to_typ: dict[str, str],
        current_md_rel: str,
        source_dir: Path | None = None,
        chap_num: int | None = None,
    ) -> None:
        super().__init__(labels={}, default_lang="lean", strip_first_heading=True, source_dir=source_dir)
        self.md_to_typ = md_to_typ
        self.current_md_rel = current_md_rel
        self.chap_num = chap_num
        self._sec_counters = [0, 0]

    def _emit_block(self, block: dict, indent: str = "") -> str:
        if block.get("t") == "Header" and self.chap_num is not None:
            level, attr, inlines = block.get("c")
            if self.strip_first_heading and not self._stripped_first:
                self._stripped_first = True
                return ""
            title_txt = self._emit_inlines(inlines).strip()
            adj_level = max(1, level - 1) if self.strip_first_heading else level
            prefix_num = ""
            if adj_level == 1:
                self._sec_counters[0] += 1
                self._sec_counters[1] = 0
                prefix_num = f"{self.chap_num}.{self._sec_counters[0]}. "
            elif adj_level == 2 and self._sec_counters[0] > 0:
                self._sec_counters[1] += 1
                prefix_num = f"{self.chap_num}.{self._sec_counters[0]}.{self._sec_counters[1]}. "
            eqs = "=" * adj_level
            ident = attr[0] if attr and attr[0] else ""
            lbl = f" <{slugify(ident)}>" if ident else ""
            return f"{indent}{eqs} {prefix_num}{title_txt}{lbl}"
        return super()._emit_block(block, indent=indent)

    def _emit_inline(self, inl: dict) -> str:
        if inl.get("t") == "Link":
            _attr, inner, target = inl.get("c")
            url, _title = target
            label = self._emit_inlines(inner)
            if url.startswith("http://") or url.startswith("https://") or url.startswith("mailto:"):
                return f'#link("{_escape_typst_str(url)}")[{label}]'
            # Resolve relative .md links like ./03_expressions.md or ../main/03_expressions.md#foo
            path_part = url.split("#", 1)[0].strip()
            if path_part.endswith(".md"):
                cur_dir = posixpath.dirname(self.current_md_rel)
                resolved = posixpath.normpath(posixpath.join(cur_dir, path_part)).lstrip("./")
                if resolved in self.md_to_typ:
                    return f'#cross-link("/{self.md_to_typ[resolved]}")[{label}]'
            return label
        return super()._emit_inline(inl)


def _typst_str(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _typst_summary_label(title: str) -> str:
    return re.sub(r"^(\d+)\.\s+", r"\1\\. ", title)


def _copy_templates(output_dir: Path) -> None:
    src_templates = Path(__file__).resolve().parents[2] / "templates"
    if src_templates.is_dir():
        shutil.copytree(src_templates, output_dir / "templates", dirs_exist_ok=True)


def _copy_assets(book_root: Path, src_dir: Path, output_dir: Path) -> None:
    for folder_name in ("assets", "images", "figures", "img"):
        for base in (src_dir, book_root):
            src = base / folder_name
            if src.is_dir():
                shutil.copytree(src, output_dir / folder_name, dirs_exist_ok=True)


def _render_book_typ(
    config: MdBookConfig,
    summary_lines: list[str],
    repository: str | None = None,
) -> str:
    repo = repository or config.repository
    authors_tuple = ", ".join(_typst_str(a) for a in config.authors)
    authors_val = f"({authors_tuple},)" if len(config.authors) == 1 else f"({authors_tuple})"

    lines = [
        '#import "@preview/shiroa:0.4.0": *',
        "",
        "#show: book",
        "",
        "#book-meta(",
        f"  title: {_typst_str(config.title)},",
    ]
    if config.authors:
        lines.append(f"  authors: {authors_val},")
    if repo:
        lines.append(f"  repository: {_typst_str(repo)},")
    lines.append("  summary: [")
    lines.extend(f"    {line}" for line in summary_lines)
    lines.extend([
        "  ],",
        ")",
        "",
        "// re-export page template and helpers",
        '#import "/templates/page.typ": project',
        '#import "/templates/helpers.typ": lean-output, example-file, callout',
        "#let book-page = project",
        "#let cross-link = cross-link",
        "",
    ])
    return "\n".join(lines)


def _write_page(out_file: Path, title: str, body: str, is_chapter: bool = True) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    header = (
        '#import "/book.typ": book-page, cross-link, lean-output, example-file, callout\n'
        f"#show: book-page.with(title: {_typst_str(title)}"
        + (", is-chapter: true" if is_chapter else "")
        + ")\n\n"
    )
    out_file.write_text(header + body.lstrip(), encoding="utf-8")


def convert_mdbook(
    book_root: Path,
    output_dir: Path,
    repository: str | None = None,
) -> None:
    """Convert an mdBook `book_root` (containing `book.toml`) into a Shiroa book."""
    book_root = book_root.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    config = load_mdbook_config(book_root)
    src_dir = book_root / config.src
    summary_md = src_dir / "SUMMARY.md"
    if not summary_md.exists():
        raise FileNotFoundError(f"SUMMARY.md not found in {src_dir}")

    pandoc_bin = find_pandoc()
    items = parse_summary(summary_md)

    md_to_typ: dict[str, str] = {}
    for item in items:
        if item.kind == "chapter" and item.rel_path:
            md_to_typ[item.rel_path] = slugify_rel_md(item.rel_path)

    _copy_templates(output_dir)
    _copy_assets(book_root, src_dir, output_dir)

    summary_lines: list[str] = []
    chap_num = 0
    sub_num = 0
    for item in items:
        if item.kind == "part":
            summary_lines.append(f"= {item.title}")
        elif item.kind == "chapter" and item.rel_path:
            md_file = src_dir / item.rel_path
            if not md_file.is_file():
                continue
            if item.indent == 0:
                chap_num += 1
                sub_num = 0
                num_prefix = f"{chap_num}."
            else:
                sub_num += 1
                num_prefix = f"{chap_num}.{sub_num}."

            display_title = item.title if config.no_section_label else f"{num_prefix} {item.title}"
            typ_rel = md_to_typ[item.rel_path]
            md_raw = md_file.read_text(encoding="utf-8")
            doc = md_to_pandoc_json(md_raw, pandoc_bin)
            body = MdBookTypstEmitter(
                md_to_typ,
                item.rel_path,
                source_dir=src_dir,
                chap_num=None if config.no_section_label else chap_num,
            ).emit_doc(doc)
            _write_page(output_dir / typ_rel, display_title, body, is_chapter=True)
            indent_prefix = "  " if item.indent > 0 else ""
            summary_lines.append(f'{indent_prefix}- #chapter("{typ_rel}")[{_typst_summary_label(display_title)}]')

    book_typ = _render_book_typ(config, summary_lines, repository=repository)
    (output_dir / "book.typ").write_text(book_typ, encoding="utf-8")
