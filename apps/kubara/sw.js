// Keeps a copy of the app, so it also opens without internet after the first visit.
const NAME = 'kubara-lab-v2.0.0';
const FILES = ['./', 'index.html', 'js/viz/plot.js', 'js/app/examples.js', 'js/app/examples2.js', 'js/app/app.js', 'js/app/circuit-ui.js',
  'js/app/worker.js', 'js/lang/parser.js', 'js/lang/engine.js', 'js/lang/library.js', 'js/lang/toolboxes.js',
  'js/num/kernel.js', 'js/num/api.js', 'js/circuit/devices.js', 'js/circuit/mna.js', 'js/circuit/netlist.js',
  'js/circuit/api.js', 'js/signal/api.js', 'js/control/api.js', 'js/digital/api.js', 'js/physics/api.js',
  'js/phone/api.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(NAME).then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
// Newest version first; the saved copy only when the network fails.
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const k = r.clone(); caches.open(NAME).then(c => c.put(e.request, k)); } return r; }).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
