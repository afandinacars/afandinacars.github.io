const C='afc-photos-v1';
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);if(u.origin!==location.origin)return;
 if(!/^\/assets\/cars\/[0-9a-f]{32}(-m)?\.(webp|jpg)$/.test(u.pathname)&&!(/^\/(cars\/photos|assets\/notes)\.json$/.test(u.pathname)&&u.searchParams.get('v')))return;
 e.respondWith(caches.open(C).then(c=>c.match(r).then(hit=>hit||fetch(r).then(n=>{if(n.ok)c.put(r,n.clone()).then(()=>c.keys()).then(k=>{if(k.length>900)for(const x of k.slice(0,k.length-900))c.delete(x)}).catch(()=>{});return n}))).catch(()=>fetch(r)))});
