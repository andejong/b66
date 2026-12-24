from __future__ import annotations

import re
from pathlib import Path

from b66 import config, guides as guides_mod, resources

REF = re.compile(r"(?:(?<!\w)([a-z]+) )?p\. (\d+)")
PAGE_CELL = re.compile(r"(?:([a-z]+) )?(\d+)")


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def load_pages(path: Path) -> dict[int, str]:
    return {number: squash(text) for number, text in resources.read_pages(path).items()}


def cite_entries() -> dict[str, dict]:
    return {e["cite"]: e for e in resources.load(config.CONTENT_DIR) if e.get("cite")}


def references(line: str, cites: dict[str, dict]) -> list[tuple[str, int]]:
    return [(word if word in cites else "", int(page)) for word, page in REF.findall(line)]


def referenced_pages(entries: list[dict]) -> dict[str, set[int]]:
    cites = {e["cite"]: e for e in entries if e.get("cite")}
    ids = {e["cite"]: e["id"] for e in entries if "cite" in e}
    pages: dict[str, set[int]] = {}
    for guide in guides_mod.guide_files(config.CONTENT_DIR):
        for line in guide.read_text(encoding="utf-8").splitlines():
            for cite, page in references(line, cites):
                if cite in ids:
                    pages.setdefault(ids[cite], set()).add(page)
    return pages


def label(cite: str, page: int) -> str:
    return f"{cite} p{page}" if cite else f"p{page}"


def page_cell(cite: str, page: int) -> str:
    return f"{cite} {page}" if cite else str(page)


class Texts:
    def __init__(self, cites: dict[str, dict]):
        self.cites = cites
        self.loaded: dict[str, dict[int, str]] = {}

    def get(self, cite: str) -> dict[int, str]:
        if cite not in self.loaded:
            if cite:
                path = resources.text_path(self.cites[cite])
                hint = "python b66.py resources --extract"
            else:
                path = config.MANUAL_DIR / "work" / "manual.txt"
                hint = "'python b66.py manual extract'"
            if not path.is_file():
                raise SystemExit(f"{path} is missing: run {hint} first")
            self.loaded[cite] = load_pages(path)
        return self.loaded[cite]


def check(guide: Path, evidence: Path, texts: Texts, show: bool) -> int:
    lines = [guides_mod.without_extras(line) for line in guide.read_text(encoding="utf-8").splitlines()]
    wanted = {(line, cite, page) for line in lines for cite, page in references(line, texts.cites)}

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
        line, phrase = cells[0].strip(), cells[2].strip()
        cell = PAGE_CELL.fullmatch(cells[1].strip())
        if not cell or (cell.group(1) or "") not in {"", *texts.cites}:
            problems += 1
            print(f"ROW {row_number}: cannot read the page {cells[1].strip()!r}")
            continue
        cite, page = cell.group(1) or "", int(cell.group(2))
        seen.add((line, cite, page))
        if (line, cite, page) not in wanted:
            problems += 1
            print(f"ROW {row_number}: no such line/reference in the guide: {label(cite, page)} {line[:60]}")
        text = texts.get(cite).get(page)
        if text is None or squash(phrase) not in text:
            problems += 1
            print(f"MISS {label(cite, page)}: {phrase!r}  <- {line[:60]}")
        elif show:
            print(f"ok   {label(cite, page)}: {phrase!r}  <- {line[:50]}")
    for line, cite, page in sorted(wanted - seen, key=lambda key: key[2]):
        problems += 1
        print(f"NOROW {label(cite, page)}: {line[:70]}")
    print(f"references: {len(wanted)}, rows: {len(seen)}, problems: {problems}")
    return problems


def read_additions(path: Path) -> list[tuple[str, str, int, str]]:
    additions = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        parts = [part.strip() for part in raw.split("||")]
        cell = PAGE_CELL.fullmatch(parts[1]) if len(parts) == 3 else None
        if not cell:
            raise SystemExit(f"{path.name} line {number}: expected 'fragment || page || phrase'")
        additions.append((parts[0], cell.group(1) or "", int(cell.group(2)), parts[2]))
    return additions


def sync(guide_id: str, guide: Path, evidence: Path, additions: list[tuple[str, str, int, str]],
         used: set[int], cites: dict[str, dict]) -> None:
    lines = [guides_mod.without_extras(line) for line in guide.read_text(encoding="utf-8").splitlines()]
    wanted = list(dict.fromkeys((line, cite, page) for line in lines for cite, page in references(line, cites)))

    rows: dict[tuple[str, str, int], str] = {}
    dropped = 0
    for row in evidence.read_text(encoding="utf-8").splitlines() if evidence.is_file() else []:
        cells = row.split("\t")
        cell = PAGE_CELL.fullmatch(cells[1].strip()) if len(cells) == 3 else None
        key = (cells[0].strip(), cell.group(1) or "", int(cell.group(2))) if cell else None
        if key in wanted:
            rows[key] = cells[2].strip()
        elif row.strip():
            dropped += 1

    added = 0
    for index, (fragment, cite, page, phrase) in enumerate(additions):
        matches = [key for key in wanted if key[1:] == (cite, page) and fragment in key[0]]
        if len(matches) > 1:
            raise SystemExit(f"{guide_id}: {len(matches)} lines with {label(cite, page).replace(f'p{page}', f'p. {page}')} contain {fragment!r}")
        if matches:
            rows[matches[0]] = phrase
            used.add(index)
            added += 1

    if rows or evidence.is_file():
        evidence.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(f"{line}\t{page_cell(cite, page)}\t{rows[(line, cite, page)]}\n"
                       for line, cite, page in wanted if (line, cite, page) in rows)
        evidence.write_text(text, encoding="utf-8", newline="\n")
        print(f"{guide_id}: kept {len(rows) - added}, added {added}, dropped {dropped}")


def run_sync(additions_file: Path | None, show: bool) -> int:
    additions = read_additions(additions_file) if additions_file else []
    used: set[int] = set()
    cites = cite_entries()
    for guide in guides_mod.guide_files(config.CONTENT_DIR):
        guide_id = guides_mod.FILE_NAME.fullmatch(guide.name).group(2)
        sync(guide_id, guide, config.MANUAL_DIR / "evidence" / f"{guide_id}.tsv", additions, used, cites)
    unused = [additions[index] for index in range(len(additions)) if index not in used]
    for fragment, cite, page, _ in unused:
        print(f"no line for: {label(cite, page)} {fragment}")
    return 1 if run(show) or unused else 0


def run_draft(guide: Path, evidence: Path, show: bool) -> int:
    try:
        guides_mod.parse(guide.read_text(encoding="utf-8"), "draft")
    except SystemExit as error:
        raise SystemExit(f"{guide.name}: {error.code}") from None
    texts = Texts(cite_entries())
    texts.get("")
    return 1 if check(guide, evidence, texts, show) else 0


def run(show: bool) -> int:
    failed = False
    texts: Texts | None = None
    for guide in guides_mod.guide_files(config.CONTENT_DIR):
        guide_id = guides_mod.FILE_NAME.fullmatch(guide.name).group(2)
        evidence = config.MANUAL_DIR / "evidence" / f"{guide_id}.tsv"
        print(f"{guide_id}:")
        if not evidence.is_file():
            print("no evidence file")
            continue
        if texts is None:
            texts = Texts(cite_entries())
            texts.get("")
        failed |= check(guide, evidence, texts, show) > 0
    return 1 if failed else 0
