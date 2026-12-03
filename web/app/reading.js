import { printButton, sectionBlock, sectionIndex } from './blocks.js';
import { el } from './dom.js';
import { inline } from './markup.js';

export function renderReading(guide, values) {
  return el(
    'div',
    { class: 'page reading' },
    sectionIndex(guide),
    el(
      'div',
      { class: 'content' },
      el('div', { class: 'round-head' }, printButton()),
      guide.lead && el('p', { class: 'lead' }, inline(guide.lead, values)),
      guide.sections.map((section) => sectionBlock(section, values, true)),
    ),
  );
}
