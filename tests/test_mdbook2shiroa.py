"""Unit tests for mdbook2shiroa."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from mdbook2shiroa.converter import convert_mdbook


class TestMdBook2Shiroa(unittest.TestCase):
    def test_end_to_end_mdbook_to_shiroa(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "md"
            (src / "main").mkdir(parents=True)
            (root / "book.toml").write_text(
                '[book]\ntitle = "Sample MdBook"\nauthors = ["Alice", "Bob"]\nsrc = "md"\n',
                encoding="utf-8",
            )
            (src / "SUMMARY.md").write_text(
                "# Summary\n\n# Main\n\n- [Intro](./main/01_intro.md)\n- [Expr](./main/02_expr.md)\n",
                encoding="utf-8",
            )
            (src / "main" / "01_intro.md").write_text(
                "# Intro\n\nSee [Expr](./02_expr.md).\n\n## Sub\n\n```lean\n#check Nat\n```\n",
                encoding="utf-8",
            )
            (src / "main" / "02_expr.md").write_text(
                "# Expr\n\nMath: $a \\le b$.\n",
                encoding="utf-8",
            )

            out_dir = root / "out"
            convert_mdbook(root, out_dir, repository="https://example.com/mdbook")

            book_txt = (out_dir / "book.typ").read_text(encoding="utf-8")
            self.assertIn('title: "Sample MdBook"', book_txt)
            self.assertIn("= Main", book_txt)
            self.assertIn('- #chapter("chapters/main/01-intro.typ")[1\\. Intro]', book_txt)
            self.assertIn('- #chapter("chapters/main/02-expr.typ")[2\\. Expr]', book_txt)

            intro_txt = (out_dir / "chapters" / "main" / "01-intro.typ").read_text(encoding="utf-8")
            self.assertIn('#cross-link("/chapters/main/02-expr.typ")[Expr]', intro_txt)
            self.assertIn("= 1.1. Sub", intro_txt)
            self.assertIn("```lean\n#check Nat\n```", intro_txt)


if __name__ == "__main__":
    unittest.main()
