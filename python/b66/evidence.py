from __future__ import annotations

import re
from pathlib import Path

from b66 import config, guides as guides_mod


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def load_pages(path: Path) -> dict[int, str]:
    pages: dict[int, list[str]] = {}
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        marker = re.match(r"=== PAGE (\d+) ===", line)
        if marker:
            current = int(marker.group(1))
            pages[current] = []
        elif current is not None:
            pages[current].append(line)
    return {number: squash("\n".join(lines)) for number, lines in pages.items()}


def check(guide: Path, evidence: Path, pages: dict[int, str], show: bool) -> int:
    lines = [line.strip() for line in guide.read_text(encoding="utf-8").splitlines()]
    wanted = {(line, int(page)) for line in lines for page in re.findall(r"p\. (\d+)", line)}

    problems = 0
    seen = set()
    for row_number, row in enumerate(evidence.read_text(encoding="utf-8").splitlines(), 1):
        if not row.strip():
            continue
        cells = row.split("\t")
        if len(cells) != 3:
            problems += 1
            print(f"ROW {row_number}: expected 3 cells, got {len(cells)}")
            continue
        line, page, phrase = cells[0].strip(), int(cells[1]), cells[2].strip()
        seen.add((line, page))
        if (line, page) not in wanted:
            problems += 1
            print(f"ROW {row_number}: no such line/reference in the guide: p{page} {line[:60]}")
        text = pages.get(page)
        if text is None or squash(phrase) not in text:
            problems += 1
            print(f"MISS p{page}: {phrase!r}  <- {line[:60]}")
        elif show:
            print(f"ok   p{page}: {phrase!r}  <- {line[:50]}")
    for line, page in sorted(wanted - seen, key=lambda pair: pair[1]):
        problems += 1
        print(f"NOROW p{page}: {line[:70]}")
    print(f"references: {len(wanted)}, rows: {len(seen)}, problems: {problems}")
    return problems


def read_additions(path: Path) -> list[tuple[str, int, str]]:
    additions = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        parts = [part.strip() for part in raw.split("||")]
        if len(parts) != 3 or not parts[1].isdigit():
            raise SystemExit(f"{path.name} line {number}: expected 'fragment || page || phrase'")
        additions.append((parts[0], int(parts[1]), parts[2]))
    return additions


def sync(guide_id: str, guide: Path, evidence: Path, additions: list[tuple[str, int, str]], used: set[int]) -> None:
    lines = [line.strip() for line in guide.read_text(encoding="utf-8").splitlines()]
    wanted = list(dict.fromkeys((line, int(page)) for line in lines for page in re.findall(r"p\. (\d+)", line)))

    rows: dict[tuple[str, int], str] = {}
    dropped = 0
    for row in evidence.read_text(encoding="utf-8").splitlines() if evidence.is_file() else []:
        cells = row.split("\t")
        if len(cells) == 3 and cells[1].strip().isdigit() and (cells[0].strip(), int(cells[1])) in wanted:
            rows[(cells[0].strip(), int(cells[1]))] = cells[2].strip()
        elif row.strip():
            dropped += 1

    added = 0
    for index, (fragment, page, phrase) in enumerate(additions):
        matches = [key for key in wanted if key[1] == page and fragment in key[0]]
        if len(matches) > 1:
            raise SystemExit(f"{guide_id}: {len(matches)} lines with p. {page} contain {fragment!r}")
        if matches:
            rows[matches[0]] = phrase
            used.add(index)
            added += 1

    if rows or evidence.is_file():
        evidence.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(f"{line}\t{page}\t{rows[(line, page)]}\n" for line, page in wanted if (line, page) in rows)
        evidence.write_text(text, encoding="utf-8", newline="\n")
        print(f"{guide_id}: kept {len(rows) - added}, added {added}, dropped {dropped}")


def run_sync(additions_file: Path | None, show: bool) -> int:
    additions = read_additions(additions_file) if additions_file else []
    used: set[int] = set()
    for guide in guides_mod.guide_files(config.CONTENT_DIR):
        guide_id = guides_mod.FILE_NAME.fullmatch(guide.name).group(2)
        sync(guide_id, guide, config.MANUAL_DIR / "evidence" / f"{guide_id}.tsv", additions, used)
    unused = [additions[index] for index in range(len(additions)) if index not in used]
    for fragment, page, _ in unused:
        print(f"no line for: p{page} {fragment}")
    return 1 if run(show) or unused else 0


def manual_pages() -> dict[int, str]:
    manual = config.MANUAL_DIR / "work" / "manual.txt"
    if not manual.is_file():
        raise SystemExit(f"{manual} is missing: run 'python b66.py manual extract' first")
    return load_pages(manual)


def run_draft(guide: Path, evidence: Path, show: bool) -> int:
    try:
        guides_mod.parse(guide.read_text(encoding="utf-8"), "draft")
    except SystemExit as error:
        raise SystemExit(f"{guide.name}: {error.code}") from None
    return 1 if check(guide, evidence, manual_pages(), show) else 0


def run(show: bool) -> int:
    failed = False
    pages: dict[int, str] | None = None
    for guide in guides_mod.guide_files(config.CONTENT_DIR):
        guide_id = guides_mod.FILE_NAME.fullmatch(guide.name).group(2)
        evidence = config.MANUAL_DIR / "evidence" / f"{guide_id}.tsv"
        print(f"{guide_id}:")
        if not evidence.is_file():
            print("no evidence file")
            continue
        if pages is None:
            pages = manual_pages()
        failed |= check(guide, evidence, pages, show) > 0
    return 1 if failed else 0
