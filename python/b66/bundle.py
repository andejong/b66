from __future__ import annotations

import hashlib
import json
import re

from b66 import config, evidence, guides as guides_mod, resources
from b66.guides import Guide

VERSION_LINE = re.compile(r"^const VERSION = .*;$", re.M)
FILES_LINE = re.compile(r"^const FILES = .*;$", re.M)


def guide_data(guide: Guide) -> dict:
    return {
        "id": guide.id, "kind": guide.kind, "title": guide.title, "lead": guide.lead, "next": guide.next,
        "sections": [{
            "id": s.id, "title": s.title, "number": s.number, "info": s.info, "wide": s.wide,
            "notes": [{"text": n.text, "refs": guides_mod.group_refs(n.refs)} for n in s.notes],
            "items": [{"id": i.id, "tick": i.tick, "text": i.text, "detail": i.detail,
                       "refs": guides_mod.group_refs(i.refs), "optional": i.optional,
                       "at": list(i.at) if i.at else None, "find": i.find} for i in s.items],
        } for s in guide.sections],
    }


def bundle_text(meta: dict[str, str], guides: list[Guide], changes: list[dict] | None = None,
                entries: list[dict] | None = None) -> str:
    body = {"vehicle": meta["vehicle"], "source": meta["source"], "version": meta["version"],
            "changes": changes or [], "resources": resources.bundle_data(entries or []), "guides": [guide_data(g) for g in guides]}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha1(canonical.encode("utf-8")).hexdigest()[:10]
    data = {k: body[k] for k in ("vehicle", "source", "version", "changes", "resources")} | {"hash": digest, "guides": body["guides"]}
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def app_files() -> dict[str, bytes]:
    paths = {p.relative_to(config.APP_DIR).as_posix(): p for p in sorted(config.APP_DIR.rglob("*")) if p.is_file()}
    return {name: path.read_bytes() for name, path in paths.items() if not name.startswith("resources/")}


def stamp_text(sw: str, files: dict[str, bytes]) -> str:
    names = sorted(name for name in files if name != "sw.js")
    digest = hashlib.sha1()
    for name in names:
        digest.update(name.encode("utf-8"))
        digest.update(files[name])
    version = f'const VERSION = "{digest.hexdigest()[:10]}";'
    listed = f"const FILES = {json.dumps(['./', *names])};"
    sw = VERSION_LINE.sub(lambda _: version, sw)
    return FILES_LINE.sub(lambda _: listed, sw)


def run(check: bool) -> int:
    meta, guides = guides_mod.load_all(config.CONTENT_DIR)
    for guide in guides:
        print(f"{guide.id}: {sum(i.tick for s in guide.sections for i in s.items)} tick lines")

    entries = resources.load(config.CONTENT_DIR)
    cites = {e["cite"] for e in entries if e.get("cite")}
    for path, guide in zip(guides_mod.guide_files(config.CONTENT_DIR), guides):
        for section in guide.sections:
            for refs in [n.refs for n in section.notes] + [i.refs for i in section.items]:
                for cite, _ in refs:
                    if cite and cite not in cites:
                        raise SystemExit(f"{path.name}: {cite!r} is not a cite word in resources.json")
    for entry in entries:
        if not resources.app_path(entry).is_file():
            raise SystemExit(f"web/app/resources/{entry['file']} is missing: run python b66.py resources")
    wanted = evidence.referenced_pages(entries)
    for entry in entries:
        for number in sorted(wanted.get(entry["id"], ())):
            if not (resources.pages_dir(entry) / f"{number}.jpg").is_file():
                raise SystemExit(f"web/app/resources/pages/{entry['id']}/{number}.jpg is missing: "
                                 f"run python b66.py resources --pages")

    target = config.APP_DIR / "content" / "guides.json"
    data = bundle_text(meta, guides, guides_mod.load_changes(config.CONTENT_DIR), entries).encode("utf-8")
    writes = {target: data} if not target.is_file() or target.read_bytes() != data else {}

    sw_path = config.APP_DIR / "sw.js"
    if sw_path.is_file():
        files = app_files() | {"content/guides.json": data}
        old = sw_path.read_bytes()
        new = stamp_text(old.decode("utf-8").replace("\r\n", "\n"), files).encode("utf-8")
        if new != old:
            writes[sw_path] = new
    else:
        print("sw.js not found: stamp skipped")

    for path, content in writes.items():
        name = path.relative_to(config.REPO).as_posix()
        if check:
            print(f"out of date: {name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            print(f"wrote {name}")
    return 1 if check and writes else 0
