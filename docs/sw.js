// Offline support: the app shell is cached; data files are network-first with a cached fallback.
// The clue archive is cached separately by js/archive.js. Bump VERSION when shell files change.
const VERSION = "tt-shell-v28";
const SHELL = [
  "./", "index.html", "app.css", "manifest.webmanifest",
  "js/app.js", "js/util.js", "js/learn.js", "js/train.js", "js/trainer.js", "js/pop.js", "js/abridged.js", "js/crash.js", "js/look.js", "js/listen.js", "js/srs.js", "js/decks.js", "js/settings.js", "js/github.js", "js/archive.js", "js/claude.js",
  "vendor/anthropic-sdk-1.8.0.js", "icons/icon-192.png", "data/taxonomy.json", "data/pop.json",
  "fonts/old-standard-tt-latin-400-normal.woff2", "fonts/old-standard-tt-latin-400-italic.woff2", "fonts/old-standard-tt-latin-700-normal.woff2",
  "art/bust.webp", "art/moth.webp", "art/moths.webp",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("tt-shell") && k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return; // APIs, audio on GitHub: straight to network
  if (url.pathname.includes("/data/archive/") || url.pathname.endsWith(".mp3")) return;

  const isData = url.pathname.endsWith(".json") || url.pathname.endsWith(".xml");
  if (isData) {
    // network first, so stats and episodes stay fresh; cached copy when offline
    e.respondWith(
      fetch(e.request).then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open("tt-data").then((c) => c.put(url.pathname, copy)); }
        return res;
      }).catch(() => caches.match(url.pathname))
    );
    return;
  }
  // app shell: cache first, refresh in the background
  e.respondWith(
    caches.match(e.request, { ignoreSearch: true }).then((hit) => {
      const net = fetch(e.request).then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(e.request, copy)); }
        return res;
      }).catch(() => hit);
      return hit || net;
    })
  );
});
