const KEY = 'b66.v2';
const OLD_KEY = 'b66.v1';
const ROUND_FIELD = /\{~([a-z0-9_]+)/g;

function read(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
}

function record(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
}

function tidy(saved) {
  if (typeof record(saved).guide !== 'string' || !Array.isArray(saved.ticked)) return null;
  const started = Number(saved.started) || Date.now();
  const finished = Number(saved.finished) || null;
  return {
    id: typeof saved.id === 'string' ? saved.id : '',
    guide: saved.guide,
    name: typeof saved.name === 'string' ? saved.name : '',
    started,
    updated: Number(saved.updated) || finished || started,
    finished,
    ticked: saved.ticked.filter((id) => typeof id === 'string'),
    fields: { ...record(saved.fields) },
  };
}

function freshId(taken) {
  let id = '';
  while (!id || taken.has(id)) id = Math.random().toString(36).slice(2, 10);
  return id;
}

export function tickIds(guide) {
  return guide.sections.flatMap((section) => section.items.filter((item) => item.tick).map((item) => item.id));
}

export function progress(guide, round) {
  const ids = tickIds(guide);
  return { done: ids.filter((id) => round.ticked.includes(id)).length, total: ids.length };
}

export function isEmpty(round) {
  return !round.name.trim() && round.ticked.length === 0 && !Object.values(round.fields).some(Boolean);
}

export function createStore(guides) {
  const current = read(KEY);
  const old = current ? null : read(OLD_KEY);
  const saved = record(current ?? old);
  const list = Array.isArray(saved.rounds) ? saved.rounds : Array.isArray(saved.runs) ? saved.runs : [];
  const state = { rounds: list.map(tidy).filter(Boolean), fields: { ...record(saved.fields) } };

  const taken = new Set();
  for (const round of state.rounds) {
    if (!round.id || taken.has(round.id)) round.id = freshId(taken);
    taken.add(round.id);
  }

  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
      return true;
    } catch {
      return false;
    }
  }

  if (old) {
    const moved = new Set();
    for (const round of state.rounds) {
      const text = JSON.stringify(guides.get(round.guide) ?? null);
      for (const [, name] of text.matchAll(ROUND_FIELD)) {
        if (!state.fields[name]) continue;
        round.fields[name] = state.fields[name];
        moved.add(name);
      }
    }
    for (const name of moved) delete state.fields[name];
    if (save()) localStorage.removeItem(OLD_KEY);
  }

  const known = (round) => guides.get(round.guide)?.kind === 'checklist';
  const find = (id) => state.rounds.find((round) => round.id === id && known(round));

  function touch(round) {
    round.updated = Date.now();
    save();
  }

  return {
    rounds: () => state.rounds.filter(known),
    round: find,
    waiting: (guideId) =>
      state.rounds.filter((round) => round.guide === guideId && !round.finished).sort((a, b) => b.updated - a.updated)[0],
    create(guideId, name = '') {
      const now = Date.now();
      const id = freshId(new Set(state.rounds.map((round) => round.id)));
      const round = { id, guide: guideId, name, started: now, updated: now, finished: null, ticked: [], fields: {} };
      state.rounds.push(round);
      save();
      return round;
    },
    remove(id) {
      state.rounds = state.rounds.filter((round) => round.id !== id);
      save();
    },
    rename(id, name) {
      const round = find(id);
      if (!round) return;
      round.name = name;
      touch(round);
    },
    toggle(id, itemId) {
      const round = find(id);
      if (!round) return;
      round.ticked = round.ticked.includes(itemId)
        ? round.ticked.filter((other) => other !== itemId)
        : [...round.ticked, itemId];
      const { done, total } = progress(guides.get(round.guide), round);
      if (total === 0 || done < total) round.finished = null;
      else round.finished ??= Date.now();
      touch(round);
    },
    fields: () => ({ ...state.fields }),
    field: (name) => state.fields[name] ?? '',
    setField(name, value) {
      state.fields[name] = value;
      save();
    },
    roundField: (id, name) => find(id)?.fields[name] ?? '',
    setRoundField(id, name, value) {
      const round = find(id);
      if (!round) return;
      round.fields[name] = value;
      touch(round);
    },
  };
}
