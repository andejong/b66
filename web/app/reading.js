import { pageActions, sectionBlock, sectionIndex } from './blocks.js';
import { el } from './dom.js';
import { inline } from './markup.js';
import { markerNumbers, renderVan } from './van3d.js';

export function renderReading(guide, values, more) {
  const numbers = markerNumbers(guide);
  return el(
    'div',
    { class: 'page reading' },
    sectionIndex(guide),
    el(
      'div',
      { class: 'content' },
      el('div', { class: 'round-head' }, pageActions()),
      guide.lead && el('p', { class: 'lead' }, inline(guide.lead, values)),
      numbers.size > 0 && renderVan(guide, more),
      guide.sections.map((section) => sectionBlock(section, values, true, numbers)),
    ),
  );
}
