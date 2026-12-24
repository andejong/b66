export const L = 5.99;
export const W = 2.05;
const FLOOR = 0.5;
const ROOF = 2.6;
const UNDER = 0.35;

export const TONES = {
  light: {
    body: '#c4c8c7', glass: '#2e3b46', floor: '#cfc6b4', cab: '#4d545b', seat: '#d6cab8', seatBase: '#6f757b',
    wood: '#b08657', bath: '#a6cbde', toilet: '#f2f2ef', cabinet: '#e4ddd0', counter: '#8f7051', fridge: '#eef2f4',
    steel: '#b4bcc2', hob: '#2a2d31', bed: '#e9dfcd', duvet: '#f6f2ea', pillow: '#d5c7ae', storage: '#d6d0c2',
    roof: '#d3d7d8', awning: '#5f6468', tyre: '#232323', hub: '#a2a9ae', lamp: '#f2eedb', line: 'rgba(38,43,48,0.55)',
    marker: '#1f4f7a', markerText: '#ffffff', label: '#1b1c1a', labelBack: 'rgba(255,255,255,0.93)',
  },
  dark: {
    body: '#8f9594', glass: '#1b242c', floor: '#4a4740', cab: '#2f3439', seat: '#8f8677', seatBase: '#3b4045',
    wood: '#8a6a45', bath: '#4f7d93', toilet: '#c9c9c6', cabinet: '#6d665b', counter: '#6b5440', fridge: '#aab7bf',
    steel: '#7e878d', hob: '#151719', bed: '#8b8070', duvet: '#a8a091', pillow: '#7f735f', storage: '#4b4a44',
    roof: '#7d8487', awning: '#a3a9ad', tyre: '#0e0e0e', hub: '#6d7479', lamp: '#d9d4bd', line: 'rgba(225,228,230,0.45)',
    marker: '#8fbde6', markerText: '#0e1c29', label: '#ecebe5', labelBack: 'rgba(30,31,28,0.93)',
  },
};

function normalize([x, y, z]) {
  const length = Math.hypot(x, y, z) || 1;
  return [x / length, y / length, z / length];
}

function centroid(points) {
  const sum = points.reduce((total, [x, y, z]) => [total[0] + x, total[1] + y, total[2] + z], [0, 0, 0]);
  return sum.map((value) => value / points.length);
}

function face(points, tone, options, inside) {
  const normal = [0, 0, 0];
  points.forEach((a, index) => {
    const b = points[(index + 1) % points.length];
    normal[0] += (a[1] - b[1]) * (a[2] + b[2]);
    normal[1] += (a[2] - b[2]) * (a[0] + b[0]);
    normal[2] += (a[0] - b[0]) * (a[1] + b[1]);
  });
  let unit = normalize(normal);
  if (inside) {
    const center = centroid(points);
    const outward = [center[0] - inside[0], center[1] - inside[1], center[2] - inside[2]];
    if (unit[0] * outward[0] + unit[1] * outward[1] + unit[2] * outward[2] < 0) unit = unit.map((value) => -value);
  }
  return { points, tone, normal: unit, ...options };
}

function arc(ca, cb, radius, start, end, steps) {
  return Array.from({ length: steps + 1 }, (_, index) => {
    const angle = start + ((end - start) * index) / steps;
    return [ca + radius * Math.cos(angle), cb + radius * Math.sin(angle)];
  });
}

function rounded(a0, a1, b0, b1, radius, steps = radius < 0.07 ? 2 : 3) {
  const r = Math.min(radius, (a1 - a0) / 2, (b1 - b0) / 2);
  if (r < 0.005) return [[a0, b0], [a1, b0], [a1, b1], [a0, b1]];
  return [
    ...arc(a1 - r, b0 + r, r, -Math.PI / 2, 0, steps),
    ...arc(a1 - r, b1 - r, r, 0, Math.PI / 2, steps),
    ...arc(a0 + r, b1 - r, r, Math.PI / 2, Math.PI, steps),
    ...arc(a0 + r, b0 + r, r, Math.PI, Math.PI * 1.5, steps),
  ];
}

function circle(ca, cb, radius, steps = 18) {
  return arc(ca, cb, radius, 0, Math.PI * 2 * (1 - 1 / steps), steps - 1);
}

const PLACE = {
  z: (a, b, c) => [a, b, c],
  y: (a, b, c) => [a, c, b],
  x: (a, b, c) => [c, a, b],
};

function prism(tone, polygon, axis, from, to, options = {}) {
  const place = PLACE[axis];
  const low = polygon.map(([a, b]) => place(a, b, from));
  const high = polygon.map(([a, b]) => place(a, b, to));
  const inside = centroid([...low, ...high]);
  const solid = { solid: options.alpha === undefined, ...options };
  const faces = [face(low, tone, { ...solid, cap: true }, inside), face(high, tone, { ...solid, cap: true }, inside)];
  polygon.forEach((_, index) => {
    const next = (index + 1) % polygon.length;
    faces.push(face([low[index], low[next], high[next], high[index]], tone, solid, inside));
  });
  return faces;
}

function block(tone, x0, x1, y0, y1, z0, z1, radius = 0.04, options = {}) {
  return prism(tone, rounded(x0, x1, y0, y1, radius), 'z', z0, z1, options);
}

function decal(tone, points, options = {}) {
  return face(points, tone, { decal: true, ...options });
}

const PROFILE = [
  [0, 0.92], [0.1, 1.02], [0.45, 1.15], [0.78, 1.27], [0.95, 1.52], [1.15, 1.86], [1.35, 2.2], [1.5, 2.42],
  [1.65, 2.54], [1.85, ROOF], [5.86, ROOF], [5.99, 2.52],
];
const STATIONS = [0, 0.1, 0.28, 0.45, 0.62, 0.78, 0.95, 1.15, 1.35, 1.5, 1.65, 1.85, 2.6, 3.4, 4.2, 5.0, 5.6, 5.86, 5.99];

function top(x) {
  for (let index = 1; index < PROFILE.length; index += 1) {
    const [xa, za] = PROFILE[index - 1];
    const [xb, zb] = PROFILE[index];
    if (x <= xb) return za + ((zb - za) * (x - xa)) / (xb - xa);
  }
  return PROFILE[PROFILE.length - 1][1];
}

function section(x) {
  const height = top(x) - UNDER;
  const inset = x < 0.1 ? 0.08 - 0.8 * x : 0;
  const upper = Math.min(0.32, height * 0.34);
  const lower = 0.1;
  const y0 = inset;
  const y1 = W - inset;
  const z0 = UNDER;
  const z1 = top(x);
  return [
    ...arc(y1 - lower, z0 + lower, lower, -Math.PI / 2, 0, 2),
    ...arc(y1 - upper, z1 - upper, upper, 0, Math.PI / 2, 4),
    ...arc(y0 + upper, z1 - upper, upper, Math.PI / 2, Math.PI, 4),
    ...arc(y0 + lower, z0 + lower, lower, Math.PI, Math.PI * 1.5, 2),
  ];
}

function hull() {
  const inside = [L / 2, W / 2, 1.4];
  const rings = STATIONS.map((x) => section(x).map(([y, z]) => [x, y, z]));
  const faces = [];
  for (let station = 1; station < rings.length; station += 1) {
    const back = rings[station - 1];
    const front = rings[station];
    back.forEach((_, index) => {
      const next = (index + 1) % back.length;
      faces.push(face([back[index], back[next], front[next], front[index]], 'body', { hull: true }, inside));
    });
  }
  faces.push(face(rings[0], 'body', { hull: true }, inside));
  faces.push(face(rings[rings.length - 1], 'body', { hull: true }, inside));
  return faces;
}

function wheel(x, side) {
  const outer = side === 'left' ? -0.035 : W + 0.035;
  const inner = side === 'left' ? 0.19 : W - 0.19;
  const hubFace = side === 'left' ? outer - 0.012 : outer + 0.012;
  return [
    ...prism('tyre', circle(x, UNDER, 0.35), 'y', Math.min(outer, inner), Math.max(outer, inner)),
    ...prism('hub', circle(x, UNDER, 0.2, 12), 'y', Math.min(outer, hubFace), Math.max(outer, hubFace)),
  ];
}

function seat(x, y0, y1) {
  const middle = (y0 + y1) / 2;
  return [
    ...block('seatBase', x, x + 0.5, y0 + 0.06, y1 - 0.06, FLOOR, 0.86, 0.05),
    ...block('seat', x - 0.04, x + 0.56, y0, y1, 0.86, 1.0, 0.08),
    ...block('seat', x + 0.5, x + 0.66, y0 + 0.02, y1 - 0.02, 1.0, 1.62, 0.07),
    ...block('seat', x + 0.53, x + 0.63, middle - 0.14, middle + 0.14, 1.67, 1.86, 0.06),
  ];
}

function windows() {
  const left = -0.012;
  const right = W + 0.012;
  const cab = [[1.12, 1.42], [1.84, 1.42], [1.84, 2.16], [1.42, 2.16]];
  return [
    decal('glass', [[0.79, 0.17, 1.31], [0.79, W - 0.17, 1.31], [1.5, W - 0.24, 2.4], [1.5, 0.24, 2.4]], { alpha: 0.62 }),
    decal('glass', cab.map(([x, z]) => [x, left, z]), { alpha: 0.62 }),
    decal('glass', cab.map(([x, z]) => [x, right, z]), { alpha: 0.62 }),
    decal('glass', [[4.6, left, 1.58], [5.5, left, 1.58], [5.5, left, 2.08], [4.6, left, 2.08]], { alpha: 0.62 }),
    decal('glass', [[L + 0.012, 0.22, 1.6], [L + 0.012, 0.92, 1.6], [L + 0.012, 0.92, 2.22], [L + 0.012, 0.22, 2.22]], { alpha: 0.62 }),
    decal('glass', [[L + 0.012, 1.13, 1.6], [L + 0.012, 1.83, 1.6], [L + 0.012, 1.83, 2.22], [L + 0.012, 1.13, 2.22]], { alpha: 0.62 }),
    decal('lamp', [[-0.012, 0.18, 0.78], [-0.012, 0.52, 0.78], [-0.012, 0.52, 0.9], [-0.012, 0.18, 0.9]], { alpha: 0.9 }),
    decal('lamp', [[-0.012, W - 0.52, 0.78], [-0.012, W - 0.18, 0.78], [-0.012, W - 0.18, 0.9], [-0.012, W - 0.52, 0.9]], { alpha: 0.9 }),
    decal('roof', [[1.8, 0.0, ROOF + 0.005], [4.4, 0.0, ROOF + 0.005], [4.4, W, ROOF + 0.005], [1.8, W, ROOF + 0.005]], { alpha: 0 }),
  ].filter((item) => item.alpha !== 0);
}

function lines() {
  const left = -0.014;
  const right = W + 0.014;
  const cabDoor = (y) => [[1.04, y, 1.3], [1.04, y, 0.6], [1.88, y, 0.6], [1.88, y, 2.2], [1.44, y, 2.2]];
  return [
    cabDoor(left),
    cabDoor(right),
    [[1.97, right, 0.55], [2.86, right, 0.55], [2.86, right, 2.26], [1.97, right, 2.26], [1.97, right, 0.55]],
    [[L + 0.014, 0.06, 0.55], [L + 0.014, W - 0.06, 0.55], [L + 0.014, W - 0.06, 2.3], [L + 0.014, 0.06, 2.3], [L + 0.014, 0.06, 0.55]],
    [[L + 0.014, W / 2, 0.55], [L + 0.014, W / 2, 2.3]],
  ];
}

function interior() {
  return [
    ...block('floor', 0.95, 5.96, 0.05, 2.0, FLOOR - 0.03, FLOOR, 0.1, { ground: true }),
    ...block('cab', 0.78, 1.14, 0.1, 1.95, 0.95, 1.3, 0.12),
    ...prism('cab', circle(0.45, 1.36, 0.19, 16), 'x', 1.2, 1.24),
    ...seat(1.16, 0.16, 0.8),
    ...seat(1.16, 1.25, 1.89),
    ...block('wood', 1.98, 2.56, 0.07, 0.96, 1.12, 1.16, 0.2),
    ...prism('steel', circle(2.27, 0.48, 0.035, 10), 'z', FLOOR, 1.12),
    ...block('cabinet', 2.58, 3.06, 0.05, 1.0, FLOOR, 0.88, 0.04),
    ...block('seat', 2.56, 3.06, 0.05, 1.0, 0.88, 1.0, 0.07),
    ...block('seat', 2.94, 3.08, 0.06, 0.99, 1.0, 1.56, 0.06),
    ...block('bath', 3.13, 4.38, 0.04, 0.92, FLOOR, 2.36, 0.14, { alpha: 0.32 }),
    ...block('toilet', 3.86, 4.22, 0.16, 0.52, FLOOR, 0.92, 0.12),
    ...block('cabinet', 2.86, 4.3, 1.47, 2.0, FLOOR, 1.3, 0.05),
    ...block('fridge', 2.9, 3.3, 1.44, 1.48, 0.56, 1.24, 0.03),
    ...block('counter', 2.83, 4.33, 1.42, 2.01, 1.3, 1.35, 0.05),
    ...block('hob', 3.42, 3.84, 1.55, 1.93, 1.35, 1.36, 0.04),
    ...prism('steel', circle(3.53, 1.74, 0.07, 12), 'z', 1.36, 1.37),
    ...prism('steel', circle(3.73, 1.74, 0.07, 12), 'z', 1.36, 1.37),
    ...block('steel', 3.92, 4.22, 1.6, 1.9, 1.35, 1.36, 0.08),
    ...block('cabinet', 1.98, 3.1, 0.04, 0.38, 1.9, 2.34, 0.08),
    ...block('cabinet', 2.86, 4.3, 1.67, 2.01, 1.9, 2.34, 0.08),
    ...block('storage', 4.38, 5.96, 0.04, 2.01, FLOOR, 0.98, 0.06, { alpha: 0.22 }),
    ...block('wood', 4.38, 5.96, 0.04, 2.01, 0.98, 1.04, 0.06),
    ...block('bed', 4.4, 5.94, 0.07, 1.98, 1.04, 1.2, 0.09),
    ...block('duvet', 4.45, 5.89, 0.5, 1.96, 1.2, 1.27, 0.12),
    ...block('pillow', 4.55, 5.12, 0.1, 0.46, 1.2, 1.31, 0.1),
    ...block('pillow', 5.22, 5.79, 0.1, 0.46, 1.2, 1.31, 0.1),
  ];
}

function exterior() {
  return [
    ...wheel(0.95, 'left'),
    ...wheel(0.95, 'right'),
    ...wheel(4.985, 'left'),
    ...wheel(4.985, 'right'),
    ...block('cab', 1.3, 1.42, -0.2, -0.04, 1.68, 1.98, 0.04),
    ...block('cab', 1.3, 1.42, W + 0.04, W + 0.2, 1.68, 1.98, 0.04),
    ...block('roof', 1.8, 4.4, 0.12, 1.93, ROOF, 2.71, 0.14, { alpha: 0.55 }),
    ...prism('awning', circle(W + 0.07, 2.44, 0.07, 10), 'x', 1.4, 5.15),
  ];
}

export function buildModel() {
  return { faces: [...hull(), ...exterior(), ...interior(), ...windows()], lines: lines() };
}
