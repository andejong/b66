import hashlib
import json
from pathlib import Path
from unittest import mock

from b66 import evidence, resources
from tests.support import RepoCase, add_resource


class ValidationTests(RepoCase):
    def load(self, entries) -> list[dict]:
        (self.content / "resources.json").write_text(json.dumps(entries), encoding="utf-8")
        return resources.load(self.content)

    def entry(self, **extra) -> dict:
        return {"id": "a", "title": "A", "about": "x", "file": "a.pdf", "source": "a.pdf"} | extra

    def test_no_file_means_no_documents(self):
        self.assertEqual(resources.load(self.content), [])

    def test_valid(self):
        entries = [self.entry(cite="", offset=2, offline=True), self.entry(id="b", file="b.pdf", cite="gegevens")]
        self.assertEqual(self.load(entries), entries)

    def test_rejects(self):
        cases = {
            "bad id": self.entry(id="A_1"),
            "bad file": self.entry(file="a.txt"),
            "unknown key": self.entry(extra=1),
            "missing key": {"id": "a"},
            "bad cite": self.entry(cite="Ab"),
            "bad offset": self.entry(offset=-1),
            "bool offset": self.entry(offset=True),
            "bad offline": self.entry(offline="yes"),
            "empty title": self.entry(title=""),
        }
        for name, entry in cases.items():
            with self.assertRaises(SystemExit, msg=name) as caught:
                self.load([entry])
            self.assertTrue(str(caught.exception.code).startswith("resources.json: "), name)

    def test_rejects_duplicates(self):
        other = self.entry(id="b", file="b.pdf")
        for clash in ({"id": "a"}, {"file": "a.pdf"}, {"cite": ""}):
            with self.assertRaises(SystemExit, msg=str(clash)):
                self.load([self.entry(cite=""), other | clash | ({"cite": ""} if "cite" in clash else {})])


class CopyTests(RepoCase):
    def test_copies_then_leaves_an_unchanged_copy_alone(self):
        add_resource(self)
        code, out = self.cli("resources")
        self.assertEqual(code, 0)
        self.assertIn("1 of 1 documents copied", out)
        target = self.app / "resources" / "data.pdf"
        self.assertEqual(target.read_bytes(), b"%PDF data")
        code, out = self.cli("resources")
        self.assertIn("0 of 1 documents copied", out)
        (self.manual_dir / "data source.pdf").write_bytes(b"%PDF newer")
        self.assertIn("1 of 1", self.cli("resources")[1])
        self.assertEqual(target.read_bytes(), b"%PDF newer")

    def test_missing_source(self):
        add_resource(self)
        (self.manual_dir / "data source.pdf").unlink()
        code, _ = self.cli("resources")
        self.assertEqual(code, 1)


class PagesAndIndexTests(RepoCase):
    def setUp(self):
        super().setUp()
        entries = [
            {"id": "manual", "title": "M", "about": "x", "file": "m.pdf", "source": "m.pdf", "cite": "", "offset": 2},
            {"id": "data", "title": "D", "about": "x", "file": "d.pdf", "source": "d.pdf", "cite": "gegevens"},
            {"id": "plain", "title": "P", "about": "x", "file": "p.pdf", "source": "p.pdf"},
        ]
        (self.content / "resources.json").write_text(json.dumps(entries), encoding="utf-8")
        self.manual_dir.mkdir()
        for name in ("m", "d", "p"):
            (self.manual_dir / f"{name}.pdf").write_bytes(b"%PDF")
        guide = "# T\n## S\n- A {p. 3} {gegevens p. 12}\n- B (gegevens p. 13) en op p. 5, zie (p. 7)\n- C {bogus p. 9}\n"
        (self.content / "guides" / "01-departure.md").write_text(guide, encoding="utf-8")
        self.entries = resources.load(self.content)

    def test_referenced_pages(self):
        self.assertEqual(evidence.referenced_pages(self.entries),
                         {"manual": {3, 5, 7, 9}, "data": {12, 13}})

    def test_pages_render_skip_and_delete(self):
        calls = []

        def render(pdf, number, target):
            calls.append((pdf.name, number, target.relative_to(self.app).as_posix()))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"jpg")

        stale = self.app / "resources" / "pages" / "data" / "99.jpg"
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"old")
        kept = self.app / "resources" / "pages" / "manual" / "3.jpg"
        kept.parent.mkdir(parents=True)
        kept.write_bytes(b"kept")
        with mock.patch.object(resources, "render_page", render):
            code, out = self.cli("resources", "--pages")
        self.assertEqual(code, 0)
        self.assertIn("5 rendered, 1 removed", out)
        self.assertEqual(sorted(calls), [
            ("d.pdf", 12, "resources/pages/data/12.jpg"), ("d.pdf", 13, "resources/pages/data/13.jpg"),
            ("m.pdf", 7, "resources/pages/manual/5.jpg"), ("m.pdf", 9, "resources/pages/manual/7.jpg"),
            ("m.pdf", 11, "resources/pages/manual/9.jpg")])
        self.assertFalse(stale.exists())
        self.assertEqual(kept.read_bytes(), b"kept")
        self.assertFalse((self.app / "resources" / "pages" / "plain").exists())

    def test_xpdf_pdftoppm_is_refused(self):
        result = mock.Mock(stdout="", stderr="pdftoppm version 4.05 [www.xpdfreader.com]")
        with mock.patch.object(resources.shutil, "which", return_value="pdftoppm"), \
                mock.patch.object(resources.subprocess, "run", return_value=result):
            with self.assertRaises(SystemExit) as caught:
                resources.render_page(Path("a.pdf"), 1, self.app / "1.jpg")
        self.assertIn("PowerShell", caught.exception.code)

    def test_index_writes_a_hashed_file_and_deletes_the_old_one(self):
        work = self.manual_dir / "work"
        work.mkdir()
        (work / "manual.txt").write_text("=== PAGE 1 ===\nHet   water\nstaat\n\n=== PAGE 2 ===\n\n", encoding="utf-8")
        folder = self.app / "resources" / "text"
        folder.mkdir(parents=True)
        (folder / "manual-0123456789.json").write_text("[]", encoding="utf-8")
        (folder / "manual-x-0123456789.json").write_text("[]", encoding="utf-8")
        self.assertEqual(self.cli("resources", "--index")[0], 0)
        data = b'[[1,"Het water staat"]]'
        name = f"manual-{hashlib.sha1(data).hexdigest()[:10]}.json"
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted([name, "manual-x-0123456789.json"]))
        self.assertEqual((folder / name).read_bytes(), data)
        self.assertEqual(resources.bundle_data(self.entries)[0]["text"], f"resources/text/{name}")

    def test_extract_covers_every_document(self):
        with mock.patch.object(resources.manual, "extract") as extract:
            self.cli("resources", "--extract")
        self.assertEqual([c.args[0].name for c in extract.call_args_list], ["m.pdf", "d.pdf", "p.pdf"])
