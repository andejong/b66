import { el } from './dom.js';
import { inline, refs } from './markup.js';
import { L, TONES, W, buildModel } from './van-model.js';

const DISTANCE = 16;
const TAP = 10;
const HIT = 24;
const LIGHT = (() => {
  const [x, y, z] = [-0.33, -0.5, 0.8];
  const length = Math.hypot(x, y, z);
  return [x / length, y / length, z / length];
})();

const VIEWS = {
  '3D': [-0.65, 0.42],
  Boven: [0, Math.PI / 2],
  Links: [0, 0.08],
  Rechts: [Math.PI, 0.08],
  Achter: [-Math.PI / 2, 0.15],
};

const parsed = new Map();

function shade(hex, factor) {
  if (!parsed.has(hex)) {
    const value = parseInt(hex.slice(1), 16);
    parsed.set(hex, [(value >> 16) & 255, (value >> 8) & 255, value & 255]);
  }
  const [r, g, b] = parsed.get(hex);
  return `rgb(${Math.round(r * factor)},${Math.round(g * factor)},${Math.round(b * factor)})`;
}

function itemsWithPlace(guide) {
  return guide.sections.flatMap((section) => section.items.filter((item) => item.at).map((item) => ({ item, section })));
}

export function markerNumbers(guide) {
  return new Map(itemsWithPlace(guide).map(({ item }, index) => [item.id, index + 1]));
}

function name(text) {
  return text.split(':')[0].replace(/\*\*/g, '').trim();
}

export function renderVan(guide, more) {
  const places = itemsWithPlace(guide);
  const { faces, lines } = buildModel();
  const canvas = el('canvas', { class: 'van-canvas', 'aria-label': 'De camper in 3D met de onderdelen als genummerde punten' });
  const info = el('div', { class: 'van-info' });
  const buttons = Object.keys(VIEWS).map((label) =>
    el('button', { class: 'quiet', type: 'button', data: { view: label } }, label),
  );
  const figure = el(
    'figure',
    { class: 'van3d' },
    el('div', { class: 'van-views' }, buttons),
    canvas,
    el('figcaption', { class: 'hint' }, 'Sleep om te draaien, knijp om te zoomen, tik op een nummer.'),
    info,
  );

  let [yaw, pitch] = VIEWS['3D'];
  let zoom = 1;
  let selected = null;
  let projected = [];
  let frame = 0;
  const pointers = new Map();
  let gesture = null;

  function palette() {
    return TONES[matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'];
  }

  function transform([x, y, z]) {
    const px = x - L / 2;
    const py = y - W / 2;
    const pz = z - 1.3;
    const x1 = px * Math.cos(yaw) - py * Math.sin(yaw);
    const y1 = px * Math.sin(yaw) + py * Math.cos(yaw);
    const depth = y1 * Math.cos(pitch) - pz * Math.sin(pitch);
    const up = y1 * Math.sin(pitch) + pz * Math.cos(pitch);
    return [x1, up, depth];
  }

  function facing([nx, ny, nz]) {
    const y1 = nx * Math.sin(yaw) + ny * Math.cos(yaw);
    return y1 * Math.cos(pitch) - nz * Math.sin(pitch) < 0;
  }

  function draw() {
    frame = 0;
    const ratio = window.devicePixelRatio || 1;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
    }
    const context = canvas.getContext('2d');
    const colors = palette();
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    context.lineJoin = 'round';
    const scale = Math.min(width / 6.6, height / 4.2) * zoom;
    const project = (point) => {
      const [x, up, depth] = transform(point);
      const factor = DISTANCE / (DISTANCE + depth);
      return { x: width / 2 + x * scale * factor, y: height / 2 - up * scale * factor, depth };
    };

    const drawn = [];
    for (const face of faces) {
      const toward = facing(face.normal);
      if (face.solid && !toward) continue;
      const points = face.points.map(project);
      const depth = points.reduce((sum, point) => sum + point.depth, 0) / points.length;
      drawn.push({ face, points, toward, depth: face.ground ? 1e6 + depth : depth });
    }
    drawn.sort((a, b) => b.depth - a.depth);
    for (const { face, points, toward } of drawn) {
      context.beginPath();
      points.forEach((point, index) => (index ? context.lineTo(point.x, point.y) : context.moveTo(point.x, point.y)));
      context.closePath();
      const light = 0.58 + 0.42 * Math.max(0, face.normal[0] * LIGHT[0] + face.normal[1] * LIGHT[1] + face.normal[2] * LIGHT[2]);
      context.globalAlpha = face.hull ? (toward ? 0.08 : 0.17) : face.alpha ?? 1;
      context.fillStyle = shade(colors[face.tone], face.hull || face.decal ? 1 : light);
      context.fill();
      if (face.cap && face.solid) {
        context.globalAlpha = 0.55;
        context.strokeStyle = colors.line;
        context.lineWidth = 0.6;
        context.stroke();
      }
      context.globalAlpha = 1;
    }
    context.strokeStyle = colors.line;
    context.lineWidth = 1;
    for (const line of lines) {
      context.beginPath();
      line.map(project).forEach((point, index) => (index ? context.lineTo(point.x, point.y) : context.moveTo(point.x, point.y)));
      context.stroke();
    }

    projected = places
      .map((place, index) => ({ ...project(place.item.at), place, number: index + 1 }))
      .sort((a, b) => b.depth - a.depth);
    for (const marker of projected) {
      const active = selected === marker.place.item.id;
      const radius = active ? 15 : 11;
      context.beginPath();
      context.arc(marker.x, marker.y, radius, 0, Math.PI * 2);
      context.fillStyle = colors.marker;
      context.globalAlpha = active || !selected ? 1 : 0.55;
      context.fill();
      context.lineWidth = 2;
      context.strokeStyle = colors.markerText;
      context.stroke();
      context.fillStyle = colors.markerText;
      context.font = `600 ${active ? 14 : 12}px -apple-system, "Segoe UI", system-ui, sans-serif`;
      context.textAlign = 'center';
      context.textBaseline = 'middle';
      context.fillText(String(marker.number), marker.x, marker.y + 0.5);
      context.globalAlpha = 1;
    }
    const active = projected.find((marker) => marker.place.item.id === selected);
    if (active) {
      const text = name(active.place.item.text);
      context.font = '600 14px -apple-system, "Segoe UI", system-ui, sans-serif';
      const textWidth = context.measureText(text).width;
      const left = Math.min(Math.max(active.x - textWidth / 2 - 8, 4), width - textWidth - 20);
      const top = active.y - 46 < 4 ? active.y + 20 : active.y - 46;
      context.fillStyle = colors.labelBack;
      context.fillRect(left, top, textWidth + 16, 26);
      context.fillStyle = colors.label;
      context.textAlign = 'left';
      context.fillText(text, left + 8, top + 13.5);
    }
  }

  function redraw() {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function showInfo() {
    const found = places.find(({ item }) => item.id === selected);
    if (!found) {
      info.replaceChildren(el('p', { class: 'hint' }, `${places.length} onderdelen. Tik op een nummer, of op een regel hieronder.`));
      return;
    }
    const { item, section } = found;
    const title = name(item.text);
    const links = more ? more(item.find ?? [title]) : null;
    const pages = el('div', { class: 'rows van-links' }, el('p', { class: 'hint' }, 'Documenten doorzoeken…'));
    const none = () => el('p', { class: 'hint' }, 'Niets gevonden.');
    info.replaceChildren(
      el('p', { class: 'van-section' }, section.title),
      el('p', { class: 'van-text' }, inline(item.text, () => '')),
      ...item.detail.map((line) => el('p', { class: 'van-detail' }, inline(line, () => ''))),
      item.refs.length > 0 && el('p', { class: 'van-sources' }, 'Bron: ', refs(item.refs)),
      links && el('h4', { class: 'van-more' }, `Meer over: ${title}`),
      links && el('p', { class: 'van-label' }, 'In de lijsten'),
      links && (links.lines.length ? el('div', { class: 'rows van-links' }, links.lines) : none()),
      links && el('p', { class: 'van-label' }, 'In de documenten'),
      links && pages,
    );
    links?.pages.then((rows) => {
      if (selected === item.id) pages.replaceChildren(...(rows.length ? rows : [none()]));
    });
  }

  function select(id) {
    selected = places.some(({ item }) => item.id === id) ? id : null;
    showInfo();
    redraw();
  }

  function setView(label) {
    [yaw, pitch] = VIEWS[label];
    zoom = 1;
    redraw();
  }

  function pinchDistance() {
    const [a, b] = [...pointers.values()];
    return b ? Math.hypot(a.x - b.x, a.y - b.y) : 0;
  }

  canvas.addEventListener('pointerdown', (event) => {
    canvas.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    gesture = { moved: 0, distance: pinchDistance(), zoom };
  });

  canvas.addEventListener('pointermove', (event) => {
    const last = pointers.get(event.pointerId);
    if (!last || !gesture) return;
    const dx = event.clientX - last.x;
    const dy = event.clientY - last.y;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    gesture.moved += Math.abs(dx) + Math.abs(dy);
    if (pointers.size > 1) {
      if (gesture.distance) zoom = Math.min(4, Math.max(0.6, (gesture.zoom * pinchDistance()) / gesture.distance));
    } else {
      yaw -= dx * 0.01;
      pitch = Math.min(Math.PI / 2, Math.max(-0.2, pitch + dy * 0.01));
    }
    redraw();
  });

  function release(event) {
    const tap = gesture && gesture.moved < TAP && pointers.size === 1;
    pointers.delete(event.pointerId);
    if (pointers.size === 0) {
      if (tap) {
        const rect = canvas.getBoundingClientRect();
        const x = event.clientX - rect.left;
        const y = event.clientY - rect.top;
        const hit = [...projected].reverse().find((marker) => Math.hypot(marker.x - x, marker.y - y) < HIT);
        select(hit ? hit.place.item.id : null);
      }
      gesture = null;
    } else {
      gesture = { moved: TAP, distance: pinchDistance(), zoom };
    }
  }

  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  canvas.addEventListener(
    'wheel',
    (event) => {
      event.preventDefault();
      zoom = Math.min(4, Math.max(0.6, zoom * (event.deltaY < 0 ? 1.1 : 0.9)));
      redraw();
    },
    { passive: false },
  );
  figure.addEventListener('click', (event) => {
    const button = event.target.closest('[data-view]');
    if (button) setView(button.dataset.view);
  });
  new ResizeObserver(redraw).observe(canvas);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redraw);

  figure.select = (id) => {
    select(id);
    figure.scrollIntoView({ block: 'start' });
  };
  showInfo();
  redraw();
  return figure;
}
