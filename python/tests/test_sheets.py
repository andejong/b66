import unittest

from b66 import guides, sheets
from tests.support import GUIDE, META, RepoCase


class RenderTests(unittest.TestCase):
    def test_named_field_renders_like_blank(self):
        self.assertEqual(sheets.inline("{=x:4}"), sheets.blank(4))
        self.assertEqual(sheets.inline("{~x:4}"), sheets.blank(4))
        self.assertEqual(sheets.inline("a {=name} b"), f"a {sheets.blank(6)} b")
        self.assertEqual(sheets.inline("______"), sheets.blank(6))
        self.assertEqual(sheets.inline("{calc =a - ~b + 75} kg"), f"{sheets.blank(6)} kg")

    def test_document(self):
        page = sheets.render_document(META, [guides.parse(GUIDE, "departure")])
        self.assertIn("checklist 1 van 1", page)
        self.assertIn("indien aanwezig", page)
        self.assertIn("--fs:10pt", page)
        self.assertEqual(page.count('class="num"'), 1)

    def test_largest_font_is_the_last_that_fits(self):
        self.assertEqual(sheets.largest_font(lambda font: font <= 9.3), 9.3)
        self.assertIsNone(sheets.largest_font(lambda font: False))


class HtmlCommandTests(RepoCase):
    def test_html_only_skips_other_kinds(self):
        (self.content / "guides" / "02-notes.md").write_text("# Notes\n@kind reference\n## S\n- x\n", encoding="utf-8")
        code, out = self.cli("pdf", "--html-only")
        self.assertEqual(code, 0)
        page = (self.repo / "out" / "checklists.html").read_text(encoding="utf-8")
        self.assertIn("Departure", page)
        self.assertNotIn("Notes", page)
