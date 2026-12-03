# B66

Dutch checklists and guides for a Bürstner B66 C 600 camper van. The Markdown files in `content/` feed two outputs: a tablet app that keeps working offline, and printable A4 sheets.

## Commands

Run from `python/`. Standard library only. `pdf` needs Chrome, Brave or Edge, plus `pdfinfo` from poppler for the page count.

| Command | What it does |
|---|---|
| `python b66.py build` | Writes `web/app/content/guides.json` and stamps the version and file list into `web/app/sw.js`. Run it after every change in `content/` or `web/app/`. |
| `python b66.py build --check` | Writes nothing; exit 1 when `build` would change a file. |
| `python b66.py serve` | Serves the app on `http://127.0.0.1:8766/`. `--host ADDRESS` listens on that one address instead, `--lan` on every network interface, printing the addresses; `--port N` picks another port. |
| `python b66.py pdf` | Writes `python/out/checklists.html` and `python/out/checklists.pdf`, one A4 side per checklist. `--pdf PATH` writes the PDF elsewhere. Exit 2 when a checklist no longer fits its page. |
| `python b66.py pdf --fit` | Prints, per checklist, the largest `@font` that still fits one A4 side. |
| `python b66.py refs` | Checks every page reference against the evidence files. `--draft GUIDE EVIDENCE` checks one guide file that is not in the repository yet. |
| `python b66.py refs --sync FILE` | Before checking, drops the evidence rows whose guide line is gone and adds the rows in `FILE`: one per line, `part of the guide line || page || literal phrase on that page`. Without `FILE` it only drops. |
| `python b66.py manual search REGEX` | Searches the manual's text by printed page number. Also `where`, `pages 38-40 170` and `extract`; `--help` lists the options. |
| `python b66.py manual copy` | Copies the manual's PDF to `web/app/content/manual.pdf`. The app offers the manual when that file is there. |
| `python -m unittest discover -s tests` | Runs the tests. |

`refs` and `manual` read the manual folder, which is not part of this repository: `B66_MANUAL_DIR`, by default the folder `B66` two levels above the repository.

## Guide format

One guide per file, `content/guides/NN-<id>.md`: the number sets the order, the id names the guide.

```
# Title
> Lead text, before the first section.
@font 9.6
@kind checklist
@next arrival

## Section title {info} {wide} {column 1}
> Note under the section title {p. 142}
- Tick line {p. 17} {optional}
  Small print under the line above (p. 75).
* Bullet without a box
---
```

| Syntax | Meaning |
|---|---|
| `@font N` | Body size on paper, in pt. |
| `@kind word` | `checklist` (the default): `- ` lines are tick boxes, the app keeps rounds of it, the PDF gives it one A4 side. `reference`: a page to read, such as a card per system or a fault table; `- ` lines are numbered steps, `* ` lines are bullets, and it is not in the PDF. |
| `@next id` | The guide offered when this one is finished. |
| `{p. N}` | Page reference: the printed page number in the manual. `(p. N)` in running text is checked by `refs` too. |
| `{optional}` | Marks a line "indien aanwezig". |
| `{=name}`, `{=name:N}` | Fill-in field for a fact about the van, `N` characters wide (6 by default). In the app a name is one value shared by every guide and round that uses it; on paper it is a blank. |
| `{~name}`, `{~name:N}` | Fill-in field that belongs to the round it is typed in, such as a weighing result. |
| `{calc =a - ~b + 75}` | A sum of fields and numbers, with ` + ` or ` - ` between them. Each field in it needs its own `{=name}` or `{~name}` in the same guide. The app shows the result once every field holds a number (`3.500` is 3500, `82,5` is 82.5) and colours it when it is below zero; on paper it is a blank. |
| `____`, `[ ]` | A blank and a small box, on paper and in the app. |
| `**bold**` | Bold. |
| `{info}` | A grey box with bullets, not numbered. |
| `{wide}` | On paper the section spans the page instead of one column. |
| `---` | On paper the following sections start the next column. |
| `{column N}` | On paper the section goes to column `N`, wherever it stands in the file. |
| `<!-- … -->` | Ignored. |

A tick line is identified by its text. Rewording one gives it a new identity, so it shows as unticked in a list that was open on a tablet; moving or inserting lines changes nothing.

## Changes

`content/changes.json` is the list the overview shows under "Wat is er nieuw": newest entry first, each `{"date": "3 december 2026", "lines": ["..."]}`, in Dutch and written for the people who use the app. Add an entry with every change they will notice.

## On a tablet

`web/app` is a static site. A push to GitHub publishes it with GitHub Pages (`.github/workflows/pages.yml`; in the repository's settings, Pages needs the source "GitHub Actions"); any other HTTPS host works by copying the folder. Open the address once while online, and add it to the home screen: from then on it starts without a connection. Ticks and filled-in fields are stored in that browser, per address. Every list and reference page has a button that opens the print dialog, to print the page or save it as a PDF with the ticks and values it has at that moment. Started from an iPad's home screen, the button first opens the page in Safari, because iPadOS does not print from a home-screen app.

With `web/app/content/manual.pdf` in place the overview offers the manual, to open or to download.

`python b66.py serve --host ADDRESS`, with this computer's address on the home network, reaches a tablet on the same network over plain http. That is enough to try the app, but a browser only installs it for offline use from HTTPS.
