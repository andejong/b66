import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

from b66 import server
from tests.support import RepoCase


class AddressTests(unittest.TestCase):
    def test_one_host_is_shown_as_it_is(self):
        self.assertEqual(server.shown_addresses("10.1.2.3"), ["10.1.2.3"])

    def test_all_interfaces_show_the_lan_addresses(self):
        with mock.patch.object(server, "lan_addresses", return_value=["10.0.0.7"]):
            self.assertEqual(server.shown_addresses("0.0.0.0"), ["10.0.0.7"])


class ServerTests(RepoCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(server.Handler, "log_message", lambda *args: None)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name, body in (("index.html", "<p>hi</p>"), ("a.js", "1"), ("a.css", "b{}"), ("a.json", "{}"),
                           ("a.webmanifest", "{}"), ("a.png", "x"), ("a.svg", "<svg/>"), ("a.md", "# x"),
                           ("a.pdf", "x")):
            (self.app / name).write_text(body, encoding="utf-8")
        (self.app / "empty").mkdir()
        self.server = server.make_server("127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def get(self, path: str):
        return urllib.request.urlopen(self.base + path)

    def test_content_types(self):
        expected = {
            "/": "text/html; charset=utf-8", "/a.js": "text/javascript", "/a.css": "text/css",
            "/a.json": "application/json", "/a.webmanifest": "application/manifest+json",
            "/a.png": "image/png", "/a.svg": "image/svg+xml", "/a.md": "text/markdown; charset=utf-8",
            "/a.pdf": "application/pdf",
        }
        for path, kind in expected.items():
            with self.get(path) as response:
                self.assertEqual(response.headers["Content-Type"], kind, path)
                self.assertEqual(response.headers["Cache-Control"], "no-store", path)

    def test_directory_is_404(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get("/empty/")
        self.assertEqual(caught.exception.code, 404)
        self.assertEqual(caught.exception.headers["Cache-Control"], "no-store")
        caught.exception.close()
