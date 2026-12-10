from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from b66 import config, guides as guides_mod
from b66.guides import Guide, Item, Section

OPTION_TAG = "indien aanwezig"
BLANK_MM = 1.9
FONT_MIN, FONT_MAX, FONT_STEP = 8.0, 12.0, 0.1


def blank(width: float, hint: str = "") -> str:
    inner = f'<span class="hint">{hint}</span>' if hint else ""
    return f'<span class="blank" style="width:{width * BLANK_MM:.1f}mm">{inner}</span>'


def inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"\{[=~][a-z0-9_]+(?::(\d+))?(?:\|([^{}|]*))?\}",
                 lambda m: blank(int(m.group(1) or 6), m.group(2) or ""), out)
    out = guides_mod.CALC.sub(lambda _: blank(6), out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"_{3,}", lambda m: blank(len(m.group())), out)
    out = out.replace("[ ]", '<span class="tick"></span>')
    out = re.sub(r" ?\((?:([a-z]+) )?p\. (\d+)\)",
                 lambda m: f' <span class="ref">{m.group(1) + " " if m.group(1) else ""}p.&nbsp;{m.group(2)}</span>', out)
    out = re.sub(r"\bp\. (\d)", "p.&nbsp;\\1", out)
    return out


def ref_span(refs: list[tuple[str, int]]) -> str:
    groups = [f'{g["cite"] + " " if g["cite"] else ""}p.&nbsp;{", ".join(map(str, g["pages"]))}'
              for g in guides_mod.group_refs(refs)]
    return f'<span class="ref">{" · ".join(groups)}</span>'


def render_item(item: Item) -> str:
    parts = [inline(item.text)]
    if item.optional:
        parts.append(f'<span class="tag">{OPTION_TAG}</span>')
    if item.refs:
        parts.append(ref_span(item.refs))
    kind = "check" if item.tick else "bullet"
    marker = '<span class="box"></span>' if item.tick else '<span class="dot"></span>'
    detail = f'<div class="detail">{"<br>".join(inline(d) for d in item.detail)}</div>' if item.detail else ""
    return f'<li class="{kind}">{marker}<div class="body"><div class="text">{" ".join(parts)}</div>{detail}</div></li>'


def render_section(section: Section) -> str:
    classes = "sec" + (" info" if section.info else "") + (" wide" if section.wide else "")
    badge = f'<span class="num">{section.number}</span>' if section.number else ""
    notes = "".join(f'<p class="note">{inline(n.text)}{" " + ref_span(n.refs) if n.refs else ""}</p>'
                    for n in section.notes)
    items = "".join(render_item(i) for i in section.items)
    return (f'<section class="{classes}"><h2>{badge}<span>{inline(section.title)}</span></h2>'
            f'{notes}<ul class="items">{items}</ul></section>')


def render_guide(guide: Guide, index: int, total: int, meta: dict[str, str]) -> str:
    flow = [s for s in guide.sections if not s.wide]
    first_flow = guide.sections.index(flow[0]) if flow else len(guide.sections)
    top = [s for s in guide.sections[:first_flow] if s.wide]
    bottom = [s for s in guide.sections[first_flow:] if s.wide]

    columns: dict[int, list[str]] = {}
    for section in flow:
        columns.setdefault(section.column, []).append(render_section(section))
    cols = "".join(f'<div class="col">{"".join(parts)}</div>' for _, parts in sorted(columns.items()))

    eyebrow = " · ".join(p for p in (meta.get("vehicle", ""), f"checklist {index} van {total}") if p)
    lead = f'<p class="lead">{inline(guide.lead)}</p>' if guide.lead else ""
    return (
        f'<article class="sheet" style="--fs:{float(guide.font):g}pt">'
        f'<header class="head"><div class="eyebrow">{html.escape(eyebrow)}</div>'
        f'<h1>{inline(guide.title)}</h1>{lead}</header>'
        f'{"".join(render_section(s) for s in top)}'
        f'<div class="cols" style="grid-template-columns:repeat({max(len(columns), 1)},1fr)">{cols}</div>'
        f'{"".join(render_section(s) for s in bottom)}'
        f'<footer class="foot"><span>{inline(meta.get("source", ""))}</span>'
        f'<span class="version">{inline(meta.get("version", ""))}</span></footer>'
        f'</article>'
    )


CSS = """
@page { size: A4; margin: 10mm 12mm 9mm 12mm; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif; color: #000; background: #fff;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.sheet { font-size: var(--fs); line-height: 1.24; display: flex; flex-direction: column;
         min-height: 275mm; break-after: page; }
.sheet:last-child { break-after: auto; }

.head { border-bottom: 0.9mm solid #000; padding-bottom: 1.6mm; margin-bottom: 2.2mm; }
.eyebrow { font-size: 8pt; letter-spacing: 0.09em; text-transform: uppercase; color: #444; }
h1 { font-size: 23pt; line-height: 1.08; font-weight: 700; margin: 0.6mm 0 1.2mm; letter-spacing: -0.01em; }
.lead { margin: 0; font-size: 1.02em; }

.cols { display: grid; column-gap: 7mm; align-items: start; }
.sec { margin-bottom: 2.3mm; }
h2 { display: flex; align-items: center; gap: 2mm; font-size: 1.16em; font-weight: 700;
     margin: 0; padding-bottom: 1mm; border-bottom: 0.5mm solid #000; }
.num { flex: none; width: 5.4mm; height: 5.4mm; border-radius: 50%; background: #000; color: #fff;
       font-size: 0.82em; display: inline-flex; align-items: center; justify-content: center; }
.note { margin: 1.1mm 0 0; font-size: 0.86em; font-style: italic; color: #333; }

.items { list-style: none; margin: 0; padding: 0; }
.items li { display: flex; gap: 2.4mm; padding: 0.8mm 0; border-bottom: 0.2mm solid #b5b5b5; break-inside: avoid; }
.box { flex: none; width: 4.3mm; height: 4.3mm; border: 0.35mm solid #000; border-radius: 0.5mm; margin-top: 0.3mm; background: #fff; }
.dot { flex: none; width: 1.5mm; height: 1.5mm; border-radius: 50%; background: #000; margin: 1.6mm 0.4mm 0 0.6mm; }
.body { flex: 1; min-width: 0; }
.detail { font-size: 0.84em; color: #333; margin-top: 0.35mm; }
.ref { font-size: 0.72em; color: #666; white-space: nowrap; }
.tag { font-size: 0.66em; letter-spacing: 0.04em; text-transform: uppercase; white-space: nowrap; color: #222;
       border: 0.25mm solid #555; border-radius: 1.1mm; padding: 0.1mm 1.3mm 0.2mm; position: relative; top: -0.12em; }
.blank { display: inline-block; height: 0.9em; border-bottom: 0.3mm solid #000; margin: 0 0.6mm; }
.blank:has(.hint) { overflow: hidden; }
.hint { display: block; line-height: 1.15; color: #9a9a9a; font-size: 0.75em; padding-left: 0.6mm; white-space: nowrap; }
.tick { display: inline-block; width: 3.1mm; height: 3.1mm; border: 0.3mm solid #000; border-radius: 0.4mm;
        margin: 0 0.9mm 0 1.2mm; position: relative; top: 0.45mm; background: #fff; }

.sec.info { background: #efefef; border: 0.25mm solid #9a9a9a; border-radius: 1.6mm; padding: 2.2mm 3mm 1.6mm; }
.sec.info h2 { border-bottom: none; padding-bottom: 0; }
.sec.info .items li { border-bottom: none; padding: 0.7mm 0; }
.sec.info .items li.bullet:has(.blank) { padding: 1.5mm 0 0.6mm; }
.sec.info .items li.bullet:has(.blank) .dot { display: none; }
.sec.wide .items:not(:has(.blank)) { display: grid; grid-template-columns: 1fr 1fr; column-gap: 7mm; }
.cols + .sec.wide { margin-top: 0.5mm; }

.foot { margin-top: auto; padding-top: 1.6mm; border-top: 0.2mm solid #9a9a9a; font-size: 7.2pt; line-height: 1.3;
        color: #444; display: flex; justify-content: space-between; gap: 8mm; }
.foot .version { white-space: nowrap; }

@media screen {
  body { background: #d9d9d9; }
  .sheet { background: #fff; width: 210mm; min-height: 297mm; margin: 8mm auto; padding: 10mm 12mm 9mm; box-shadow: 0 1mm 4mm rgba(0,0,0,.25); }
}
"""


def render_document(meta: dict[str, str], sheets: list[Guide]) -> str:
    title = f"Checklists {meta.get('vehicle', '')}".strip()
    body = "".join(render_guide(g, i, len(sheets), meta) for i, g in enumerate(sheets, 1))
    return (f'<!doctype html>\n<html lang="nl">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n')


def checklists(guides: list[Guide]) -> list[Guide]:
    return [g for g in guides if g.kind == "checklist"]


def find_browser() -> Path | None:
    local, pf, pf86 = (os.environ.get(k, "") for k in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"))
    candidates = [
        Path(local, "Google/Chrome/Application/chrome.exe"),
        Path(pf, "Google/Chrome/Application/chrome.exe"),
        Path(pf86, "Google/Chrome/Application/chrome.exe"),
        Path(local, "BraveSoftware/Brave-Browser/Application/brave.exe"),
        Path(pf, "BraveSoftware/Brave-Browser/Application/brave.exe"),
        Path(pf86, "Microsoft/Edge/Application/msedge.exe"),
        Path(pf, "Microsoft/Edge/Application/msedge.exe"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    for name in ("chrome", "brave", "msedge", "chromium"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def print_pdf(browser: Path, page: Path, pdf: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="checklists-", ignore_cleanup_errors=True) as work:
        fresh = Path(work, "out.pdf")
        subprocess.run(
            [str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
             f"--user-data-dir={Path(work, 'profile')}", f"--print-to-pdf={fresh}", page.as_uri()],
            check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not fresh.is_file():
            raise SystemExit("the browser did not produce a PDF")
        try:
            shutil.copyfile(fresh, pdf)
        except PermissionError:
            raise SystemExit(f"cannot write {pdf}: close it in the PDF viewer and run again")


def page_count(pdf: Path) -> int | None:
    tool = shutil.which("pdfinfo")
    if not tool:
        return None
    result = subprocess.run([tool, str(pdf)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    match = re.search(r"^Pages:\s+(\d+)", result.stdout, re.M)
    return int(match.group(1)) if match else None


def largest_font(fits: Callable[[float], bool]) -> float | None:
    low, high, best = 0, round((FONT_MAX - FONT_MIN) / FONT_STEP), None
    while low <= high:
        middle = (low + high) // 2
        font = round(FONT_MIN + middle * FONT_STEP, 1)
        if fits(font):
            best, low = font, middle + 1
        else:
            high = middle - 1
    return best


def fit() -> int:
    meta, guides = guides_mod.load_all(config.CONTENT_DIR)
    browser = find_browser()
    if browser is None or shutil.which("pdfinfo") is None:
        raise SystemExit("fitting needs Chrome, Brave or Edge, and pdfinfo from poppler")
    with tempfile.TemporaryDirectory(prefix="fit-", ignore_cleanup_errors=True) as work:
        page, pdf = Path(work, "sheet.html"), Path(work, "sheet.pdf")

        def fits(guide: Guide, font: float) -> bool:
            page.write_text(render_document(meta, [replace(guide, font=f"{font:g}")]), encoding="utf-8", newline="\n")
            print_pdf(browser, page, pdf)
            return page_count(pdf) == 1

        for guide in checklists(guides):
            best = largest_font(lambda font: fits(guide, font))
            print(f"{guide.id}: @font {guide.font}, largest that fits one A4 side: {best if best else 'none'}")
    return 0


def run(pdf: Path | None, html_only: bool) -> int:
    meta, guides = guides_mod.load_all(config.CONTENT_DIR)
    sheets = checklists(guides)
    document = render_document(meta, sheets)
    page = config.OUT_DIR / "checklists.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(document, encoding="utf-8", newline="\n")
    counts = ", ".join(f"{g.title}: {sum(i.tick for s in g.sections for i in s.items)} tick lines" for g in sheets)
    print(f"html: {page}  ({counts})")
    if html_only:
        return 0

    pdf = pdf or config.OUT_DIR / "checklists.pdf"
    browser = find_browser()
    if browser is None:
        raise SystemExit("no Chrome, Brave or Edge found: open the HTML page and print it to PDF by hand")
    print_pdf(browser, page, pdf)
    pages = page_count(pdf)
    print(f"pdf:  {pdf}  (pages: {pages if pages is not None else 'unknown, pdfinfo not found'})")
    if pages is not None and pages != len(sheets):
        print(f"WARNING: {len(sheets)} checklists but {pages} pages - a checklist no longer fits one A4 side. "
              f"Shorten it or lower its @font value.")
        return 2
    return 0
