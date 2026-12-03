import unittest

from tests.support import RepoCase

MANUAL = "=== PAGE 17 ===\nHet   Hoogte staat\nop het bord\n\n=== PAGE 18 ===\nBanden vervangen\n"


class EvidenceTests(RepoCase):
    def setUp(self):
        super().setUp()
        (self.manual_dir / "work").mkdir(parents=True)
        (self.manual_dir / "evidence").mkdir()
        (self.manual_dir / "work" / "manual.txt").write_text(MANUAL, encoding="utf-8")
        (self.content / "guides" / "01-departure.md").write_text(
            "# T\n## S\n- First item {p. 17}\n  Tires (p. 18).\n", encoding="utf-8")
        (self.content / "guides" / "02-arrival.md").write_text("# A\n## S\n- x\n", encoding="utf-8")

    def evidence(self, rows: str) -> None:
        (self.manual_dir / "evidence" / "departure.tsv").write_text(rows, encoding="utf-8")

    def test_pass_and_no_evidence_file(self):
        self.evidence("- First item {p. 17}\t17\thoogte  STAAT op\nTires (p. 18).\t18\tbanden vervangen\n")
        code, out = self.cli("refs", "--show")
        self.assertEqual(code, 0)
        self.assertIn("ok   p17", out)
        self.assertIn("references: 2, rows: 2, problems: 0", out)
        self.assertIn("arrival:\nno evidence file", out)

    def test_problems(self):
        self.evidence("- First item {p. 17}\t17\tnot there\nno such line\t18\tbanden\n")
        code, out = self.cli("refs")
        self.assertEqual(code, 1)
        self.assertIn("MISS p17", out)
        self.assertIn("ROW 2: no such line", out)
        self.assertIn("NOROW p18", out)
        self.assertIn("problems: 3", out)

    def test_draft_outside_the_repo(self):
        draft = self.repo / "draft.md"
        rows = self.repo / "draft.tsv"
        draft.write_text("# D\n## S\n- Line {p. 18}\n", encoding="utf-8")
        rows.write_text("- Line {p. 18}\t18\tbanden vervangen\n", encoding="utf-8")
        code, out = self.cli("refs", "--draft", str(draft), str(rows))
        self.assertEqual(code, 0)
        self.assertIn("references: 1, rows: 1, problems: 0", out)
        draft.write_text("# D\n@kind poster\n", encoding="utf-8")
        code, _ = self.cli("refs", "--draft", str(draft), str(rows))
        self.assertEqual(code, 1)

    def test_sync_drops_and_adds(self):
        self.evidence("- First item {p. 17}\t17\thoogte staat\n- Gone line {p. 18}\t18\tbanden\n")
        extra = self.repo / "add.txt"
        extra.write_text("Tires || 18 || banden vervangen\n", encoding="utf-8")
        code, out = self.cli("refs", "--sync", str(extra))
        self.assertEqual(code, 0)
        self.assertIn("departure: kept 1, added 1, dropped 1", out)
        rows = (self.manual_dir / "evidence" / "departure.tsv").read_text(encoding="utf-8")
        self.assertEqual(rows, "- First item {p. 17}\t17\thoogte staat\nTires (p. 18).\t18\tbanden vervangen\n")
        self.assertFalse((self.manual_dir / "evidence" / "arrival.tsv").exists())

    def test_sync_reports_an_addition_without_a_line(self):
        self.evidence("- First item {p. 17}\t17\thoogte staat\nTires (p. 18).\t18\tbanden vervangen\n")
        extra = self.repo / "add.txt"
        extra.write_text("Nothing like this || 18 || banden\n", encoding="utf-8")
        code, out = self.cli("refs", "--sync", str(extra))
        self.assertEqual(code, 1)
        self.assertIn("no line for: p18 Nothing like this", out)
        extra.write_text("only two || parts\n", encoding="utf-8")
        self.assertEqual(self.cli("refs", "--sync", str(extra))[0], 1)

    def test_sync_without_additions_only_drops(self):
        self.evidence("- First item {p. 17}\t17\thoogte staat\nTires (p. 18).\t18\tbanden vervangen\nold\t18\tbanden\n")
        code, out = self.cli("refs", "--sync")
        self.assertEqual(code, 0)
        self.assertIn("departure: kept 2, added 0, dropped 1", out)

    def test_bad_row(self):
        self.evidence("only one cell\n")
        code, out = self.cli("refs")
        self.assertEqual(code, 1)
        self.assertIn("expected 3 cells", out)
