import hashlib
import json
import unittest

from b66 import bundle, guides
from tests.support import GUIDE, META, RepoCase

SW = 'const VERSION = "old";\nconst FILES = [];\nself.keep = "me";\n'


class ShapeTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(bundle.bundle_text(META, [guides.parse(GUIDE, "departure")]))

    def test_key_order(self):
        self.assertEqual(list(self.data), ["vehicle", "source", "version", "changes", "hash", "guides"])
        guide = self.data["guides"][0]
        self.assertEqual(list(guide), ["id", "kind", "title", "lead", "next", "sections"])
        section = guide["sections"][0]
        self.assertEqual(list(section), ["id", "title", "number", "info", "wide", "notes", "items"])
        self.assertEqual(list(section["items"][0]), ["id", "tick", "text", "detail", "refs", "optional"])
        self.assertEqual(list(section["notes"][0]), ["text", "refs"])

    def test_values(self):
        guide = self.data["guides"][0]
        self.assertEqual(guide["next"], "arrival")
        self.assertEqual(guide["sections"][1]["number"], None)
        self.assertEqual(guide["sections"][0]["items"][0]["refs"], [17, 18])

    def test_hash_and_format(self):
        text = bundle.bundle_text(META, [guides.parse(GUIDE, "departure")])
        self.assertTrue(text.endswith("}\n"))
        self.assertIn('\n "vehicle": "Van"', text)
        body = {k: self.data[k] for k in ("vehicle", "source", "version", "changes", "guides")}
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

    def test_manual_copy_stays_out_of_the_stamp(self):
        (self.app / "sw.js").write_text(SW, encoding="utf-8", newline="\n")
        self.cli("build")
        self.manual_dir.mkdir()
        (self.manual_dir / "Van, Handleiding.pdf").write_bytes(b"%PDF manual")
        self.assertEqual(self.cli("manual", "copy")[0], 0)
        self.assertEqual((self.app / "content" / "manual.pdf").read_bytes(), b"%PDF manual")
        self.assertEqual(self.cli("build", "--check")[0], 0)
        self.assertNotIn("manual.pdf", (self.app / "sw.js").read_text(encoding="utf-8"))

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
