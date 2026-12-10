from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from b66 import config, manual

NAME = r"[a-z0-9]+(?:-[a-z0-9]+)*"
ID = re.compile(NAME)
FILE = re.compile(NAME + r"\.pdf")
CITE = re.compile(r"[a-z]+")
KEYS = {"id", "title", "about", "file", "source", "cite", "offset", "offline"}
REQUIRED = ("id", "title", "about", "file", "source")
UNIQUE = ("id", "file", "cite")


def fail(number: int, text: str) -> None:
    raise SystemExit(f"resources.json: entry {number}: {text}")


def check_entry(number: int, entry: object) -> None:
    if not isinstance(entry, dict):
        fail(number, "not an object")
    for key in sorted(set(entry) - KEYS):
        fail(number, f"unknown key {key!r}")
    for key in REQUIRED:
        if key not in entry:
            fail(number, f"missing key {key!r}")
        if not isinstance(entry[key], str):
            fail(number, f"{key!r} is not a string")
    if not entry["title"] or not entry["source"]:
        fail(number, "'title' and 'source' cannot be empty")
    if not ID.fullmatch(entry["id"]):
        fail(number, f"bad id {entry['id']!r}")
    if not FILE.fullmatch(entry["file"]):
        fail(number, f"bad file name {entry['file']!r}")
    if "cite" in entry and not (isinstance(entry["cite"], str) and (not entry["cite"] or CITE.fullmatch(entry["cite"]))):
        fail(number, f"bad cite {entry['cite']!r}")
    offset = entry.get("offset", 0)
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        fail(number, f"bad offset {offset!r}")
    if not isinstance(entry.get("offline", False), bool):
        fail(number, "'offline' is not true or false")


def load(content_dir: Path) -> list[dict]:
    path = content_dir / "resources.json"
    if not path.is_file():
        return []
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"resources.json: {error}") from None
    if not isinstance(entries, list):
        raise SystemExit("resources.json: expected a list of objects")
    seen: dict[str, set] = {key: set() for key in UNIQUE}
    for number, entry in enumerate(entries, 1):
        check_entry(number, entry)
        for key in UNIQUE:
            if key in entry:
                if entry[key] in seen[key]:
                    fail(number, f"{key} {entry[key]!r} is used twice")
                seen[key].add(entry[key])
    return entries


def app_path(entry: dict) -> Path:
    return config.APP_DIR / "resources" / entry["file"]


def source_path(entry: dict) -> Path:
    return config.MANUAL_DIR / entry["source"]


def text_path(entry: dict) -> Path:
    return config.MANUAL_DIR / "work" / f"{entry['id']}.txt"


def pages_dir(entry: dict) -> Path:
    return config.APP_DIR / "resources" / "pages" / entry["id"]


def text_dir() -> Path:
    return config.APP_DIR / "resources" / "text"


def index_files(entry: dict) -> list[Path]:
    pattern = re.compile(re.escape(entry["id"]) + r"-[0-9a-f]{10}\.json")
    return sorted(p for p in text_dir().glob("*.json") if pattern.fullmatch(p.name)) if text_dir().is_dir() else []


def page_images(entry: dict) -> list[int]:
    folder = pages_dir(entry)
    return sorted(int(p.stem) for p in folder.glob("*.jpg") if p.stem.isdigit()) if folder.is_dir() else []


def bundle_data(entries: list[dict]) -> list[dict]:
    return [{"id": e["id"], "title": e["title"], "about": e["about"], "file": f"resources/{e['file']}",
             "size": app_path(e).stat().st_size, "cite": e.get("cite"), "offset": e.get("offset", 0),
             "offline": e.get("offline", False), "pages": page_images(e),
             "text": f"resources/text/{index_files(e)[-1].name}" if index_files(e) else None} for e in entries]


def read_pages(path: Path) -> dict[int, str]:
    pages: dict[int, list[str]] = {}
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        marker = re.match(r"=== PAGE (-?\d+) ===", line)
        if marker:
            current = int(marker.group(1))
            pages[current] = []
        elif current is not None:
            pages[current].append(line)
    return {number: "\n".join(lines) for number, lines in pages.items()}


def copy(entries: list[dict]) -> None:
    copied = 0
    for entry in entries:
        source, target = source_path(entry), app_path(entry)
        if not source.is_file():
            raise SystemExit(f"{source} not found")
        if target.is_file() and target.read_bytes() == source.read_bytes():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied += 1
        print(f"{source.name} -> {target}")
    print(f"{copied} of {len(entries)} documents copied")


def extract(entries: list[dict]) -> None:
    for entry in entries:
        manual.extract(source_path(entry), text_path(entry), entry.get("offset", 0))


def render_page(pdf: Path, number: int, target: Path) -> None:
    tool = shutil.which("pdftoppm")
    if not tool:
        raise SystemExit("pdftoppm not found: install poppler (scoop install poppler)")
    version = subprocess.run([tool, "-v"], capture_output=True, text=True, errors="replace")
    if "xpdfreader" in version.stdout + version.stderr:
        raise SystemExit("pdftoppm is xpdf's: run from PowerShell, or put poppler first on PATH")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([tool, "-f", str(number), "-l", str(number), "-jpeg", "-jpegopt", "quality=70",
                    "-scale-to-x", "1200", "-scale-to-y", "-1", "-singlefile", str(pdf), str(target.with_suffix(""))],
                   check=True)


def pages(entries: list[dict], wanted: dict[str, set[int]]) -> None:
    rendered = removed = 0
    for entry in entries:
        if "cite" not in entry:
            continue
        numbers = wanted.get(entry["id"], set())
        for number in sorted(numbers):
            target = pages_dir(entry) / f"{number}.jpg"
            if not target.is_file():
                source = source_path(entry)
                if not source.is_file():
                    raise SystemExit(f"{source} not found")
                render_page(source, number + entry.get("offset", 0), target)
                rendered += 1
        for number in set(page_images(entry)) - numbers:
            (pages_dir(entry) / f"{number}.jpg").unlink()
            removed += 1
    print(f"page images: {rendered} rendered, {removed} removed")


def index(entries: list[dict]) -> None:
    for entry in entries:
        source = text_path(entry)
        if not source.is_file():
            continue
        found = [[number, " ".join(text.split())] for number, text in sorted(read_pages(source).items())]
        data = json.dumps([page for page in found if page[1]], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        target = text_dir() / f"{entry['id']}-{hashlib.sha1(data).hexdigest()[:10]}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_bytes() != data:
            target.write_bytes(data)
            print(f"{source.name} -> {target.name}")
        for old in index_files(entry):
            if old != target:
                old.unlink()


def run(with_text: bool, with_pages: bool = False, with_index: bool = False) -> int:
    entries = load(config.CONTENT_DIR)
    copy(entries)
    if with_text:
        extract(entries)
    if with_pages:
        from b66 import evidence

        pages(entries, evidence.referenced_pages(entries))
    if with_index:
        index(entries)
    return 0
