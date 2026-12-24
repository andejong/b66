const VERSION = "dd37367dd6";
const FILES = ["./", "blocks.js", "content/guides.json", "dom.js", "icons/icon-180.png", "icons/icon-192.png", "icons/icon-512.png", "icons/icon.svg", "index.html", "main.js", "manifest.webmanifest", "markup.js", "overview.js", "reading.js", "resources.js", "round.js", "search.js", "store.js", "styles.css", "time.js", "van-model.js", "van3d.js", "viewer.js"];
const CACHE = `b66-${VERSION}`;
const KEPT = 'b66-resources';
const KEPT_PATH = '/resources/';

async function kept(event) {
  const cache = await caches.open(KEPT);
  const hit = await cache.match(event.request, { ignoreSearch: true });
  if (hit) return hit;
  const response = await fetch(event.request);
  if (response.status === 200) event.waitUntil(cache.put(event.request, response.clone()).catch(() => {}));
  return response;
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(FILES.map((url) => new Request(url, { cache: 'reload' }))))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) => Promise.all(names.filter((name) => ![CACHE, KEPT].includes(name)).map((name) => caches.delete(name))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  if (new URL(event.request.url).pathname.includes(KEPT_PATH)) {
    event.respondWith(kept(event));
    return;
  }
  event.respondWith(
    caches.match(event.request, { ignoreSearch: true }).then((cached) => cached ?? fetch(event.request)),
  );
});
