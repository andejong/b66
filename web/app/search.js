import { el } from './dom.js';
import { plainText } from './markup.js';

const MAX_LINE_HITS = 60;
const MAX_PAGE_HITS = 30;
const SNIPPET = 90;
const MAX_RELATED = 6;
const texts = new Map();
let query = '';

function fold(text) {
  return text.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
}

function terms(text) {
  return [...new Set(fold(text).split(/\s+/).filter((term) => term.length > 1))];
}

function found(text, wanted) {
  const folded = fold(text);
  return wanted.every((term) => folded.includes(term));
}

function marked(text, wanted) {
  const folded = fold(text);
  if (folded.length !== text.length) return text;
  const ranges = [];
  for (const term of wanted) {
    for (let at = folded.indexOf(term); at >= 0; at = folded.indexOf(term, at + term.length)) ranges.push([at, at + term.length]);
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const out = [];
  let last = 0;
  for (const [start, end] of ranges) {
    if (start < last) continue;
    out.push(text.slice(last, start), el('mark', {}, text.slice(start, end)));
    last = end;
  }
  out.push(text.slice(last));
  return out;
}

function snippet(text, wanted) {
  const folded = fold(text);
  const starts = wanted.map((term) => folded.indexOf(term)).filter((index) => index >= 0);
  const at = starts.length ? Math.min(...starts) : 0;
  const start = Math.max(0, at - SNIPPET);
  const end = Math.min(text.length, at + SNIPPET * 2);
  return `${start > 0 ? '…' : ''}${text.slice(start, end)}${end < text.length ? '…' : ''}`;
}

function guideLines(bundle) {
  const lines = [];
  for (const guide of bundle.guides) {
    for (const section of guide.sections) {
      const add = (text, item) => lines.push({ guide, section, item, text: plainText(text) });
      add(section.title);
      section.notes.forEach((note) => add(note.text));
      for (const item of section.items) {
        add([item.text, ...item.detail].join(' '), item);
      }
    }
  }
  return lines;
}

async function loadTexts(bundle) {
  await Promise.all(
    bundle.resources
      .filter((doc) => doc.text && !texts.has(doc.id))
      .map(async (doc) => {
        try {
          const response = await fetch(doc.text);
          if (response.ok) texts.set(doc.id, await response.json());
        } catch {
          // offline and never fetched: this document is left out
        }
      }),
  );
}

function lineRow({ guide, section, item, text }, wanted, canOpen) {
  const label = el('span', { class: 'label' }, `${guide.title} · ${section.title}`);
  const body = el('span', { class: 'hit-text' }, marked(text, wanted));
  return canOpen(guide)
    ? el(
        'button',
        { class: 'row hit', type: 'button', data: { action: 'hit', guide: guide.id, section: section.id, item: item?.id } },
        label,
        body,
      )
    : el('div', { class: 'row hit' }, label, body);
}

function pageRow(doc, page, text, wanted, label) {
  return el(
    'button',
    { class: 'row hit', type: 'button', data: { action: 'page', doc: doc.id, page: String(page) } },
    el('span', { class: 'label' }, label),
    el('span', { class: 'hit-text' }, marked(snippet(text, wanted), wanted)),
  );
}

function lineHits(lines, wanted, canOpen) {
  return lines
    .filter((line) => found(line.text, wanted))
    .slice(0, MAX_LINE_HITS)
    .map((line) => lineRow(line, wanted, canOpen));
}

function pageHits(bundle, wanted) {
  return bundle.resources
    .filter((doc) => texts.has(doc.id))
    .map((doc) => {
      const pages = texts
        .get(doc.id)
        .filter(([page, text]) => page >= 1 && found(text, wanted))
        .slice(0, MAX_PAGE_HITS);
      return { doc, pages };
    })
    .filter(({ pages }) => pages.length > 0)
    .map(({ doc, pages }) =>
      el(
        'section',
        { class: 'block' },
        el('h2', {}, doc.title),
        el(
          'div',
          { class: 'rows' },
          pages.map(([page, text]) => pageRow(doc, page, text, wanted, `p.\u00a0${page}`)),
        ),
      ),
    );
}

function occurrences(text, wanted) {
  const folded = fold(text);
  let count = 0;
  for (const term of wanted) {
    for (let at = folded.indexOf(term); at >= 0; at = folded.indexOf(term, at + term.length)) {
      if (at === 0 || !/[a-z0-9]/.test(folded[at - 1])) count += 1;
    }
  }
  return count;
}

export function related(bundle, words, canOpen, skipGuide) {
  const wanted = [...new Set(words.map(fold).filter((word) => word.length > 1))];
  const perGuide = new Map();
  const lines = guideLines(bundle)
    .filter((line) => line.guide.id !== skipGuide)
    .map((line) => ({ line, score: occurrences(line.text, wanted) }))
    .filter(({ score }) => score > 0)
    .sort((a, b) => b.score - a.score)
    .filter(({ line }) => {
      const taken = perGuide.get(line.guide.id) ?? 0;
      perGuide.set(line.guide.id, taken + 1);
      return taken < 2;
    })
    .slice(0, MAX_RELATED)
    .map(({ line }) => lineRow(line, wanted, canOpen));
  const pages = loadTexts(bundle).then(() =>
    bundle.resources
      .filter((doc) => texts.has(doc.id))
      .flatMap((doc) =>
        texts.get(doc.id).map(([page, text]) => ({ doc, page, text, score: page >= 1 ? occurrences(text, wanted) : 0 })),
      )
      .filter(({ score }) => score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, MAX_RELATED)
      .map(({ doc, page, text }) => pageRow(doc, page, text, wanted, `${doc.title}, p.\u00a0${page}`)),
  );
  return { lines, pages };
}

export function renderSearch(bundle, canOpen) {
  const lines = guideLines(bundle);
  const input = el('input', {
    class: 'search-input',
    type: 'search',
    value: query,
    placeholder: 'Zoek in lijsten en documenten',
    autocomplete: 'off',
    autocapitalize: 'off',
    spellcheck: 'false',
    enterkeyhint: 'search',
    'aria-label': 'Zoeken',
  });
  const results = el('div', { class: 'results' });
  let pending = 0;

  async function update() {
    const ticket = ++pending;
    query = input.value;
    const wanted = terms(query);
    if (wanted.length === 0) {
      results.replaceChildren(el('p', { class: 'hint' }, 'Typ een woord, bijvoorbeeld boiler, AdBlue of zekering.'));
      return;
    }
    const inLists = lineHits(lines, wanted, canOpen);
    results.replaceChildren(
      el('section', { class: 'block' }, el('h2', {}, 'In de lijsten'), inLists.length ? el('div', { class: 'rows' }, inLists) : el('p', { class: 'hint' }, 'Niets gevonden.')),
      el('p', { class: 'hint loading' }, 'Documenten doorzoeken…'),
    );
    await loadTexts(bundle);
    if (ticket !== pending) return;
    const inDocuments = pageHits(bundle, wanted);
    results.lastElementChild.replaceWith(
      ...(inDocuments.length ? inDocuments : [el('p', { class: 'hint' }, 'Niets gevonden in de documenten.')]),
    );
  }

  let timer = 0;
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(update, 200);
  });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') input.blur();
  });
  update();
  return el('div', { class: 'overview search' }, el('div', { class: 'search-head' }, input), results);
}
