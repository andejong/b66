import { el } from './dom.js';

export const KEPT = 'b66-resources';

function size(bytes) {
  return `${(bytes / 1048576).toLocaleString('nl-NL', { maximumFractionDigits: 1 })} MB`;
}

function downloadName(title) {
  return `${title.replace(/ *: */g, ' - ').replace(/[\\/:*?"<>|]/g, '-')}.pdf`;
}

function card(doc) {
  return el(
    'article',
    { class: 'card doc', data: { file: doc.file } },
    el('h3', {}, doc.title),
    el('p', { class: 'lead' }, doc.about),
    el('p', { class: 'state' }, size(doc.size)),
    el(
      'div',
      { class: 'links' },
      el('a', { class: 'quiet', href: doc.file, target: '_blank', rel: 'noopener' }, 'Openen'),
      el('a', { class: 'quiet', href: doc.file, download: downloadName(doc.title) }, 'Downloaden'),
    ),
  );
}

export async function markKept(root) {
  if (!('caches' in window) || !(await caches.has(KEPT))) return;
  const cache = await caches.open(KEPT);
  for (const doc of root.querySelectorAll('.doc')) {
    if (await cache.match(doc.dataset.file, { ignoreSearch: true })) doc.querySelector('.state').append(' · ook zonder internet');
  }
}

export function renderResources(bundle) {
  return el(
    'div',
    { class: 'overview' },
    el(
      'section',
      { class: 'block' },
      el('h2', {}, 'Documenten'),
      el('p', { class: 'hint' }, 'Openen om te lezen, downloaden om op de iPad te bewaren.'),
      el('div', { class: 'cards' }, bundle.resources.map(card)),
    ),
  );
}
