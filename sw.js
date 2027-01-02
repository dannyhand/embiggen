// Embiggen service worker: makes both apps installable and work offline.
// Bump VERSION whenever you deploy changes so phones pick up the new files.
const VERSION = 'embiggen-v8';
const SHELL = ['./', './index.html', './embiggen.html', './manifest.webmanifest', './icons/favicon.svg', './icons/icon-192.png', './icons/icon-512.png',
  './rs/', './rs/index.html', './rs/embiggen-rs.html', './rs/manifest.webmanifest', './rs/icons/favicon.svg',
  './rs/icons/icon-192.png', './rs/icons/icon-512.png', './rs/fonts/runescape.ttf'];

// Downloads everything in SHELL so the apps work offline straight away.
async function saveShell() {
  const cache = await caches.open(VERSION);
  // cache: 'reload' skips the browser's HTTP cache so we store the files actually on the server.
  await cache.addAll(SHELL.map((url) => new Request(url, { cache: 'reload' })));
}

// Deletes the files saved by older versions, then takes over pages that are already open.
async function removeOldVersions() {
  const keys = await caches.keys();
  await Promise.all(keys.filter((key) => key !== VERSION).map((key) => caches.delete(key)));
  await self.clients.claim();
}

// Downloads a file and saves a copy for offline use.
async function fetchAndSave(request) {
  const response = await fetch(request);
  if (response.ok) {
    const cache = await caches.open(VERSION);
    await cache.put(request, response.clone());
  }
  return response;
}

// Pages: network first, so you always see the latest HTML when online; saved copy when offline.
async function getPage(request) {
  try {
    return await fetchAndSave(request);
  } catch (e) {
    return (await caches.match(request, { ignoreSearch: true })) || caches.match('./index.html');
  }
}

// Everything else (icons, fonts): saved copy first, refreshed in the background for next time.
async function getFile(event) {
  const saved = await caches.match(event.request);
  if (!saved) return fetchAndSave(event.request);
  // waitUntil keeps the worker alive until the refresh finishes.
  event.waitUntil(fetchAndSave(event.request).catch(() => {}));
  return saved;
}

self.addEventListener('install', (event) => {
  event.waitUntil(saveShell());
  self.skipWaiting();
});

self.addEventListener('activate', (event) => event.waitUntil(removeOldVersions()));

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET' || new URL(request.url).origin !== location.origin) return;
  event.respondWith(request.mode === 'navigate' ? getPage(request) : getFile(event));
});
