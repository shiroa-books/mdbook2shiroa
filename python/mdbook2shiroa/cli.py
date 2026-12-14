"""CLI entrypoint for mdbook2shiroa."""

from __future__ import annotations

import argparse
from pathlib import Path

from mdbook2shiroa.converter import convert_mdbook


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mdbook2shiroa",
        description="Convert an mdBook project into a Shiroa Typst book.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_conv = sub.add_parser("convert", help="Convert an mdBook root directory (containing book.toml)")
    p_conv.add_argument("book_root", type=Path, help="Path to mdBook root directory")
    p_conv.add_argument("-o", "--output", type=Path, required=True, help="Output Shiroa book directory")
    p_conv.add_argument("--repo", type=str, default=None, help="Override repository URL for book-meta")

    args = parser.parse_args(argv)
    if args.command == "convert":
        convert_mdbook(args.book_root, args.output, repository=args.repo)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
