import { el } from './dom.js';

const TOKEN = /\*\*(.+?)\*\*|\{([=~])([a-z0-9_]+)(?::(\d+))?\}|\{calc ([^{}]*)\}|_{3,}|\[ \]/g;
const DEFAULT_FIELD_WIDTH = 6;

function plain(text) {
  return text.replace(/p\. (\d)/g, 'p. $1');
}

function field(scope, name, width, values) {
  return el('input', {
    class: 'field',
    type: 'text',
    value: values(scope, name),
    size: width,
    data: { field: name, scope },
    autocomplete: 'off',
    autocapitalize: 'off',
    spellcheck: 'false',
    'aria-label': 'invulveld',
  });
}

function amount(text) {
  let digits = text.replace(/\s/g, '');
  if (/^\d{1,3}(\.\d{3})+(,\d+)?$/.test(digits)) digits = digits.replaceAll('.', '');
  digits = digits.replace(',', '.');
  return /^\d+(\.\d+)?$/.test(digits) ? Number(digits) : NaN;
}

function total(expression, values) {
  let sum = 0;
  let sign = 1;
  for (const part of expression.split(' ')) {
    if (part === '+' || part === '-') {
      sign = part === '+' ? 1 : -1;
    } else if (part[0] === '=' || part[0] === '~') {
      sum += sign * amount(values(part[0] === '~' ? 'round' : 'shared', part.slice(1)));
    } else {
      sum += sign * Number(part);
    }
  }
  return sum;
}

function showCalc(node, values) {
  const sum = total(node.dataset.calc, values);
  const known = !Number.isNaN(sum);
  node.textContent = known ? sum.toLocaleString('nl-NL', { maximumFractionDigits: 1 }).replace('-', '−') : '…';
  node.classList.toggle('over', known && sum < 0);
}

export function refreshCalcs(root, values) {
  for (const node of root.querySelectorAll('output.calc')) showCalc(node, values);
}

export function inline(text, values) {
  const out = document.createDocumentFragment();
  let last = 0;
  for (const match of text.matchAll(TOKEN)) {
    out.append(plain(text.slice(last, match.index)));
    if (match[1] !== undefined) {
      out.append(el('strong', {}, inline(match[1], values)));
    } else if (match[3] !== undefined) {
      const scope = match[2] === '~' ? 'round' : 'shared';
      out.append(field(scope, match[3], Number(match[4] ?? DEFAULT_FIELD_WIDTH), values));
    } else if (match[5] !== undefined) {
      const node = el('output', { class: 'calc', data: { calc: match[5] } });
      showCalc(node, values);
      out.append(node);
    } else if (match[0].startsWith('_')) {
      out.append(el('span', { class: 'blank' }));
    } else {
      out.append(el('span', { class: 'mini-box' }));
    }
    last = match.index + match[0].length;
  }
  out.append(plain(text.slice(last)));
  return out;
}

export function plainText(text) {
  return plain(text.replace(TOKEN, (match, bold) => bold ?? (match === '[ ]' ? '' : '…')));
}

export function refs(pages) {
  return pages.length ? el('span', { class: 'ref' }, `p. ${pages.join(', ')}`) : null;
}
