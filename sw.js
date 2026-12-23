const C='afc-photos-v1',P='afc-pages-v1',MAX=432e5;
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>{e.waitUntil(self.clients.claim());});
const PAGE=/^\/(?:$|(?:car|cars|saudi|egypt)\/)/,key=u=>u.origin+u.pathname.replace(/index\.html$/,'');
const build=t=>(t.match(/<meta name="af-build" content="(\w+)"/)||[])[1]||'';
async function keep(k,r){const t=await r.text();const c=await caches.open(P);
 await c.put(k,new Response(t,{headers:{'content-type':'text/html; charset=utf-8','x-at':String(Date.now())}}));
 const ks=await c.keys();for(const x of ks.slice(0,Math.max(0,ks.length-80)))if(new URL(x.url).pathname!=='/')await c.delete(x);return t}
async function page(e,u){const k=key(u),hit=await (await caches.open(P)).match(k),at=hit?+hit.headers.get('x-at'):0,fresh=hit&&Date.now()-at<MAX;
 const net=fetch(k,{cache:'no-cache'});
 if(!hit){const r=await net;if(r.ok&&!r.redirected){e.waitUntil(keep(k,r.clone()))}return r}
 const old=hit.clone();
 const upd=net.then(async r=>{if(r.status===404){await (await caches.open(P)).delete(k);return}if(!r.ok||r.redirected)return;const n=await keep(k,r);
  if(!fresh)return;if(build(n)!==build(await old.text())){const c=await self.clients.get(e.resultingClientId);if(c)c.postMessage('af-new')}}).catch(()=>{});
 if(fresh){e.waitUntil(upd);return hit}
 e.waitUntil(upd);const done=upd.then(async()=>(await (await caches.open(P)).match(k))||hit);
 return Promise.race([done,new Promise(s=>setTimeout(()=>s(hit),8000))])}
self.addEventListener('message',e=>{if(e.data==='af-home')e.waitUntil((async()=>{const k=self.location.origin+'/';if(!(await (await caches.open(P)).match(k))){const r=await fetch(k);if(r.ok)await keep(k,r)}})().catch(()=>{}))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);if(u.origin!==location.origin)return;
 if(r.mode==='navigate'){if(PAGE.test(u.pathname)&&r.cache!=='reload')e.respondWith(page(e,u));return}
 if(!/^\/assets\/(cars\/[0-9a-f]{32}(-m)?\.(webp|jpg)|fonts\/[\w-]+\.woff2)$/.test(u.pathname)&&!(/^\/(cars\/(photos|opts)|assets\/notes)\.json$/.test(u.pathname)&&u.searchParams.get('v')))return;
 e.respondWith(caches.open(C).then(c=>c.match(r).then(hit=>hit||fetch(r).then(n=>{if(n.ok)c.put(r,n.clone()).then(()=>c.keys()).then(k=>{if(k.length>900)for(const x of k.slice(0,k.length-900))c.delete(x)}).catch(()=>{});return n}))).catch(()=>fetch(r)))});
