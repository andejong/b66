from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

from b66 import config

PAGE_OFFSET = 2
INDEX_FROM = 177
APP_COPY = "content/manual.pdf"


def text_path() -> Path:
    return config.MANUAL_DIR / "work" / "manual.txt"


def find_pdf() -> Path:
    found = sorted(p for p in config.MANUAL_DIR.glob("*.pdf") if "handleiding" in p.name.lower())
    if not found:
        sys.exit(f"no manual PDF (*Handleiding*.pdf) found in {config.MANUAL_DIR}")
    return found[0]


def extract(pdf: Path) -> None:
    tool = shutil.which("pdftotext")
    if not tool:
        sys.exit("pdftotext not found: install poppler (scoop install poppler)")
    raw = subprocess.run([tool, "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, check=True)
    pages = raw.stdout.decode("utf-8", errors="replace").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    target = text_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as out:
        for number, page in enumerate(pages, 1):
            out.write(f"=== PAGE {number - PAGE_OFFSET} ===\n")
            blank = True
            for line in page.splitlines():
                line = re.sub(r"[ \t]{3,}", "   ", line.strip())
                if line or not blank:
                    out.write(line + "\n")
                blank = not line
            out.write("\n")
    print(f"{len(pages)} pages -> {target}")


def copy_to_app(pdf: Path) -> None:
    target = config.APP_DIR / APP_COPY
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(pdf, target)
    print(f"{pdf.name} -> {target}")


def load(with_index: bool) -> dict[int, list[str]]:
    target = text_path()
    if not target.is_file():
        sys.exit(f"{target} is missing: run 'python b66.py manual extract' first")
    pages: dict[int, list[str]] = {}
    current: list[str] | None = None
    for line in target.read_text(encoding="utf-8").splitlines():
        marker = re.fullmatch(r"=== PAGE (-?\d+) ===", line)
        if marker:
            number = int(marker.group(1))
            current = pages.setdefault(number, []) if with_index or number < INDEX_FROM else None
        elif current is not None:
            current.append(line)
    return pages


def page_numbers(specs: list[str]) -> list[int]:
    numbers: list[int] = []
    for spec in specs:
        first, _, last = spec.partition("-")
        numbers.extend(range(int(first), int(last or first) + 1))
    return numbers


def add_arguments(parser: argparse.ArgumentParser) -> None:
    sub = parser.add_subparsers(dest="manual_command", required=True)
    sub.add_parser("extract").add_argument("--pdf", type=Path)
    sub.add_parser("copy", help="copy the PDF into the app, which then offers it").add_argument("--pdf", type=Path)
    where = sub.add_parser("where")
    where.add_argument("regex", nargs="+")
    search = sub.add_parser("search")
    search.add_argument("regex")
    search.add_argument("-c", "--context", type=int, default=0)
    show = sub.add_parser("pages")
    show.add_argument("ranges", nargs="+")
    for command in (where, search):
        command.add_argument("--index", action="store_true", help="include the alphabetical index pages")


def run(args: argparse.Namespace) -> int:
    if args.manual_command == "extract":
        extract(args.pdf or find_pdf())
    elif args.manual_command == "copy":
        copy_to_app(args.pdf or find_pdf())
    elif args.manual_command == "pages":
        pages = load(with_index=True)
        for number in page_numbers(args.ranges):
            print(f"=== PAGE {number} ===")
            print("\n".join(pages.get(number, ["<no such page>"])).rstrip() + "\n")
    elif args.manual_command == "where":
        pages = load(args.index)
        for expr in args.regex:
            pattern = re.compile(expr, re.I)
            hits = [n for n, lines in pages.items() if any(pattern.search(line) for line in lines)]
            print(f"{expr}: {', '.join(map(str, hits)) or 'not found'}")
    else:
        pattern = re.compile(args.regex, re.I)
        count = 0
        for number, lines in load(args.index).items():
            shown: set[int] = set()
            for i, line in enumerate(lines):
                if not pattern.search(line):
                    continue
                count += 1
                for j in range(max(0, i - args.context), min(len(lines), i + args.context + 1)):
                    if j not in shown and lines[j].strip():
                        shown.add(j)
                        print(f"p{number}{'>' if j == i else ' '} {lines[j]}")
                if args.context:
                    print("--")
        print(f"[{count} matching lines]")
    return 0
