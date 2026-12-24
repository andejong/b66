import contextlib
import hashlib
import io
import json
import unittest

from b66 import bundle, guides, resources
from tests.support import GUIDE, META, RepoCase, add_resource

SW = 'const VERSION = "old";\nconst FILES = [];\nself.keep = "me";\n'


class ShapeTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(bundle.bundle_text(META, [guides.parse(GUIDE, "departure")]))

    def test_key_order(self):
        self.assertEqual(list(self.data), ["vehicle", "source", "version", "changes", "resources", "hash", "guides"])
        guide = self.data["guides"][0]
        self.assertEqual(list(guide), ["id", "kind", "title", "lead", "next", "sections"])
        section = guide["sections"][0]
        self.assertEqual(list(section), ["id", "title", "number", "info", "wide", "notes", "items"])
        self.assertEqual(list(section["items"][0]), ["id", "tick", "text", "detail", "refs", "optional", "at", "find"])
        self.assertEqual(list(section["notes"][0]), ["text", "refs"])

    def test_values(self):
        guide = self.data["guides"][0]
        self.assertEqual(guide["next"], "arrival")
        self.assertEqual(guide["sections"][1]["number"], None)
        self.assertEqual(guide["sections"][0]["items"][0]["refs"], [{"cite": "", "pages": [17, 18]}])

    def test_hash_and_format(self):
        text = bundle.bundle_text(META, [guides.parse(GUIDE, "departure")])
        self.assertTrue(text.endswith("}\n"))
        self.assertIn('\n "vehicle": "Van"', text)
        body = {k: self.data[k] for k in ("vehicle", "source", "version", "changes", "resources", "guides")}
        canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.assertEqual(self.data["hash"], hashlib.sha1(canonical.encode()).hexdigest()[:10])


class StampTests(unittest.TestCase):
    def test_only_two_lines_change(self):
        files = {"b.txt": b"2", "a.txt": b"1", "sw.js": b"ignored", "content/guides.json": b"{}"}
        out = bundle.stamp_text(SW, files)
        old, new = SW.splitlines(), out.splitlines()
        self.assertEqual(new[2], old[2])
        digest = hashlib.sha1()
        for name in ("a.txt", "b.txt", "content/guides.json"):
            digest.update(name.encode() + files[name])
        self.assertEqual(new[0], f'const VERSION = "{digest.hexdigest()[:10]}";')
        self.assertEqual(new[1], 'const FILES = ["./", "a.txt", "b.txt", "content/guides.json"];')


class BuildTests(RepoCase):
    def test_build_then_check(self):
        (self.app / "index.html").write_text("<p>x</p>", encoding="utf-8")
        (self.app / "sw.js").write_bytes(SW.replace("\n", "\r\n").encode())
        code, out = self.cli("build")
        self.assertEqual(code, 0)
        self.assertIn("departure: 2 tick lines", out)
        self.assertTrue((self.app / "content" / "guides.json").is_file())
        sw = (self.app / "sw.js").read_bytes()
        self.assertNotIn(b"\r", sw)
        self.assertIn(b'self.keep = "me";', sw)
        self.assertEqual(self.cli("build", "--check")[0], 0)

    def test_check_writes_nothing_and_fails(self):
        (self.app / "sw.js").write_text(SW, encoding="utf-8", newline="\n")
        code, out = self.cli("build", "--check")
        self.assertEqual(code, 1)
        self.assertIn("out of date", out)
        self.assertFalse((self.app / "content").exists())
        self.assertEqual((self.app / "sw.js").read_text(encoding="utf-8"), SW)

    def test_check_detects_changed_app_file(self):
        (self.app / "sw.js").write_text(SW, encoding="utf-8", newline="\n")
        self.cli("build")
        (self.app / "app.js").write_text("changed", encoding="utf-8")
        self.assertEqual(self.cli("build", "--check")[0], 1)

    def test_documents_stay_out_of_the_stamp(self):
        (self.app / "sw.js").write_text(SW, encoding="utf-8", newline="\n")
        add_resource(self)
        self.assertEqual(self.cli("resources")[0], 0)
        self.assertEqual(self.cli("build")[0], 0)
        self.assertEqual((self.app / "resources" / "data.pdf").read_bytes(), b"%PDF data")
        self.assertEqual(self.cli("build", "--check")[0], 0)
        self.assertNotIn("data.pdf", (self.app / "sw.js").read_text(encoding="utf-8"))
        data = json.loads((self.app / "content" / "guides.json").read_text(encoding="utf-8"))
        self.assertEqual(data["resources"], [{"id": "data", "title": "Data", "about": "About", "file": "resources/data.pdf",
                                              "size": 9, "cite": "gegevens", "offset": 0, "offline": False,
                                              "pages": [], "text": None}])

    def test_pages_and_text_keys(self):
        add_resource(self)
        self.cli("resources")
        folder = self.app / "resources"
        (folder / "pages" / "data").mkdir(parents=True)
        for name in ("12.jpg", "3.jpg", "x.jpg"):
            (folder / "pages" / "data" / name).write_bytes(b"j")
        (folder / "text").mkdir()
        (folder / "text" / "data-0123456789.json").write_text("[]", encoding="utf-8")
        entry = resources.bundle_data(resources.load(self.content))[0]
        self.assertEqual(list(entry)[-2:], ["pages", "text"])
        self.assertEqual((entry["pages"], entry["text"]), ([3, 12], "resources/text/data-0123456789.json"))

    def test_build_fails_on_a_missing_page_image(self):
        add_resource(self)
        self.cli("resources")
        (self.content / "guides" / "01-departure.md").write_text("# T\n## S\n- Line {gegevens p. 12}\n", encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code, _ = self.cli("build")
        self.assertEqual(code, 1)
        self.assertIn("web/app/resources/pages/data/12.jpg is missing: run python b66.py resources --pages", err.getvalue())
        (self.app / "resources" / "pages" / "data").mkdir(parents=True)
        (self.app / "resources" / "pages" / "data" / "12.jpg").write_bytes(b"j")
        self.assertEqual(self.cli("build")[0], 0)

    def test_missing_app_copy_fails_the_build(self):
        add_resource(self)
        for argv in (("build",), ("build", "--check")):
            code, _ = self.cli(*argv)
            self.assertEqual(code, 1)
        self.assertFalse((self.app / "content").exists())

    def test_ref_groups_and_unknown_cite_word(self):
        add_resource(self)
        self.cli("resources")
        (self.app / "resources" / "pages" / "data").mkdir(parents=True)
        (self.app / "resources" / "pages" / "data" / "12.jpg").write_bytes(b"j")
        guide = self.content / "guides" / "01-departure.md"
        guide.write_text("# T\n## S\n- Line {p. 3} {gegevens p. 12} {p. 4}\n", encoding="utf-8")
        self.assertEqual(self.cli("build")[0], 0)
        data = json.loads((self.app / "content" / "guides.json").read_text(encoding="utf-8"))
        refs = data["guides"][0]["sections"][0]["items"][0]["refs"]
        self.assertEqual(refs, [{"cite": "", "pages": [3, 4]}, {"cite": "gegevens", "pages": [12]}])
        guide.write_text("# T\n## S\n- Line {bogus p. 3}\n", encoding="utf-8")
        code, _ = self.cli("build")
        self.assertEqual(code, 1)

    def test_app_files_skip_resources(self):
        (self.app / "resources").mkdir()
        (self.app / "resources" / "a.pdf").write_bytes(b"x")
        (self.app / "index.html").write_text("x", encoding="utf-8")
        self.assertEqual(list(bundle.app_files()), ["index.html"])

    def test_changes_reach_the_bundle(self):
        target = self.app / "content" / "guides.json"
        self.cli("build")
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["changes"], [])
        entry = {"date": "1 mei", "lines": ["Nieuw"]}
        (self.content / "changes.json").write_text(json.dumps([entry]), encoding="utf-8")
        self.cli("build")
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["changes"], [entry])
        (self.content / "changes.json").write_text(json.dumps([{"date": "1 mei"}]), encoding="utf-8")
        self.assertEqual(self.cli("build")[0], 1)

    def test_missing_sw(self):
        code, out = self.cli("build")
        self.assertEqual(code, 0)
        self.assertIn("sw.js not found", out)
