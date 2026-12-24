import { el } from './dom.js';
import { inline, refreshCalcs, useDocuments } from './markup.js';
import { renderOverview } from './overview.js';
import { renderReading } from './reading.js';
import { markKept, renderResources } from './resources.js';
import { related, renderSearch } from './search.js';
import { openPage } from './viewer.js';
import { refreshRound, renderRound } from './round.js';
import { createStore, isEmpty, progress } from './store.js';

const PRINT = '#/print/';
const RESOURCES = '#/resources';
const SOURCES = 'b66.sources';
const SEARCH = '#/search';
const view = document.getElementById('view');

function app(bundle) {
  useDocuments(bundle.resources);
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
  let sourcesShown = false;
  try {
    sourcesShown = localStorage.getItem(SOURCES) === 'shown';
  } catch {
    // no storage: sources stay hidden
  }

  function showSources() {
    document.body.classList.toggle('show-sources', sourcesShown);
    for (const button of view.querySelectorAll('[data-action="sources"]')) {
      button.textContent = sourcesShown ? 'Bronnen verbergen' : 'Bronnen tonen';
      button.setAttribute('aria-pressed', String(sourcesShown));
    }
  }

  function canOpen(guide) {
    return guide.kind === 'reference' || Boolean(store.waiting(guide.id));
  }

  function more(words) {
    return related(bundle, words, canOpen, shown.guide?.id);
  }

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
    const wanted = document.visibilityState === 'visible' && ['round', 'read'].includes(shown.kind);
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
    if (location.hash === RESOURCES) return { kind: 'resources' };
    if (location.hash === SEARCH) return { kind: 'search' };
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
    const named = { resources: 'Documenten', search: 'Zoeken' }[kind];
    bar.title.textContent = guide ? guide.title : named ?? 'B66';
    bar.sub.textContent = round ? round.name.trim() : kind === 'overview' ? bundle.vehicle : '';
    bar.progress.textContent = counted ? `${counted.done} / ${counted.total}` : '';
    bar.meter.hidden = !counted;
    if (counted) bar.meter.firstElementChild.style.width = `${counted.total ? (100 * counted.done) / counted.total : 0}%`;
    document.body.classList.toggle('complete', Boolean(round?.finished));
    document.title = [guide?.title ?? named, round?.name.trim(), 'B66']
      .filter(Boolean)
      .join(' · ');
  }

  function show() {
    if (location.hash === shownHash) return;
    if (shown.kind === 'overview') overviewScroll = window.scrollY;
    if (shown.kind === 'round' && isEmpty(shown.round)) store.remove(shown.round.id);
    shown = route();
    if (shown.kind === 'overview' && !['', '#/'].includes(location.hash)) history.replaceState(null, '', '#/');
    shownHash = location.hash;
    if (shown.round) view.replaceChildren(renderRound(shown.guide, shown.round, guides, store, values));
    else if (shown.guide) view.replaceChildren(renderReading(shown.guide, values, more));
    else if (shown.kind === 'resources') view.replaceChildren(renderResources(bundle));
    else if (shown.kind === 'search') view.replaceChildren(renderSearch(bundle, canOpen));
    else view.replaceChildren(renderOverview(bundle, guides, store));
    if (shown.kind === 'resources') markKept(view).catch(() => {});
    showSources();
    if (shown.kind === 'search') view.querySelector('.search-input').focus();
    if (shown.kind === 'print') {
      view.firstElementChild.classList.add('snapshot');
      view.prepend(
        el(
          'p',
          { class: 'snapshot-note' },
          'Afdrukkopie in Safari. Klaar met printen of opslaan? Sluit dit tabblad en ga terug naar de B66-app; daar staat je lijst.',
        ),
      );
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

  function openHit(guideId, sectionId, itemId) {
    const guide = guides.get(guideId);
    const round = guide.kind === 'checklist' ? store.waiting(guide.id) : null;
    if (guide.kind === 'checklist' && !round) return;
    go(round ? `#/round/${round.id}` : `#/read/${guide.id}`);
    const van = view.querySelector('.van3d');
    if (van && itemId && guide.sections.some((section) => section.items.some((item) => item.id === itemId && item.at))) {
      van.select(itemId);
    } else {
      view.querySelector(`section[data-section="${sectionId}"]`)?.scrollIntoView({ block: 'start' });
    }
  }

  function act({ action, guide, round, section, doc, page, item }) {
    if (action === 'open') {
      go(`#/round/${round}`);
    } else if (action === 'new') {
      go(`#/round/${store.create(guide).id}`);
    } else if (action === 'read') {
      go(`#/read/${guide}`);
    } else if (action === 'documents') {
      go(RESOURCES);
    } else if (action === 'search') {
      go(SEARCH);
    } else if (action === 'hit') {
      openHit(guide, section, item);
    } else if (action === 'locate') {
      view.querySelector('.van3d')?.select(item);
    } else if (action === 'page') {
      const found = bundle.resources.find((entry) => entry.id === doc);
      if (found) openPage(found, Number(page));
    } else if (action === 'sources') {
      sourcesShown = !sourcesShown;
      try {
        localStorage.setItem(SOURCES, sourcesShown ? 'shown' : 'hidden');
      } catch {
        // the switch still works for this visit
      }
      showSources();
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
    } else if ((event.key === ' ' || event.key === 'Enter') && event.target.matches('.item.place')) {
      event.preventDefault();
      act(event.target.dataset);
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
  if (navigator.serviceWorker?.controller) {
    for (const doc of bundle.resources) {
      if (doc.offline) fetch(doc.file).catch(() => {});
      if (doc.text) fetch(doc.text).catch(() => {});
    }
  }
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
