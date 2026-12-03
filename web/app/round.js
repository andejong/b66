import { printButton, sectionBlock, sectionIndex } from './blocks.js';
import { el } from './dom.js';
import { inline } from './markup.js';
import { progress } from './store.js';
import { moment } from './time.js';

function footer(guide, round, guides, store) {
  const remove = el('button', { class: 'quiet', type: 'button', data: { action: 'remove' } }, 'Deze lijst verwijderen');
  if (!round.finished) {
    const { done, total } = progress(guide, round);
    const open = total - done;
    return [el('p', { class: 'open' }, open === 1 ? 'Nog 1 regel open.' : `Nog ${open} regels open.`), remove];
  }
  const next = guide.next ? guides.get(guide.next) : null;
  return [
    el('p', { class: 'done' }, `Alles afgevinkt, ${moment(round.finished)}.`),
    next?.kind === 'checklist' &&
      el(
        'button',
        { class: 'primary', type: 'button', data: { action: 'next' } },
        store.waiting(next.id) ? `Verder met: ${next.title}` : `Start: ${next.title}`,
      ),
    remove,
  ];
}

export function refreshRound(page, guide, round, guides, store) {
  const ticked = new Set(round.ticked);
  for (const row of page.querySelectorAll('.item.tick')) {
    row.setAttribute('aria-checked', String(ticked.has(row.dataset.item)));
  }
  for (const section of guide.sections) {
    const ids = section.items.filter((item) => item.tick).map((item) => item.id);
    const done = ids.filter((id) => ticked.has(id)).length;
    for (const count of page.querySelectorAll(`[data-section="${section.id}"] .count`)) {
      count.textContent = ids.length ? `${done}/${ids.length}` : '';
    }
    page.querySelector(`.jump[data-section="${section.id}"]`).classList.toggle('full', ids.length > 0 && done === ids.length);
  }
  page.querySelector('.when').textContent = round.finished
    ? `afgerond ${moment(round.finished)}`
    : `gestart ${moment(round.started)}`;
  page.querySelector('.round-foot').replaceChildren(...footer(guide, round, guides, store).filter(Boolean));
}

export function renderRound(guide, round, guides, store, values) {
  const page = el(
    'div',
    { class: 'page' },
    sectionIndex(guide),
    el(
      'div',
      { class: 'content' },
      el(
        'div',
        { class: 'round-head' },
        el('input', {
          class: 'round-name',
          type: 'text',
          value: round.name,
          maxlength: '40',
          placeholder: 'Naam, bijvoorbeeld Zomer 2027',
          autocomplete: 'off',
          'aria-label': 'Naam van deze lijst',
        }),
        el('p', { class: 'when' }),
        printButton(),
      ),
      guide.lead && el('p', { class: 'lead' }, inline(guide.lead, values)),
      guide.sections.map((section) => sectionBlock(section, values)),
      el('footer', { class: 'round-foot' }),
    ),
  );
  refreshRound(page, guide, round, guides, store);
  return page;
}
