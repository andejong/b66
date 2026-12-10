import { el } from './dom.js';
import { inline, plainText } from './markup.js';
import { progress, tickIds } from './store.js';
import { day } from './time.js';

function describe(round) {
  const name = round.name.trim();
  const dated = round.finished ? `afgerond ${day(round.finished)}` : `gestart ${day(round.started)}`;
  return name ? `${name} · ${dated}` : dated;
}

function block(title, ...children) {
  return el('section', { class: 'block' }, el('h2', {}, title), children);
}

function runningRow(guide, round) {
  const { done, total } = progress(guide, round);
  return el(
    'button',
    { class: 'row', type: 'button', data: { action: 'open', round: round.id } },
    el('strong', {}, guide.title),
    el('span', { class: 'label' }, describe(round)),
    el('span', { class: 'progress' }, `${done} / ${total}`),
    el('span', { class: 'meter' }, el('span', { style: `width: ${total ? (100 * done) / total : 0}%` })),
  );
}

function listCard(guide, rounds) {
  const own = rounds.filter((round) => round.guide === guide.id);
  const finished = own.filter((round) => round.finished).sort((a, b) => b.finished - a.finished);
  const running = own.length - finished.length;
  const size = `${tickIds(guide).length} regels`;
  return el(
    'article',
    { class: 'card' },
    el('h3', {}, guide.title),
    guide.lead && el('p', { class: 'lead' }, plainText(guide.lead)),
    el('p', { class: 'state' }, running ? `${size} · ${running === 1 ? '1 loopt nog' : `${running} lopen nog`}` : size),
    el('button', { class: 'primary', type: 'button', data: { action: 'new', guide: guide.id } }, 'Nieuwe starten'),
    finished.length > 0 &&
      el(
        'details',
        { class: 'history' },
        el('summary', {}, `Afgerond: ${finished.length}`),
        el(
          'div',
          { class: 'rows' },
          finished.map((round) =>
            el(
              'button',
              { class: 'row', type: 'button', data: { action: 'open', round: round.id } },
              el('span', { class: 'label' }, describe(round)),
            ),
          ),
        ),
      ),
  );
}

function change(entry) {
  return el(
    'div',
    { class: 'change' },
    el('strong', {}, entry.date),
    el(
      'ul',
      {},
      entry.lines.map((line) => el('li', {}, line)),
    ),
  );
}

function readingCard(guide) {
  return el(
    'button',
    { class: 'card', type: 'button', data: { action: 'read', guide: guide.id } },
    el('strong', {}, guide.title),
    guide.lead && el('span', { class: 'lead' }, plainText(guide.lead)),
    el('span', { class: 'state' }, `${guide.sections.length} onderdelen`),
  );
}

export function renderOverview(bundle, guides, store) {
  const rounds = store.rounds();
  const running = rounds.filter((round) => !round.finished).sort((a, b) => b.updated - a.updated);
  const lists = bundle.guides.filter((guide) => guide.kind === 'checklist');
  const pages = bundle.guides.filter((guide) => guide.kind === 'reference');
  return el(
    'div',
    { class: 'overview' },
    el('button', { class: 'search-open', type: 'button', data: { action: 'search' } }, 'Zoek in lijsten en documenten'),
    running.length > 0 &&
      block(
        'Verder met',
        el(
          'div',
          { class: 'rows' },
          running.map((round) => runningRow(guides.get(round.guide), round)),
        ),
      ),
    block(
      'Nieuwe lijst starten',
      el('p', { class: 'hint' }, 'Een gestarte lijst blijft bewaard tot je hem verwijdert. Je kunt er later mee verder.'),
      el(
        'div',
        { class: 'cards' },
        lists.map((guide) => listCard(guide, rounds)),
      ),
    ),
    pages.length > 0 && block('Naslag', el('div', { class: 'cards' }, pages.map(readingCard))),
    bundle.resources.length > 0 &&
      block(
        'Documenten',
        el(
          'div',
          { class: 'links' },
          el(
            'button',
            { class: 'quiet', type: 'button', data: { action: 'documents' } },
            `Alle documenten (${bundle.resources.length})`,
          ),
        ),
        el(
          'p',
          { class: 'hint' },
          'De gebruiksaanwijzing van Bürstner, de technische gegevens en stukken over de Fiat Ducato, om te openen of te downloaden.',
        ),
      ),
    bundle.changes.length > 0 &&
      block(
        'Wat is er nieuw',
        change(bundle.changes[0]),
        bundle.changes.length > 1 &&
          el('details', { class: 'history' }, el('summary', {}, 'Eerdere versies'), bundle.changes.slice(1).map(change)),
      ),
    el('p', { class: 'about' }, `${bundle.vehicle} · ${bundle.version}`),
    el(
      'p',
      { class: 'about' },
      inline(bundle.source, () => ''),
    ),
  );
}
