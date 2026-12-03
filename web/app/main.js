import { el } from './dom.js';
import { inline, refreshCalcs } from './markup.js';
import { renderOverview } from './overview.js';
import { renderReading } from './reading.js';
import { refreshRound, renderRound } from './round.js';
import { createStore, isEmpty, progress } from './store.js';

const MANUAL = 'content/manual.pdf';
const PRINT = '#/print/';
const view = document.getElementById('view');

async function hasManual() {
  try {
    const response = await fetch(MANUAL, { method: 'HEAD' });
    if (response.ok) return (response.headers.get('content-type') ?? '').includes('pdf');
  } catch {
    // offline: the copy the service worker kept still counts
  }
  try {
    return Boolean(await caches.match(MANUAL, { ignoreSearch: true }));
  } catch {
    return false;
  }
}

function app(bundle) {
  const guides = new Map(bundle.guides.map((guide) => [guide.id, guide]));
  const store = createStore(guides);
  const bar = Object.fromEntries(
    ['back', 'title', 'sub', 'progress', 'meter'].map((id) => [id, document.getElementById(id)]),
  );
  let shown = { kind: 'overview' };
  let shownHash = null;
  let overviewScroll = 0;
  let wakeLock = null;
  let waking = false;
  let manual = false;

  function values(scope, name) {
    if (shown.kind === 'print') return (scope === 'round' ? shown.round?.fields[name] : shown.shared[name]) ?? '';
    return scope === 'round' && shown.round ? store.roundField(shown.round.id, name) : store.field(name);
  }

  function snapshot() {
    const { guide, round } = shown;
    const kept = round && { name: round.name, started: round.started, finished: round.finished, ticked: round.ticked, fields: round.fields };
    return { guide: guide.id, round: kept || null, shared: store.fields() };
  }

  function printed() {
    try {
      const data = JSON.parse(decodeURIComponent(location.hash.slice(PRINT.length)));
      const guide = guides.get(data.guide);
      if (!guide) return null;
      const round = data.round && {
        id: '',
        guide: guide.id,
        name: String(data.round.name ?? ''),
        started: Number(data.round.started) || Date.now(),
        finished: Number(data.round.finished) || null,
        ticked: [data.round.ticked].flat().map(String),
        fields: { ...data.round.fields },
      };
      return { kind: 'print', guide, round: round || null, shared: { ...data.shared } };
    } catch {
      return null;
    }
  }

  async function syncWakeLock() {
    if (!('wakeLock' in navigator) || waking) return;
    const wanted = document.visibilityState === 'visible' && shown.kind !== 'overview';
    if (wanted === Boolean(wakeLock)) return;
    waking = true;
    try {
      if (wanted) {
        wakeLock = await navigator.wakeLock.request('screen');
        wakeLock.addEventListener('release', () => {
          wakeLock = null;
        });
      } else {
        await wakeLock.release();
      }
    } catch {
      wakeLock = null;
    }
    waking = false;
  }

  function route() {
    if (location.hash.startsWith(PRINT)) return printed() ?? { kind: 'overview' };
    const [, kind, id] = /^#\/(round|read)\/([\w-]+)$/.exec(location.hash) ?? [];
    const round = kind === 'round' ? store.round(id) : null;
    if (round) return { kind, round, guide: guides.get(round.guide) };
    const guide = kind === 'read' ? guides.get(id) : null;
    if (guide?.kind === 'reference') return { kind, guide };
    return { kind: 'overview' };
  }

  function setBar() {
    const { kind, guide, round } = shown;
    const counted = round ? progress(guide, round) : null;
    bar.back.hidden = kind === 'overview';
    bar.title.textContent = guide ? guide.title : 'B66';
    bar.sub.textContent = round ? round.name.trim() : guide ? '' : bundle.vehicle;
    bar.progress.textContent = counted ? `${counted.done} / ${counted.total}` : '';
    bar.meter.hidden = !counted;
    if (counted) bar.meter.firstElementChild.style.width = `${counted.total ? (100 * counted.done) / counted.total : 0}%`;
    document.body.classList.toggle('complete', Boolean(round?.finished));
    document.title = [guide?.title, round?.name.trim(), 'B66'].filter(Boolean).join(' · ');
  }

  function showOverview() {
    view.replaceChildren(renderOverview(bundle, guides, store, manual && MANUAL));
  }

  function show() {
    if (location.hash === shownHash) return;
    if (shown.kind === 'overview') overviewScroll = window.scrollY;
    if (shown.kind === 'round' && isEmpty(shown.round)) store.remove(shown.round.id);
    shown = route();
    if (shown.kind === 'overview' && !['', '#/'].includes(location.hash)) history.replaceState(null, '', '#/');
    shownHash = location.hash;
    if (shown.round) view.replaceChildren(renderRound(shown.guide, shown.round, guides, store, values));
    else if (shown.guide) view.replaceChildren(renderReading(shown.guide, values));
    else showOverview();
    if (shown.kind === 'print') {
      view.firstElementChild.classList.add('snapshot');
      setTimeout(() => window.print(), 400);
    }
    setBar();
    window.scrollTo(0, shown.kind === 'overview' ? overviewScroll : 0);
    syncWakeLock();
  }

  function go(hash, replace = false) {
    if (replace) history.replaceState(history.state, '', hash);
    else history.pushState({ inApp: true }, '', hash);
    show();
  }

  function leave() {
    if (history.state?.inApp) {
      history.back();
    } else {
      history.replaceState(null, '', '#/');
      show();
    }
  }

  function toggle(row) {
    if (shown.kind !== 'round') return;
    store.toggle(shown.round.id, row.dataset.item);
    refreshRound(view.firstElementChild, shown.guide, shown.round, guides, store);
    setBar();
  }

  function act({ action, guide, round, section }) {
    if (action === 'open') {
      go(`#/round/${round}`);
    } else if (action === 'new') {
      go(`#/round/${store.create(guide).id}`);
    } else if (action === 'read') {
      go(`#/read/${guide}`);
    } else if (action === 'jump') {
      view.querySelector(`section[data-section="${section}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else if (action === 'print') {
      const address = `${location.origin}${location.pathname}${PRINT}${encodeURIComponent(JSON.stringify(snapshot()))}`;
      if (navigator.standalone && shown.kind !== 'print') location.href = `x-safari-${address}`;
      else window.print();
    } else if (action === 'next') {
      const next = shown.guide.next;
      go(`#/round/${(store.waiting(next) ?? store.create(next, shown.round.name)).id}`, true);
    } else if (action === 'remove') {
      const ticks = shown.round.ticked.length;
      const question = `Deze lijst met ${ticks === 1 ? '1 vinkje' : `${ticks} vinkjes`} verwijderen? Dat kan niet ongedaan worden.`;
      if (ticks > 0 && !confirm(question)) return;
      store.remove(shown.round.id);
      leave();
    }
  }

  view.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-action]');
    if (trigger) {
      act(trigger.dataset);
      return;
    }
    if (event.target.closest('input')) return;
    const row = event.target.closest('.item.tick');
    if (row) toggle(row);
  });

  view.addEventListener('keydown', (event) => {
    if ((event.key === ' ' || event.key === 'Enter') && event.target.matches('.item.tick')) {
      event.preventDefault();
      toggle(event.target);
    }
  });

  view.addEventListener('input', (event) => {
    if (shown.kind === 'print') return;
    const input = event.target;
    if (input.matches('.round-name')) {
      store.rename(shown.round.id, input.value);
      setBar();
    } else if (input.matches('input.field')) {
      const { field, scope } = input.dataset;
      if (scope === 'round' && shown.round) store.setRoundField(shown.round.id, field, input.value);
      else store.setField(field, input.value);
      for (const other of view.querySelectorAll(`input.field[data-field="${field}"][data-scope="${scope}"]`)) {
        if (other !== input) other.value = input.value;
      }
      refreshCalcs(view, values);
    }
  });

  bar.back.addEventListener('click', leave);
  window.addEventListener('popstate', show);
  window.addEventListener('hashchange', show);
  document.addEventListener('visibilitychange', syncWakeLock);
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  document.getElementById('source').replaceChildren(
    inline(bundle.source, () => ''),
    ` · ${bundle.vehicle} · ${bundle.version}`,
  );
  show();
  hasManual().then((found) => {
    manual = found;
    if (found && shown.kind === 'overview') showOverview();
    if (found && navigator.serviceWorker?.controller) fetch(MANUAL).catch(() => {});
  });
}

function registerWorker() {
  if (!('serviceWorker' in navigator)) return;
  const local = ['localhost', '127.0.0.1'].includes(location.hostname);
  const developing = local && !new URLSearchParams(location.search).has('sw');
  if (developing) return;
  const updating = Boolean(navigator.serviceWorker.controller);
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (!updating) return;
    const button = document.getElementById('update');
    button.hidden = false;
    button.addEventListener('click', () => location.reload());
  });
  navigator.serviceWorker
    .register('sw.js')
    .then((registration) => {
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') registration.update().catch(() => {});
      });
    })
    .catch(console.error);
}

try {
  registerWorker();
} catch (error) {
  console.error(error);
}

try {
  const response = await fetch('content/guides.json');
  if (!response.ok) throw new Error(String(response.status));
  app(await response.json());
} catch (error) {
  console.error(error);
  view.replaceChildren(
    el('p', { class: 'failure' }, 'De lijsten konden niet geladen worden. Controleer de verbinding en open de app opnieuw.'),
  );
}
