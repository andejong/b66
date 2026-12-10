import { el } from './dom.js';

let dialog = null;
let current = null;

function pdfAddress(doc, page) {
  return `${doc.file}#page=${page + doc.offset}`;
}

function step(direction) {
  const { doc, page } = current;
  const next = doc.pages[doc.pages.indexOf(page) + direction];
  if (next !== undefined) showPage(doc, next);
}

function build() {
  dialog = el(
    'dialog',
    { class: 'viewer', 'aria-label': 'Bladzijde uit een document' },
    el(
      'div',
      { class: 'viewer-bar' },
      el('p', { class: 'viewer-title' }),
      el(
        'div',
        { class: 'viewer-actions' },
        el('button', { class: 'quiet', type: 'button', data: { step: '-1' } }, 'Vorige'),
        el('button', { class: 'quiet', type: 'button', data: { step: '1' } }, 'Volgende'),
        el('a', { class: 'quiet', target: '_blank', rel: 'noopener' }, 'Pdf openen'),
        el('button', { class: 'primary', type: 'button', data: { close: '' } }, 'Sluiten'),
      ),
    ),
    el('div', { class: 'viewer-page' }, el('img', { alt: '' })),
  );
  dialog.addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (button?.dataset.step) step(Number(button.dataset.step));
    else if (button && 'close' in button.dataset) dialog.close();
    else if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener('close', () => document.body.classList.remove('viewing'));
  document.body.append(dialog);
}

export function showPage(doc, page) {
  if (!dialog) build();
  current = { doc, page };
  const index = doc.pages.indexOf(page);
  dialog.querySelector('.viewer-title').textContent = `${doc.title}, p. ${page}`;
  dialog.querySelector('[data-step="-1"]').disabled = index <= 0;
  dialog.querySelector('[data-step="1"]').disabled = index >= doc.pages.length - 1;
  dialog.querySelector('a').href = pdfAddress(doc, page);
  const image = dialog.querySelector('img');
  image.src = `resources/pages/${doc.id}/${page}.jpg`;
  image.alt = `${doc.title}, bladzijde ${page}`;
  dialog.querySelector('.viewer-page').scrollTo(0, 0);
  if (!dialog.open) {
    document.body.classList.add('viewing');
    dialog.showModal();
  }
}

export function openPage(doc, page) {
  if (doc.pages.includes(page)) showPage(doc, page);
  else window.open(pdfAddress(doc, page), '_blank', 'noopener');
}
