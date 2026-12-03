from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONTENT_DIR = REPO / "content"
APP_DIR = REPO / "web" / "app"
OUT_DIR = REPO / "python" / "out"
MANUAL_DIR = Path(os.environ["B66_MANUAL_DIR"]) if os.environ.get("B66_MANUAL_DIR") else REPO.parent.parent / "B66"
