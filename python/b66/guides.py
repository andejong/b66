from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

FILE_NAME = re.compile(r"(\d+)-([a-z0-9-]+)\.md")
MARKS = re.compile(r"\s*\{(?:(?:[a-z]+ )?p\.\s*\d+|optional|@ [^{}]*|find [^{}]*)\}")
NUMBER = r"-?\d+(?:\.\d+)?"
AT = re.compile(rf"\{{@ ({NUMBER}) ({NUMBER}) ({NUMBER})\}}")
AT_ANY = re.compile(r"\{@[^{}]*\}")
FIND = re.compile(r"\{find ([^{}|]+(?:\|[^{}|]+)*)\}")
EXTRAS = re.compile(r"\s*\{(?:@|find )[^{}]*\}")
REF_MARK = re.compile(r"\{(?:([a-z]+) )?p\.\s*(\d+)\}")
HINT = re.compile(r"(\{[=~][a-z0-9_]+(?::\d+)?)\|[^{}|]*\}")
SECTION_FLAG = re.compile(r"\s*\{([a-z]+(?: \d+)?)\}")
FIELD = re.compile(r"\{([=~][a-z0-9_]+)(?::\d+)?(?:\|[^{}|]*)?\}")
CALC = re.compile(r"\{calc ([^{}]*)\}")
CALC_FIELD = re.compile(r"[=~][a-z0-9_]+")
CALC_TERM = rf"(?:{CALC_FIELD.pattern}|\d+(?:\.\d+)?)"
CALC_BODY = re.compile(rf"{CALC_TERM}(?: [+-] {CALC_TERM})*")
SETTINGS = ("font", "kind", "next")
KINDS = ("checklist", "reference")


@dataclass
class Note:
    text: str
    refs: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class Item:
    id: str
    tick: bool
    text: str
    detail: list[str] = field(default_factory=list)
    refs: list[tuple[str, int]] = field(default_factory=list)
    optional: bool = False
    at: tuple[float, float, float] | None = None
    find: list[str] | None = None


@dataclass
class Section:
    id: str
    title: str
    number: int | None = None
    wide: bool = False
    info: bool = False
    column: int = 0
    notes: list[Note] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)


@dataclass
class Guide:
    id: str
    title: str
    kind: str = "checklist"
    lead: str = ""
    next: str | None = None
    font: str = "10.5"
    sections: list[Section] = field(default_factory=list)


def split_marks(text: str) -> tuple[str, list[tuple[str, int]], bool]:
    refs = [(cite, int(n)) for cite, n in REF_MARK.findall(text)]
    return MARKS.sub("", text).strip(), refs, "{optional}" in text


def position(text: str, number: int) -> tuple[float, float, float] | None:
    marks = AT_ANY.findall(text)
    if not marks:
        return None
    found = AT.fullmatch(marks[0])
    if len(marks) > 1 or not found:
        raise SystemExit(f"line {number}: a position is one mark {{@ x y z}}, three numbers in metres")
    return tuple(float(value) for value in found.groups())


def search_words(text: str, number: int) -> list[str] | None:
    if "{find" not in text:
        return None
    found = FIND.findall(text)
    if len(found) != 1 or text.count("{find") != 1:
        raise SystemExit(f"line {number}: search words are one mark {{find word|other words}}")
    return [word.strip() for word in found[0].split("|")]


def without_extras(line: str) -> str:
    return EXTRAS.sub("", line).strip()


def group_refs(refs: list[tuple[str, int]]) -> list[dict]:
    groups: dict[str, list[int]] = {}
    for cite, page in refs:
        groups.setdefault(cite, []).append(page)
    return [{"cite": cite, "pages": pages} for cite, pages in groups.items()]


def derive_id(text: str) -> str:
    normal = re.sub(r"\s+", " ", HINT.sub(r"\1}", MARKS.sub("", text))).strip().casefold()
    return hashlib.sha1(normal.encode("utf-8")).hexdigest()[:10]


def unique_id(base: str, seen: dict[str, int]) -> str:
    seen[base] = seen.get(base, 0) + 1
    return base if seen[base] == 1 else f"{base}-{seen[base]}"


def check_calcs(line: str, number: int, fields: set[str]) -> None:
    bodies = CALC.findall(line)
    if len(bodies) != line.count("{calc"):
        raise SystemExit(f"line {number}: a {{calc ...}} is not closed")
    for body in bodies:
        if not CALC_BODY.fullmatch(body):
            raise SystemExit(f"line {number}: cannot read {{calc {body}}}: fields and numbers, ' + ' or ' - ' between them")
        for name in CALC_FIELD.findall(body):
            if name not in fields:
                raise SystemExit(f"line {number}: {{calc}} uses {name}, and this guide has no such field")


def parse(text: str, guide_id: str) -> Guide:
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    fields = set(FIELD.findall(text))
    guide: Guide | None = None
    lead: list[str] = []
    column = 0
    section_ids: dict[str, int] = {}
    item_ids: dict[str, int] = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip():
            continue
        check_calcs(line, number, fields)
        section = guide.sections[-1] if guide and guide.sections else None

        if line.startswith("# "):
            if guide is not None:
                raise SystemExit(f"line {number}: a guide file holds exactly one '# ' heading")
            guide = Guide(guide_id, line[2:].strip())
        elif guide is None:
            raise SystemExit(f"line {number}: content before the '# ' heading")
        elif line.startswith("@"):
            key, _, value = line[1:].partition(" ")
            key = key.strip()
            if key not in SETTINGS:
                raise SystemExit(f"line {number}: unknown setting @{key}")
            if key == "kind" and value.strip() not in KINDS:
                raise SystemExit(f"line {number}: unknown kind {value.strip()!r}")
            if key == "next":
                guide.next = value.strip()
            else:
                setattr(guide, key, value.strip())
        elif line.startswith("## "):
            title = SECTION_FLAG.sub("", line[3:]).strip()
            section = Section(unique_id(derive_id(title), section_ids), title, column=column)
            for flag in SECTION_FLAG.findall(line[3:]):
                placed = re.fullmatch(r"column ([1-9]\d*)", flag)
                if flag in ("wide", "info"):
                    setattr(section, flag, True)
                elif placed:
                    section.column = int(placed.group(1)) - 1
                else:
                    raise SystemExit(f"line {number}: unknown section flag {{{flag}}}")
            guide.sections.append(section)
        elif line.strip() == "---":
            column += 1
        elif line.startswith("> "):
            note, refs, _ = split_marks(line[2:])
            if section:
                section.notes.append(Note(note, refs))
            else:
                lead.append(note)
        elif line.startswith(("- ", "* ")):
            if section is None:
                raise SystemExit(f"line {number}: item before the first '## ' section")
            item, refs, optional = split_marks(line[2:])
            section.items.append(Item(unique_id(derive_id(item), item_ids), line[0] == "-", item,
                                      refs=refs, optional=optional, at=position(line, number),
                                      find=search_words(line, number)))
        elif raw.startswith((" ", "\t")):
            if section is None or not section.items:
                raise SystemExit(f"line {number}: indented text without an item above it")
            section.items[-1].detail.append(line.strip())
        else:
            raise SystemExit(f"line {number}: cannot place this line: {line!r}")
    if guide is None:
        raise SystemExit("no '# ' heading found")
    if guide.kind != "checklist" and "{~" in text:
        raise SystemExit("a {~name} field belongs to a round, and only a checklist has rounds")
    guide.lead = " ".join(lead)
    for n, section in enumerate((s for s in guide.sections if not s.info), 1):
        section.number = n
    return guide


def load_meta(content_dir: Path) -> dict[str, str]:
    return json.loads((content_dir / "meta.json").read_text(encoding="utf-8"))


def load_changes(content_dir: Path) -> list[dict]:
    path = content_dir / "changes.json"
    if not path.is_file():
        return []
    changes = json.loads(path.read_text(encoding="utf-8"))
    for entry in changes:
        lines = entry.get("lines") if isinstance(entry, dict) else None
        if set(entry) != {"date", "lines"} or not isinstance(entry["date"], str) or not isinstance(lines, list) \
                or not all(isinstance(line, str) for line in lines):
            raise SystemExit("changes.json: every entry is {\"date\": text, \"lines\": [text, ...]}")
    return changes


def guide_files(content_dir: Path) -> list[Path]:
    files = sorted((content_dir / "guides").glob("*.md"))
    for path in files:
        if not FILE_NAME.fullmatch(path.name):
            raise SystemExit(f"{path.name}: guide files are named NN-<id>.md")
    return files


def load_guide(path: Path) -> Guide:
    try:
        return parse(path.read_text(encoding="utf-8"), FILE_NAME.fullmatch(path.name).group(2))
    except SystemExit as error:
        raise SystemExit(f"{path.name}: {error.code}") from None


def load_all(content_dir: Path) -> tuple[dict[str, str], list[Guide]]:
    return load_meta(content_dir), [load_guide(p) for p in guide_files(content_dir)]
