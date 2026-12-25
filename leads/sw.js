/* عملاء أفندينا — نسخة من الأبليكيشن على الموبايل عشان يفتح فوراً حتى من غير نت.
   بيعرض النسخة المحفوظة على طول، ويجيب الأحدث في الخلفية (بتظهر المرة الجاية). */
const CACHE = 'afandina-leads-v9';
const SHELL = ['./', 'config.js', 'manifest.json', 'icon.svg', 'icon-192.png'];
// رد جاي بعد تحويل (redirect) المتصفح بيرفضه لو اتعرض كصفحة، فبنحفظ نسخة عادية منه
const plain = res => res.redirected ? new Response(res.body, { status: res.status, statusText: res.statusText, headers: res.headers }) : res;
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(SHELL.map(x => fetch(new Request(x, { cache: 'reload' })).then(res => {
    if (!res.ok) throw new Error('shell ' + x);
    return c.put(new URL(x, location).href, plain(res));
  })))).then(() => self.skipWaiting()));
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
  const key = r.mode === 'navigate' ? new URL('./', location).href : (own ? u.origin + u.pathname : r);
  e.respondWith(caches.open(CACHE).then(async c => {
    const hit = await c.match(key);
    const net = fetch(own ? new Request(u.href, { cache: 'no-cache', credentials: 'same-origin' }) : r).then(res => {
      if (res && (res.ok || res.type === 'opaque')) c.put(key, plain(res.clone()));
      return plain(res);
    }).catch(() => hit);
    if (hit) { e.waitUntil(net); return hit; }
    return net;
  }));
});
