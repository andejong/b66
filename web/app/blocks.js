import { el } from './dom.js';
import { inline, refs } from './markup.js';

function itemRow(item, values, step, number) {
  const body = el(
    'div',
    { class: 'body' },
    el('span', { class: 'text' }, inline(item.text, values)),
    item.optional && el('span', { class: 'tag' }, 'indien aanwezig'),
    refs(item.refs),
    item.detail.length > 0 &&
      el(
        'div',
        { class: 'detail' },
        item.detail.map((line) => el('div', {}, inline(line, values))),
      ),
  );
  if (number) {
    return el(
      'div',
      { class: 'item place', role: 'button', tabindex: '0', data: { action: 'locate', item: item.id } },
      el('span', { class: 'pin', 'aria-hidden': 'true' }, String(number)),
      body,
    );
  }
  if (!item.tick) return el('div', { class: 'item bullet' }, el('span', { class: 'dot', 'aria-hidden': 'true' }), body);
  if (step) return el('div', { class: 'item step' }, el('span', { class: 'step-number' }, String(step)), body);
  return el(
    'div',
    { class: 'item tick', role: 'checkbox', 'aria-checked': 'false', tabindex: '0', data: { item: item.id } },
    el('span', { class: 'box', 'aria-hidden': 'true' }),
    body,
  );
}

export function sectionBlock(section, values, steps = false, numbers = new Map()) {
  let step = 0;
  return el(
    'section',
    {
      class: ['section', section.info && 'info', section.wide && 'wide'].filter(Boolean).join(' '),
      data: { section: section.id },
    },
    el(
      'h3',
      {},
      !steps && section.number !== null && el('span', { class: 'num' }, String(section.number)),
      el('span', { class: 'name' }, section.title),
      el('span', { class: 'count' }),
    ),
    section.notes.map((note) => el('p', { class: 'note' }, inline(note.text, values), refs(note.refs))),
    el(
      'div',
      { class: 'items' },
      section.items.map((item) => itemRow(item, values, steps && item.tick ? ++step : 0, numbers.get(item.id))),
    ),
  );
}

export function sourcesButton() {
  return el('button', { class: 'quiet sources', type: 'button', 'aria-pressed': 'false', data: { action: 'sources' } }, 'Bronnen tonen');
}

export function printButton() {
  return el('button', { class: 'quiet print', type: 'button', data: { action: 'print' } }, 'Print of pdf');
}

export function pageActions() {
  return el('div', { class: 'page-actions' }, sourcesButton(), printButton());
}

export function sectionIndex(guide) {
  return el(
    'nav',
    { class: 'index', 'aria-label': 'Onderdelen' },
    guide.sections.map((section) =>
      el(
        'button',
        { class: 'jump', type: 'button', data: { action: 'jump', section: section.id } },
        el('span', { class: 'name' }, section.title),
        el('span', { class: 'count' }),
      ),
    ),
  );
}
