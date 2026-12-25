// أفندينا — حضور: service worker بسيط عشان الصفحة تتنزّل كتطبيق.
// بيجيب أحدث نسخة من النت، ولو النت اتأخر عن 0.4 ثانية بيفتح المحفوظة فوراً ويحدّثها في الخلفية.
// مش بيلمس أي طلب للسيرفر (Google Apps Script) أو لتسجيل الدخول.
const CACHE = 'afandina-att-v2';
const SHELL = ['./', './index.html', './manifest.webmanifest', '/assets/logo-t.webp', '/assets/icon-192.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {}));
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // Apps Script / Google sign-in / fonts: untouched
  if (!url.pathname.startsWith('/attendance/') && !url.pathname.startsWith('/assets/')) return;
  const net = fetch(req).then((res) => {
    if (res.ok) { const copy = res.clone(); return caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {}).then(() => res); }
    return res;
  });
  e.waitUntil(net.catch(() => {}));
  e.respondWith((async () => {
    const saved = await caches.match(req, { ignoreSearch: true });
    if (!saved) return net.catch(() => caches.match('./index.html').then((r) => r || Response.error()));
    if (url.pathname.startsWith('/assets/')) return saved; // الصور من الجهاز على طول
    return Promise.race([net.catch(() => saved), new Promise((ok) => setTimeout(() => ok(saved), 400))]);
  })());
});
