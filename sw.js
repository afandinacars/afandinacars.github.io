const C='afc-photos-v1',P='afc-pages-v1',MAX=432e5;
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>{e.waitUntil(self.clients.claim());});
const PAGE=/^\/(?:$|(?:car|cars|saudi|egypt|en|sold|parts|equipment|advisor)\/)/,key=u=>u.origin+u.pathname.replace(/index\.html$/,'');
const build=t=>(t.match(/<meta name="af-build" content="(\w+)"/)||[])[1]||'';
async function keep(k,r){const t=await r.text();const c=await caches.open(P);
 await c.put(k,new Response(t,{headers:{'content-type':'text/html; charset=utf-8','x-at':String(Date.now()),'x-v':r.headers.get('x-v')||''}}));
 const ks=await c.keys();for(const x of ks.slice(0,Math.max(0,ks.length-80)))if(new URL(x.url).pathname!=='/')await c.delete(x);return t}
async function page(e,u){const k=key(u),c=await caches.open(P),hit=await c.match(k),at=hit?+hit.headers.get('x-at'):0,fresh=hit&&Date.now()-at<MAX;
 const get=()=>fetch(k,{cache:'no-cache'});
 if(!hit){const r=await get();if(r.redirected)return Response.redirect(r.url,302);if(r.ok){e.waitUntil(keep(k,r.clone()))}return r}
 const tell=async m=>{const w=await self.clients.get(e.resultingClientId);if(w)w.postMessage(m)};
 if(fresh){const old=hit.clone(),v=hit.headers.get('x-v');
  e.waitUntil((async()=>{
   if(v){const h=await fetch(k,{method:'HEAD',cache:'no-store'});
    if(h.status===404||h.redirected){await c.delete(k);return tell('af-gone')}
    if(h.ok&&!h.redirected&&h.headers.get('x-v')===v)return}
   const r=await get();if(r.status===404||r.redirected){await c.delete(k);return tell('af-gone')}if(!r.ok)return;const n=await keep(k,r);
   if(build(n)!==build(await old.text()))return tell('af-new')})().catch(()=>{}));
  return hit}
 const r=await Promise.race([get().catch(()=>null),new Promise(s=>setTimeout(()=>s(null),8000))]);
 if(!r)return hit;
 if(r.status===404){await c.delete(k);return r}
 if(r.redirected){await c.delete(k);return Response.redirect(r.url,302)}
 if(r.ok&&!r.redirected){e.waitUntil(keep(k,r.clone()));return r}
 return hit}
self.addEventListener('message',e=>{if(e.data==='af-home')e.waitUntil((async()=>{const k=self.location.origin+'/';if(!(await (await caches.open(P)).match(k))){const r=await fetch(k);if(r.ok)await keep(k,r)}})().catch(()=>{}))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);if(u.origin!==location.origin)return;
 if(r.mode==='navigate'){if(PAGE.test(u.pathname)&&r.cache!=='reload')e.respondWith(page(e,u));return}
 if(!/^\/assets\/(cars\/[0-9a-f]{32}(-m|-s)?\.(webp|jpg)|fonts\/[\w-]+\.woff2)$/.test(u.pathname)&&!(/^\/(cars\/(photos|opts|cov)|assets\/notes|car\/[A-Za-z0-9-]+\/d)\.json$/.test(u.pathname)&&u.searchParams.get('v')))return;
 e.respondWith(caches.open(C).then(c=>c.match(r).then(hit=>hit||fetch(r).then(n=>{if(n.ok)c.put(r,n.clone()).then(()=>c.keys()).then(k=>{if(k.length>900)for(const x of k.slice(0,k.length-900))c.delete(x)}).catch(()=>{});return n}))).catch(()=>fetch(r)))});
