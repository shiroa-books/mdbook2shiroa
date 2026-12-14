# mdbook2shiroa

Convert **mdBook** (`book.toml` + `SUMMARY.md` + `*.md`) projects into **Shiroa** Typst books (`book.typ` + `templates/` + `chapters/*.typ`).

## Usage

```bash
PYTHONPATH=convertor/mdbook2shiroa/python python3 -m mdbook2shiroa.cli convert <mdbook-root-dir> -o <output-dir> [--repo <url>]
```
