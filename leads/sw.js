/* عملاء أفندينا — نسخة من الأبليكيشن على الموبايل عشان يفتح فوراً حتى من غير نت.
   بيعرض النسخة المحفوظة على طول، ويجيب الأحدث في الخلفية (بتظهر المرة الجاية). */
const CACHE = 'afandina-leads-v5';
const SHELL = ['./', 'index.html', 'config.js', 'manifest.json', 'icon.svg', 'icon-192.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL.map(x => new Request(x, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET') return; // طلبات الشيت (POST) بتروح للنت على طول
  const own = u.origin === location.origin && u.pathname.startsWith(new URL('./', location).pathname);
  const font = u.hostname === 'fonts.googleapis.com' || u.hostname === 'fonts.gstatic.com';
  if (!own && !font) return;
  // ملف واحد لكل مسار (من غير ?v=...)، عشان نسخة قديمة بلينك مختلف ماتتعرضش بدل الجديدة
  const key = r.mode === 'navigate' ? new URL('index.html', location).href : (own ? u.origin + u.pathname : r);
  e.respondWith(caches.open(CACHE).then(async c => {
    const hit = await c.match(key);
    const net = fetch(own ? new Request(u.href, { cache: 'no-cache', credentials: 'same-origin' }) : r).then(res => {
      if (res && (res.ok || res.type === 'opaque')) c.put(key, res.clone());
      return res;
    }).catch(() => hit);
    if (hit) { e.waitUntil(net); return hit; }
    return net;
  }));
});
