from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from b66 import config

ROOT = Path(__file__).resolve().parents[1]

GUIDE = """# Departure
> Lead one.
> Lead two {p. 3}.
@font 10
@kind checklist
@next arrival

## Inside
> A note {p. 142}
- First item {p. 17} {p. 18}
  small one
  small two
- Second item {optional}
* A bullet

---

## 1. Info box {wide} {info}
* Height {=height:4} m and ____ kg
"""

META = {"vehicle": "Van", "source": "Source **bold**", "version": "v1"}


def load_cli():
    spec = importlib.util.spec_from_file_location("b66_cli", ROOT / "b66.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def add_resource(case, **extra) -> None:
    entry = {"id": "data", "title": "Data", "about": "About", "file": "data.pdf", "source": "data source.pdf",
             "cite": "gegevens"} | extra
    (case.content / "resources.json").write_text(json.dumps([entry]), encoding="utf-8")
    case.manual_dir.mkdir(exist_ok=True)
    (case.manual_dir / "data source.pdf").write_bytes(b"%PDF data")


class RepoCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.content = self.repo / "content"
        self.app = self.repo / "web" / "app"
        self.manual_dir = self.repo / "manual"
        (self.content / "guides").mkdir(parents=True)
        self.app.mkdir(parents=True)
        (self.content / "meta.json").write_text(json.dumps(META), encoding="utf-8")
        (self.content / "guides" / "01-departure.md").write_text(GUIDE, encoding="utf-8")
        for name, value in (("REPO", self.repo), ("CONTENT_DIR", self.content), ("APP_DIR", self.app),
                            ("OUT_DIR", self.repo / "out"), ("MANUAL_DIR", self.manual_dir)):
            patcher = mock.patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def cli(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = load_cli().main(list(argv))
        return code, out.getvalue()
