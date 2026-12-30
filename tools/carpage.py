"""The car page's look (owner approved the design on 2026-12-31): photos to swipe at the top with a full-screen view,
a one-line name, the four numbers people ask about, one price at a time (Egypt or Saudi Arabia) and a bar with the
price and WhatsApp that stays at the bottom. tools/build_static.py makes the page and calls these pieces.

Both prices are always in the page's text: without JavaScript both show; with it the visitor's country shows and the
other is one tap away. The photos still turn by themselves every two seconds until the first touch (owner's wish)."""
import html
E = lambda t: html.escape(str(t), quote=True)

CSS = ('header{display:flex;justify-content:space-between;align-items:center;gap:12px}body{padding-bottom:calc(84px + env(safe-area-inset-bottom,0px))}main{padding-top:0}'
       '.pg{position:relative;background:#0B1419;margin:0 calc(50% - 50vw)}@media (min-width:900px){.pg{margin:16px 0 0;border-radius:16px;overflow:hidden}}'
       '.tr{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;overscroll-behavior-x:contain}.tr::-webkit-scrollbar{display:none}'
       '.sl{flex:0 0 100%;min-width:0;scroll-snap-align:center;border:0;padding:0;background:none;cursor:zoom-in;display:block}.sl:focus-visible{outline:3px solid var(--gold);outline-offset:-3px}'
       '.sl img{display:block;width:100%;height:auto;aspect-ratio:3/2;max-height:72vh;object-fit:cover}@media (min-width:900px){.sl img{max-height:58vh}}'
       '.cnt{position:absolute;left:12px;bottom:12px;background:#000A;color:#fff;border-radius:99px;padding:.1rem .7rem;font-size:.85rem;pointer-events:none}'
       '.ths{display:flex;gap:6px;overflow-x:auto;padding:8px 0;min-height:68px;scrollbar-width:none}.ths::-webkit-scrollbar{display:none}'
       '.ths button{flex:0 0 68px;height:52px;border:2px solid transparent;border-radius:10px;padding:0;overflow:hidden;background:var(--line);opacity:.65;cursor:pointer}.ths button.on{border-color:var(--acc);opacity:1}.ths img{display:block;width:100%;height:100%;object-fit:cover}'
       'h1{font-size:1.5rem;line-height:1.3;margin:.5rem 0 12px}h1 small{display:block;font-size:1rem;font-weight:400;color:var(--mut);line-height:1.5}'
       '.kx{display:grid;grid-template-columns:repeat(auto-fit,minmax(74px,1fr));gap:8px;margin:0 0 12px}.kx div{background:var(--card);border-radius:12px;padding:10px 4px;text-align:center;font-weight:700;font-size:.95rem;line-height:1.35}.kx small{display:block;color:var(--mut);font-weight:400;font-size:.78rem}'
       '.box{background:var(--card);border-radius:14px;padding:14px 16px;margin:0 0 14px}.box .drop,.box .deal{margin:.5rem 0 0}.box .al{margin:.6rem 0 0;font-size:.95rem}.box .al a{color:inherit;font-weight:600;display:inline-block;padding:.35rem 0}'
       '.sw{display:none;grid-template-columns:1fr 1fr;background:var(--bg);border-radius:10px;padding:3px;margin-bottom:10px}html.js .sw{display:grid}.sw button{font:inherit;border:0;background:none;color:var(--mut);border-radius:8px;min-height:44px;cursor:pointer}'
       'html.c-eg .sw [data-c=eg],html.c-sa .sw [data-c=sa]{background:var(--navy);color:#fff;font-weight:700}'
       '.pv{margin:.1rem 0}.pv small{display:block;color:var(--mut);font-size:.88rem}.pv b{display:block;font-size:1.75rem;font-weight:800;line-height:1.3}'
       'html.c-eg [data-p=sa],html.c-sa [data-p=eg]{display:none!important}'
       '.bar{position:fixed;inset:auto 0 0;z-index:5;background:var(--card);border-top:1px solid var(--line);padding:10px max(16px,env(safe-area-inset-right,0px)) calc(10px + env(safe-area-inset-bottom,0px)) max(16px,env(safe-area-inset-left,0px))}'
       '.bar .in{max-width:868px;margin:0 auto;display:flex;gap:12px;align-items:center}.bar b{white-space:nowrap;font-size:1.1rem;line-height:1.25}.bar b small{display:block;font-size:.75rem;color:var(--mut);font-weight:400}.bar a{flex:1;min-width:0;background:#117A43;color:#fff;text-align:center;text-decoration:none;font-weight:700;border-radius:12px;padding:.7rem .5rem}'
       '.lk{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}.lk a{background:var(--card);border:1px solid var(--line);border-radius:99px;padding:.45rem .95rem;color:inherit;text-decoration:none;font-size:.95rem}'
       '.crumb{margin:1rem 0 0}'
       '#zm{border:0;padding:0;margin:0;width:100vw;height:100vh;height:100dvh;max-width:none;max-height:none;background:#000;color:#fff}#zm .tr{height:100%;align-items:center}#zm .sl{cursor:default}#zm .sl img{aspect-ratio:auto;height:auto;max-height:100vh;object-fit:contain}'
       '#zm .cnt{left:50%;transform:translateX(-50%);bottom:calc(22px + env(safe-area-inset-bottom,0px));background:#fff2}#zx{position:absolute;z-index:2;top:calc(12px + env(safe-area-inset-top,0px));left:12px;width:46px;height:46px;border:0;border-radius:50%;background:#0008;color:#fff;font-size:1.6rem;line-height:1;cursor:pointer}'
       'html.en .pg,html.en .ths{direction:ltr}')


def head(has_eg, has_sa):
    """chosen before the first paint, so the price never flips in front of the visitor"""
    if not (has_eg and has_sa):
        return '<script>document.documentElement.classList.add("js")</script>'
    return ('<script>(function(){var d=document.documentElement,c="";try{c=localStorage.getItem("af-c")||""}catch(e){}'
            'if(c!=="eg"&&c!=="sa"){c="eg";try{if(Intl.DateTimeFormat().resolvedOptions().timeZone==="Asia/Riyadh")c="sa"}catch(e){}}d.classList.add("js","c-"+c)})()</script>')


def gallery(hero, slides, alt):
    """hero: the first photo's <img>; slides: [(src, full, thumb)] for every photo, the first included"""
    if not hero:
        return ''
    n = len(slides)
    s0 = slides[0]
    out = f'<button class="sl" type="button" aria-label="كبّر الصورة 1" data-full="{E(s0[1])}" data-t="{E(s0[2])}">{hero}</button>'
    for i, (src, full, th) in enumerate(slides[1:], 2):
        out += (f'<button class="sl" type="button" aria-label="كبّر الصورة {i}" data-full="{E(full)}" data-t="{E(th)}">'
                f'<img src="{E(src)}" alt="{E(alt)} — صورة {i}" loading="lazy" width="640" height="480"></button>')
    return (f'<div class="pg"><div class="tr" id="tr">{out}</div>' + (f'<span class="cnt" id="cnt" dir="ltr">1 / {n}</span>' if n > 1 else '') + '</div>'
            + ('<div class="ths" id="ths"></div>' if n > 1 else ''))


def chips(items):
    it = [(v, l) for v, l in items if v not in (None, '')][:4]
    return '<div class="kx">' + ''.join(f'<div>{E(v)}<small>{E(l)}</small></div>' for v, l in it) + '</div>' if len(it) > 1 else ''


def switch():
    return '<div class="sw"><button type="button" data-c="eg">مصر</button><button type="button" data-c="sa">السعودية</button></div>'


def price(rows):
    """rows: [(country or '', label, amount, note)]"""
    return ''.join(f'<div class="pv"{(" data-p=" + chr(34) + c + chr(34)) if c else ""}><small>{E(l)}</small><b>{E(a)}</b>' + (f'<small>{E(n)}</small>' if n else '') + '</div>' for c, l, a, n in rows)


def bar(rows, cls):
    """rows: [(country or '', amount, label, link, button text)]"""
    return f'<div class="bar {cls}">' + ''.join(
        f'<div class="in"{(" data-p=" + chr(34) + c + chr(34)) if c else ""}><b>{E(a)}<small>{E(l)}</small></b><a href="{E(u)}">{E(t)}</a></div>' for c, a, l, u, t in rows) + '</div>'


JS = r'''<script>(function(){var D=document,R=D.documentElement,$=function(i){return D.getElementById(i)},T=$("tr"),H=$("ths"),C=$("cnt"),z=0,zt,zc,t=0,cur=0,cn=navigator.connection;
[].forEach.call(D.querySelectorAll(".sw button"),function(b){b.addEventListener("click",function(){var c=b.dataset.c;R.classList.remove("c-eg","c-sa");R.classList.add("c-"+c);try{localStorage.setItem("af-c",c)}catch(e){}})});
if(!T)return;var S=[].slice.call(T.children),N=S.length;
function at(e){return Math.min(N-1,Math.round(Math.abs(e.scrollLeft)/(e.clientWidth||1)))}
function go(e,i,s){e.scrollTo({left:(getComputedStyle(e).direction==="rtl"?-1:1)*i*e.clientWidth,behavior:s?"smooth":"instant"})}
function mark(){var i=at(T);cur=i;if(C)C.textContent=(i+1)+" / "+N;if(!H||!H.firstChild)return;[].forEach.call(H.children,function(b,j){b.classList.toggle("on",i===j)});
var b=H.children[i],r=b.getBoundingClientRect(),w=H.getBoundingClientRect();if(r.left<w.left||r.right>w.right)H.scrollBy({left:r.left-w.left-w.width/2+34,behavior:"smooth"})}
function stop(){clearInterval(t);t=0}
var tk=0;T.addEventListener("scroll",function(){if(!tk){tk=1;requestAnimationFrame(function(){tk=0;mark()})}},{passive:true});
["pointerdown","touchstart","wheel","keydown"].forEach(function(k){T.addEventListener(k,stop,{passive:true});if(H)H.addEventListener(k,stop,{passive:true})});
/* full screen: made on the first tap, closed by the button, Escape or the phone's Back */
function open(i){stop();if(!z){z=D.createElement("dialog");z.id="zm";z.setAttribute("aria-label","صور العربية");var x=D.createElement("button");x.id="zx";x.type="button";x.setAttribute("aria-label","إغلاق");x.textContent="×";
zt=D.createElement("div");zt.className="tr";S.forEach(function(s,k){var d=D.createElement("div"),m=new Image();d.className="sl";m.loading="lazy";m.alt=s.querySelector("img").alt;m.src=s.dataset.full;d.appendChild(m);zt.appendChild(d)});
zc=D.createElement("span");zc.className="cnt";zc.dir="ltr";z.append(x,zt,zc);D.body.appendChild(z);
zt.addEventListener("scroll",function(){zc.textContent=(at(zt)+1)+" / "+N},{passive:true});x.addEventListener("click",function(){history.back()});z.addEventListener("cancel",function(e){e.preventDefault();history.back()});
addEventListener("popstate",function(){if(z.open){var k=at(zt);z.close();go(T,k)}})}
z.showModal();history.pushState({zm:1},"");go(zt,i);zc.textContent=(i+1)+" / "+N}
S.forEach(function(s,i){s.addEventListener("click",function(){open(i)})});
addEventListener("hashchange",function(){go(T,cur)});addEventListener("resize",function(){go(T,cur)});
if(N<2)return;
function later(){S.forEach(function(s,i){var b=D.createElement("button"),m=new Image();b.type="button";b.setAttribute("aria-label","صورة "+(i+1));m.alt="";if(i>5)m.loading="lazy";m.width=68;m.height=52;m.src=s.dataset.t;b.appendChild(m);b.addEventListener("click",function(){stop();go(T,i,1)});H.appendChild(b)});mark();
/* the photos turn every 2 seconds: stops at the first touch, waits off screen, never for less motion or data saving */
if((cn&&cn.saveData)||matchMedia("(prefers-reduced-motion: reduce)").matches)return;
t=setInterval(function(){if(D.hidden)return;var r=T.getBoundingClientRect();if(r.bottom<80||r.top>innerHeight-80)return;var k=(cur+1)%N,m=S[k].querySelector("img");
if(m.loading==="lazy")m.loading="eager";if(!m.complete||!m.naturalWidth)return;go(T,k,k>0)},2000)}
if(D.readyState==="complete")later();else addEventListener("load",later)})();</script>'''
