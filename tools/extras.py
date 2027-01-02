"""Showroom extras on the public home page (run last, on the finished page text):
  1) a "price went down" badge, the old price struck through, and a filter for it (cars carry `was` / `wsa`, the old
     sale price worked out by build_static.py; the Korean price itself is never published);
  2) "tell me" buttons that open WhatsApp with the visitor's own filter, or with one car, already written;
Each change is one text swap. A swap whose target is gone is skipped with a warning, and the page stays as it was."""
import sys

CSS = ('.badge.dn{background:#0E8A4F;color:#fff;border-color:transparent}'
       '.price s.was{color:var(--muted);font-size:.58em;font-weight:500;margin-inline-end:.55em;text-decoration-thickness:1.5px}'
       '.dropnote{display:inline-block;margin-top:6px;background:color-mix(in srgb,#0E8A4F 14%,transparent);color:#0B6B3D;border-radius:999px;padding:.15rem .75rem;font-size:.88rem;font-weight:700}'
       '@media (prefers-color-scheme:dark){.dropnote{color:#7FDDAA}}'
       '.chip.dn{border-color:#0E8A4F;color:#0E8A4F;font-weight:700}'
       '.alert-row{display:flex;align-items:center;justify-content:center;gap:10px 14px;flex-wrap:wrap;margin-top:18px;padding:14px 16px;border:1px dashed var(--line);border-radius:14px;color:var(--muted);text-align:center}'
       '.empty .btn-notify{margin-top:14px}.d-tools .btn-alert{border-color:var(--brass)}.d-tools .btn-alert.on{background:#E4F5EC;color:#0B5A34;border-color:#0B5A34}')

FN = r'''/* price drop: `was` (and `wsa` for the Saudi price of a two-country car) is what the car cost here before its last drop */
function wasOf(c){const e=effPrice(c);if(!e||e.pick||e.price==null||e.price==="")return 0;const w=isDual(c)?(market==="sa"?c.wsa:c.was):(c.was||c.wsa);return w>e.price?w:0}
function hasDrop(c){if(c.status==="sold")return false;return isDual(c)&&!market?!!(c.was||c.wsa):!!wasOf(c)}
function dropNote(c){const w=wasOf(c);if(!w||c.status==="sold")return null;const e=effPrice(c);return h("div",{class:"dropnote"},"▼ نزل "+fmt(w-e.price)+" "+(CUR[e.currency]||e.currency||""))}
/* "tell me": WhatsApp to the sales team with the request already written */
function alertLink(){
  const bits=[...$("chips").querySelectorAll(".chip")].filter(x=>x.querySelector("b")&&!/^(عرض|يشمل)/.test(x.querySelector("b").textContent)).map(x=>"• "+x.querySelector("b").textContent+" "+(x.childNodes[1]?x.childNodes[1].textContent:"")).slice(0,14);
  const msg="مرحباً أفندينا موتورز، بدوّر على عربية بالمواصفات دي:"+(bits.length?"\n"+bits.join("\n"):"")+"\nبلغوني أول ما تنزل واحدة.\n"+(location.pathname.indexOf("/go/wa/")===0?location.origin+"/":location.href);
  return "https://wa.me/"+PHONES[market==="sa"?"sa":"eg"].wa+"?text="+encodeURIComponent(msg);
}
function alertBtn(){
  if(favView||!(activeCount()||$("q").value.trim()))return null;
  const a=h("a",{class:"btn btn-notify",href:"https://wa.me/"+PHONES.eg.wa,target:"_blank",rel:"noopener"},svg(ICON_BELL),"بلّغني لما تنزل عربية بالمواصفات دي");
  /* written before the tap lands: the WhatsApp tap counter changes the address for a moment during the click itself */
  for(const k of ["pointerdown","touchstart","focus","mouseenter"])a.addEventListener(k,()=>{a.href=alertLink()},{passive:true});return a;
}
function alertRow(n){
  let r=$("alertRow");const b=n&&[...$("chips").querySelectorAll(".chip b")].some(x=>!/^(عرض|يشمل)/.test(x.textContent))?alertBtn():null;
  if(!b){if(r)r.hidden=true;return}
  if(!r){r=h("div",{id:"alertRow",class:"alert-row"});$("moreWrap").after(r)}
  r.hidden=false;r.replaceChildren(h("span",null,"مش لاقي اللي في دماغك؟"),b);
}
function priceAlertBtn(c){
  const b=BRANCHES[c.branch]||{};const key=b.phone==="sa"||(!isDual(c)&&effPrice(c).currency==="SAR")?"sa":"eg";
  const msg=("مرحباً أفندينا موتورز، مهتم بـ "+title(c)+" "+(c.trim||"")+" موديل "+(c.year||"")+".").replace(/\s+/g," ").trim()+"\nبلغوني لو سعرها نزل.\nكود: "+c.id+"\n"+carUrl(c);
  const a=h("a",{class:"btn btn-line btn-alert",href:"https://wa.me/"+PHONES[key].wa+"?text="+encodeURIComponent(msg),target:"_blank",rel:"noopener"},svg(ICON_BELL),"بلّغني لو السعر نزل");
  /* a signed-in customer keeps the alert in his account and gets an e-mail when the price drops (no WhatsApp needed) */
  /* the two flags arrive a moment after the page loads; a window opened before that is redrawn once they are known */
  if(!window.afAlerts&&/(?:^|; )af_u=1/.test(document.cookie)&&!window.afMailAsked){window.afMailAsked=1;var n=0,tm=setInterval(()=>{if(++n>20)clearInterval(tm);if(window.afMail!==undefined&&window.afAlerts){clearInterval(tm);const d=document.getElementById("detail");if(d&&d.open&&d.querySelector(".btn-alert"))d.querySelector(".btn-alert").replaceWith(priceAlertBtn(c))}},300)}
  if(window.afAlerts&&window.afMail){const on=afAlerts.has(c.id);a.textContent="";a.append(svg(ICON_BELL),on?"هنبلّغك لو السعر نزل ✓":"بلّغني لو السعر نزل بالإيميل");a.removeAttribute("target");a.href="#";if(on)a.classList.add("on");
    a.addEventListener("click",e=>{e.preventDefault();const was=afAlerts.has(c.id);fetch("/api/acct/data",{method:"PUT",credentials:"same-origin",headers:{"content-type":"application/json"},body:JSON.stringify(was?{dropAlert:c.id}:{addAlert:c.id})}).then(r=>r.json()).then(j=>{if(!j.me)return;afAlerts=new Set(j.me.alerts||[]);a.textContent="";a.append(svg(ICON_BELL),was?"بلّغني لو السعر نزل بالإيميل":"هنبلّغك لو السعر نزل ✓");a.classList.toggle("on",!was)}).catch(()=>{})})}
  return a;
}
'''

_N_NEW = 'isNew(c)&&c.status!=="sold"&&h("span",{class:"badge nw"},"✦ وصل حديثاً"),'
_D_NEW = 'isNew(c)&&!sold&&h("span",{class:"badge nw"},"✦ وصل حديثاً"),'
_BADGE = 'hasDrop(c)&&h("span",{class:"badge dn"},"▼ السعر نزل"),'
_DN = 'state.cars.filter(c=>hasDrop(c)&&passes(c,"st")).length'
SWAPS = [
    ('.badge.nw{background:#F1CB72;color:#3A2A05;border-color:transparent}', '.badge.nw{background:#F1CB72;color:#3A2A05;border-color:transparent}' + CSS),
    ('function priceNode(c){', FN + 'function priceNode(c){'),
    (_N_NEW, _N_NEW + _BADGE), (_D_NEW, _D_NEW + _BADGE),
    ('return h("div",{class:"price"},h("span",{class:"num"},fmt(e.price))," ",', 'return h("div",{class:"price"},wasOf(c)?h("s",{class:"was num"},fmt(wasOf(c))):null,h("span",{class:"num"},fmt(e.price))," ",'),
    ('h("div",{class:"big-price"},priceNode(c)),', 'h("div",{class:"big-price"},priceNode(c)),dropNote(c),'),
    # the filter
    ('sold:false,nw:false};', 'sold:false,nw:false,dn:false};'),
    ('if(skip!=="st"&&F.nw&&!isNew(c))return false;', 'if(skip!=="st"&&F.nw&&!isNew(c))return false;if(skip!=="st"&&F.dn&&!hasDrop(c))return false;'),
    ('if(F.sold||F.nw)n++;', 'if(F.sold||F.nw||F.dn)n++;'),
    ('F.sold=F.nw=false;favView=false;', 'F.sold=F.nw=F.dn=false;favView=false;'),
    ('optRow("checkbox",F.nw,"✦ وصل حديثاً",nNew,v=>{F.nw=v;apply()}),', 'optRow("checkbox",F.nw,"✦ وصل حديثاً",nNew,v=>{F.nw=v;apply()}),optRow("checkbox",F.dn,"▼ السعر نزل",' + _DN + ',v=>{F.dn=v;apply()}),'),
    ('F.nw&&"حديثاً",', 'F.nw&&"حديثاً",F.dn&&"السعر نزل",'),
    ('v=>{F.nw=v}),', 'v=>{F.nw=v}),fsCheck("السعر نزل",F.dn,' + _DN + ',v=>{F.dn=v}),'),
    ('else if(k==="st"){F.nw=F.sold=false}', 'else if(k==="st"){F.nw=F.sold=F.dn=false}'),
    ('"sold","new"];', '"sold","new","drop"];'),
    ('F.nw=p.get("new")==="1";', 'F.nw=p.get("new")==="1";F.dn=p.get("drop")==="1";'),
    ('if(F.nw)p.set("new","1");', 'if(F.nw)p.set("new","1");if(F.dn)p.set("drop","1");'),
    ('if(F.nw)add("عرض","وصل حديثاً",()=>{F.nw=false});', 'if(F.nw)add("عرض","وصل حديثاً",()=>{F.nw=false});if(F.dn)add("عرض","السعر نزل",()=>{F.dn=false});'),
    # one tap from the list to the cars whose price went down
    ('if(favs.size&&!favView){const f=h("button",{class:"chip fav"',
     'if(!F.dn&&!favView){const n=state.cars.filter(c=>hasDrop(c)&&passes(c)).length;if(n){const d=h("button",{class:"chip dn",type:"button"},"▼ السعر نزل ("+n+")");d.addEventListener("click",()=>{F.dn=true;apply()});list.push(d)}}\n  if(favs.size&&!favView){const f=h("button",{class:"chip fav"'),
    # tell me
    ('"لسه مفيش عربيات معروضة. تابعنا أو كلمنا على واتساب.",otherMarket())]));', '"لسه مفيش عربيات معروضة. تابعنا أو كلمنا على واتساب.",otherMarket(),alertBtn())]));'),
    ('const more=$("moreWrap");more.hidden=all.length<=shown;', 'const more=$("moreWrap");more.hidden=all.length<=shown;alertRow(all.length);'),
    ('h("div",{class:"d-tools"},favBtn(c,true),cmpBtn(c,true),shareBtn(c),video)', 'h("div",{class:"d-tools"},favBtn(c,true),cmpBtn(c,true),shareBtn(c),video,!sold&&priceAlertBtn(c))'),
]


def apply(t):
    if 'function wasOf(c)' in t:
        return t
    miss = [a[:50] for a, b in SWAPS if t.count(a) != 1]
    if miss:
        print('WARN: extras skipped (price-drop badge, tell-me buttons), targets not found once:', '; '.join(miss), file=sys.stderr)
        return t
    for a, b in SWAPS:
        t = t.replace(a, b, 1)
    return t


# "Best value" on the home page (owner, 2026-12-30). build_static.py puts the cars with a great and a good price
# (tools/deal.py) in state.best, in best-value order; as the page starts each of them gets `dl` (2 great, 1 good)
# and `dr` (its place in that order). The card and the open car get the badge, and the sort list gets "الأفضل قيمة" as its second entry: the page still opens on the newest
# cars (the owner chose that on 2026-12-30, after a few hours of opening on best value). All or nothing, like the
# swaps above.
_DL = 'c.dl&&c.status==="available"&&h("span",{class:"badge "+(c.dl>1?"dl":"dl1")},c.dl>1?"★ سعر ممتاز":"سعر كويس"),'
DEAL = [
    ('.badge.nw{background:#F1CB72;color:#3A2A05;border-color:transparent}',
     '.badge.nw{background:#F1CB72;color:#3A2A05;border-color:transparent}.badge.dl{background:#0E8A4F;color:#fff;border-color:transparent}.badge.dl1{background:#DDF3E7;color:#0B5A34;border-color:transparent}'),
    ('h("div",{class:"badges"},statusBadge(c),', 'h("div",{class:"badges"},statusBadge(c),' + _DL),
    (_D_NEW, _DL + _D_NEW),
    ('<option value="new">الأحدث إضافة</option>', '<option value="new">الأحدث إضافة</option><option value="deal">الأفضل قيمة</option>'),
    ('list.sort((a,b)=>s==="year"', 'list.sort((a,b)=>s==="deal"?((a.dr||1e9)-(b.dr||1e9))||((b.added||0)-(a.added||0)):s==="year"'),
]
_ST = 'state.pricing=Object.assign({},PDEF,state.pricing||{});'
DEAL.append((_ST, _ST + '{const m=new Map(state.cars.map(c=>[c.id,c]));let r=0;(state.best||[]).forEach((g,t)=>g.forEach(id=>{const c=m.get(id);if(c){c.dl=2-t;c.dr=++r}}))}'))
DEAL_MARK = '<option value="deal">'


def deal_ui(t):
    if DEAL_MARK in t:
        return t
    miss = [a[:50] for a, b in DEAL if t.count(a) != 1]
    if miss:
        print('WARN: best-value order and badge skipped, targets not found once:', '; '.join(miss), file=sys.stderr)
        return t
    for a, b in DEAL:
        t = t.replace(a, b, 1)
    return t


# The home page's header (owner chose this design on 2026-12-31): one dark glass "pill" fixed at the top of the
# screen with the logo, the page's sections and the country pages (the owner had the English link and the gold
# "request a car" button taken out the same night). On a
# phone the links fold into a menu. It replaces the logo box and three buttons that sat in the hero, and the bar
# that used to slide in after the hero (kept in the page, hidden, because the page's script still talks to it).
# No JavaScript is needed to use it (<details> menus); a few lines close a menu after a tap.
HEAD_MARK = 'id="hnav"'
HEAD_CSS = ('<style id="hnav-css">.topnav{display:none!important}html{scroll-padding-top:calc(88px + env(safe-area-inset-top,0px))}'
            'header.hero#top{padding-top:calc(92px + env(safe-area-inset-top,0px))}@media (max-width:760px){header.hero#top{padding-top:calc(82px + env(safe-area-inset-top,0px))}}'
            '.hnav{position:fixed;z-index:45;top:calc(10px + env(safe-area-inset-top,0px));left:max(12px,env(safe-area-inset-left,0px),calc(50% - 590px));right:max(12px,env(safe-area-inset-right,0px),calc(50% - 590px));'
            'display:flex;align-items:center;gap:6px;padding:7px 10px;border-radius:999px;background:rgba(0,24,36,.82);-webkit-backdrop-filter:blur(14px) saturate(1.3);backdrop-filter:blur(14px) saturate(1.3);'
            'border:1px solid rgba(255,255,255,.2);box-shadow:0 10px 30px -10px rgba(0,0,0,.55);color:#fff;font-size:.95rem}'
            'body:has(dialog[open]) .hnav{display:none}.hnav a{color:inherit;text-decoration:none}'
            '.hn-logo{flex:none;display:block;line-height:0;background:#fff;border-radius:999px;padding:3px 12px}.hn-logo img{height:44px;width:auto;display:block}'
            '.hn-links{display:flex;align-items:center;gap:2px;margin-inline:auto;min-width:0}.hn-links>a,.hnav summary{display:inline-flex;align-items:center;min-height:44px;padding:0 .7rem;border-radius:999px;font-weight:600;white-space:nowrap;cursor:pointer}'
            '.hn-links>a:hover,.hnav summary:hover,.hnav details[open]>summary{background:rgba(255,255,255,.12)}.hnav summary{list-style:none}.hnav summary::-webkit-details-marker{display:none}'
            '.hn-dd{position:relative}.hn-dd summary::after{content:"";width:.42em;height:.42em;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg) translateY(-2px);margin-inline-start:.55em}'
            '.hn-pop{position:absolute;top:calc(100% + 12px);inset-inline-start:0;min-width:210px;display:grid;gap:2px;padding:8px;border-radius:16px;background:rgba(0,24,36,.97);border:1px solid rgba(255,255,255,.2);box-shadow:0 16px 40px -12px rgba(0,0,0,.6)}'
            '.hn-pop a{display:flex;align-items:center;min-height:44px;padding:0 .9rem;border-radius:10px;font-weight:600;white-space:nowrap}.hn-pop a:hover{background:rgba(255,255,255,.12)}'
            '.hn-en{flex:none;display:inline-flex;align-items:center;min-height:36px;padding:0 .85rem;border:1px solid rgba(255,255,255,.4);border-radius:999px;font-size:.85rem;font-weight:600}'
            '.hn-cta{flex:none;display:inline-flex;align-items:center;min-height:44px;padding:0 1.15rem;border-radius:999px;background:#F0C56A;color:#2A1E04!important;font-weight:700;white-space:nowrap}'
            '.hn-m{display:none;flex:none;position:relative}.hn-m summary{width:46px;justify-content:center;padding:0;border:1px solid rgba(255,255,255,.35)}'
            '.hn-m summary span,.hn-m summary span::before,.hn-m summary span::after{display:block;width:18px;height:2px;border-radius:2px;background:#fff;content:"";position:relative}.hn-m summary span::before{position:absolute;top:-6px}.hn-m summary span::after{position:absolute;top:6px}'
            '.hn-m .hn-pop{inset-inline-start:auto;inset-inline-end:-10px;min-width:min(280px,calc(100vw - 24px))}'
            '.hn-ac{flex:none;display:inline-flex;align-items:center;gap:.45em;min-height:44px;padding:0 .8rem;border-radius:999px;font-weight:700;font-size:.93rem;white-space:nowrap}.hn-ac svg{width:19px;height:19px;flex:none}'
            '.hn-si:hover{background:rgba(255,255,255,.12)}.hn-su,.hn-me{padding:0 1.1rem;background:linear-gradient(180deg,#F6D488,#E9B94F);color:#2A1E04!important;box-shadow:0 6px 16px -8px rgba(240,197,106,.9),inset 0 1px 0 rgba(255,255,255,.55)}'
            '.hn-su:hover,.hn-me:hover{background:linear-gradient(180deg,#FADF9F,#F0C56A)}.hnav a:focus-visible,.hnav summary:focus-visible{outline:2px solid #F0C56A;outline-offset:2px}'
            '.hn-me,.af-in .hn-si,.af-in .hn-su{display:none}.af-in .hn-me{display:inline-flex}'
            # the adviser's button (tools/advisor.py): a gold pill; on a phone only its star (under 405px "sign in" gives up
            # its icon to make room for it), and under 357px, where it cannot fit, it is the first line of the menu instead
            '.hn-ai{flex:none;display:inline-flex;align-items:center;gap:.4em;min-height:42px;padding:0 .95rem;border-radius:999px;border:1.5px solid #F0C56A;color:#F0C56A!important;font-weight:700;font-size:.93rem;white-space:nowrap}'
            '.hn-ai svg{width:18px;height:18px;flex:none}.hn-ai:hover{background:rgba(240,197,106,.16)}.hnav .hn-ai[aria-current]{background:#F0C56A;color:#2A1E04!important}.hn-pop a.hn-aim{color:#F0C56A;font-weight:700}'
            '@media (max-width:1180px){.hn-links{display:none}.hn-m{display:block}.hn-si,.af-in .hn-me,.hn-ai{margin-inline-start:auto}.hn-ai~.hn-si,.af-in .hn-ai~.hn-me{margin-inline-start:0}}'
            '@media (max-width:600px){.hn-ai span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}.hn-ai{padding:0;width:40px;min-height:40px;justify-content:center}}'
            '@media (max-width:480px){.hn-su svg{display:none}}'
            # the steps below were set by measuring every width from 320px up (six pixels or more stay free at each):
            # smaller type, then "sign in" without its icon, then tighter spacing, and last (a phone under 357px) no star
            '@media (max-width:440px){.hn-ac{font-size:.88rem;padding:0 .45rem}.hn-su,.hn-me{padding:0 .7rem}}'
            '@media (max-width:404px){.hn-ai~.hn-si svg{display:none}.hn-ai~.hn-si{padding:0 .6rem}}'
            '@media (max-width:376px){.hnav{gap:4px;padding-inline:8px}.hn-logo{padding-inline:8px}}'
            '@media (max-width:356px){.hn-ai{display:none}.hn-ai~.hn-si,.af-in .hn-ai~.hn-me{margin-inline-start:auto}.hn-ai~.hn-si svg{display:block}.hnav .hn-si{min-width:40px;padding:0;justify-content:center}'
            '.hn-si span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}'
            '@media (max-width:760px){.hn-logo img{height:38px}.hn-cta{padding:0 .95rem;font-size:.92rem}}[hidden]{display:none!important}</style>')
# a link to a section: the cards below the fold have no real height until they are drawn, so a plain jump lands
# short; the jump is made, and made again once the page has settled if it missed
HEAD_JS = ('<script>(function(){function jump(el,h){var s=document.getElementById("cv");if(s)s.remove();try{history.pushState(null,"",h)}catch(x){}'
           'function off(){return Math.abs(el.getBoundingClientRect().top-parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop||0))>24}'
           'el.scrollIntoView({behavior:"smooth",block:"start"});var n=0,t=setInterval(function(){if(++n>4||!off()){if(off())el.scrollIntoView({behavior:"instant",block:"start"});if(n>4||!off())clearInterval(t)}},450)}'
           'document.addEventListener("click",function(e){var c=e.target.closest&&e.target.closest("#hnav a[data-mk]");'
           # a country: press the showroom's own switch (which redraws the cars and prices), then go to the cars
           'if(c){var b=document.querySelectorAll("#mkRow .mk-switch button")[c.dataset.mk==="sa"?1:0],g=document.getElementById("cars");if(!b||!g)return;e.preventDefault();b.click();jump(g,location.pathname+location.search+"#cars");return}'
           'var a=e.target.closest&&e.target.closest(\'#hnav a[href^="#"]\');if(!a)return;var h=a.getAttribute("href"),el=document.getElementById(h.slice(1));if(!el||!el.getClientRects().length)return;e.preventDefault();jump(el,h)})})();'
           'document.addEventListener("click",function(e){[].forEach.call(document.querySelectorAll("#hnav details[open]"),function(d){'
           'if(!d.contains(e.target)||e.target.closest("a"))d.removeAttribute("open")})});'
           'document.addEventListener("keydown",function(e){if(e.key==="Escape")[].forEach.call(document.querySelectorAll("#hnav details[open]"),function(d){d.removeAttribute("open")})})</script>')


_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
_IC_IN = _SVG + '<path d="M15 3h3a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3h-3"/><path d="M10 17l5-5-5-5"/><path d="M15 12H3"/></svg>'
_IC_NEW = _SVG + '<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0"/><path d="M19 8v6M16 11h6"/></svg>'
_IC_AI = _SVG + '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/></svg>'
_IC_ME = _SVG + '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>'


def nav_html(hid='', sold=False, parts=False, base='', equip=False, ai=False):
    """the header's markup. On the home page its links are #sections; on another page (the parts page) `base` is
    the site's address, so the same links lead back to the home page's sections."""
    # "cars of Egypt / of Saudi Arabia" stay inside the showroom: they set its country switch (?mk= is the showroom's
    # own address for that) instead of opening the country pages, which are written for search engines (owner, 2026-12-31)
    cars = (f'<a href="{base}#cars">كل العربيات</a><a href="{base}?mk=eg#cars" data-mk="eg">عربيات مصر</a><a href="{base}?mk=sa#cars" data-mk="sa">عربيات السعودية</a>'
            + (f'<a href="{base}sold/">اتباعت قريب</a>' if sold else ''))
    pl = f'<a href="{base}parts/">قطع غيار</a>' if parts else ''
    # the equipment section (farm machines, diggers, forklifts) is a showroom of its own: tools/equip.py
    pl += f'<a href="{base}equipment/">المعدات</a>' if equip else ''
    # the offers (cars whose price dropped) live inside the showroom's own filter; /offers/ is the page for search engines
    cars += f'<a href="{base}?drop=1#cars">▼ عروض أفندينا</a>'
    # the "track your order" link appears twice (bar and phone menu); the page's script shows the first by its id,
    # and the second follows it through a :has() rule
    return ('<nav class="hnav" id="hnav" aria-label="القائمة الرئيسية">'
            f'<a class="hn-logo" href="{base}#top" aria-label="أفندينا موتورز — الرئيسية"><img src="{base}assets/logo-t.webp" alt="أفندينا موتورز — AFANDINA" width="420" height="446"></a>'
            f'<div class="hn-links"><a href="{base}#top">الرئيسية</a><details class="hn-dd"><summary>السيارات</summary><div class="hn-pop">' + cars + '</div></details>'
            f'<a href="{base}#request">اطلب عربية</a>' + pl + f'<a href="{base}#track" id="heroTrack"' + hid + f'>تتبّع طلبك</a><a href="{base}#about">من نحن</a><a href="{base}#branches">الفروع</a></div>'
            # "sign in" and "new account"; "my account" in their place for a signed-in visitor. The mark is set
            # by the one line right after the header, before the page is first drawn, so nothing flickers.
            + (f'<a class="hn-ai" href="{base}advisor/">{_IC_AI}<span>رشّحلي عربية</span></a>' if ai else '') +
            f'<a class="hn-ac hn-si" href="{base}login/">{_IC_IN}<span>دخول</span></a>'
            f'<a class="hn-ac hn-su" href="{base}register/">{_IC_NEW}حساب جديد</a>'
            f'<a class="hn-ac hn-me" href="{base}account/">{_IC_ME}حسابي</a>'
            '<details class="hn-m"><summary aria-label="القائمة"><span></span></summary><div class="hn-pop">' + (f'<a class="hn-aim" href="{base}advisor/">✦ رشّحلي عربية</a>' if ai else '') + cars
            + f'<a href="{base}#request">اطلب عربية مش معروضة</a>' + pl + f'<a href="{base}#track" class="hn-tr">تتبّع طلبك</a><a href="{base}#about">من نحن</a><a href="{base}#branches">الفروع والتواصل</a></div></details></nav>'
            '<script>if(/(?:^|; )af_u=1/.test(document.cookie))document.documentElement.classList.add("af-in")</script>')


def nav_css():
    return HEAD_CSS.replace('</style>', '.hnav:has(#heroTrack[hidden]) .hn-tr{display:none}.hnav a[aria-current]{color:#F0C56A}</style>')


# The showroom and a customer's account (tools/acct_pages.py, tools/cf-admin/account.js). For a signed-in visitor the
# favourites are the account's: read from it when the page opens, sent to it a moment after each change. A visitor
# who is not signed in makes no request at all. "?fav=1" (the account page's link) opens the favourites view.
FAV_OLD = 'const saveFavs=()=>{try{localStorage.setItem("afandina-favs",JSON.stringify([...favs]))}catch(e){}};'
FAV_NEW = 'const saveFavs=()=>{try{localStorage.setItem("afandina-favs",JSON.stringify([...favs]))}catch(e){}if(window.afSync)afSync()};'
ACCT_JS = ('<script>(function(){var on=/(?:^|; )af_u=1/.test(document.cookie),t=0;'
           'function view(){if(!/[?&]fav=1/.test(location.search))return;var n=0,i=setInterval(function(){var b=document.querySelector(".chip.fav");if(b){clearInterval(i);b.click()}else if(++n>20)clearInterval(i)},250)}'
           'if(!on){addEventListener("load",view);return}'
           'window.afSync=function(){clearTimeout(t);t=setTimeout(function(){var a=[];try{a=JSON.parse(localStorage.getItem("afandina-favs")||"[]")}catch(e){}'
           'fetch("/api/acct/data",{method:"PUT",credentials:"same-origin",headers:{"content-type":"application/json"},body:JSON.stringify({favs:a})}).catch(function(){})},1200)};'
           'addEventListener("load",function(){fetch("/api/acct/me",{credentials:"same-origin"}).then(function(r){return r.json()}).then(function(j){if(!j.me){window.afSync=null;view();return}'
           'var s=j.me.favs||[],same=false;try{same=JSON.stringify(s.slice().sort())===JSON.stringify([...favs].sort())}catch(e){}'
           'window.afAlerts=new Set(j.me.alerts||[]);fetch("/api/acct/mail",{credentials:"same-origin"}).then(function(r){return r.json()}).then(function(k){window.afMail=!!k.on}).catch(function(){window.afMail=false});'
           'if(!same){try{localStorage.setItem("afandina-favs",JSON.stringify(s));favs.clear();s.forEach(function(x){favs.add(x)});render()}catch(e){}}view()}).catch(view)})})();</script>')


def header_ui(t, sold=False, parts=False, equip=False, ai=False):
    """swap the hero's logo box and buttons for the fixed header; all or nothing"""
    if HEAD_MARK in t:
        return t
    i, j = t.find('<div class="topbar">'), t.find('<div class="hero-grid">')
    if i < 0 or j < i or j - i > 6000 or t.count('<div class="topbar">') != 1 or '</head>' not in t:
        print('WARN: new header skipped, the old top bar was not found', file=sys.stderr)
        return t
    old = t[i:j]
    if 'id="heroTrack"' not in old or old.count('<div') != 2:
        print('WARN: new header skipped, the old top bar changed', file=sys.stderr)
        return t
    hid = ' hidden=""' if 'id="heroTrack" hidden=""' in old else ''
    nav = nav_html(hid, sold, parts, '', equip, ai)
    css = nav_css()
    # outside the hero: the hero clips what is inside it, and a fixed bar must stay on screen down the whole page
    k = t.find('<header class="hero"')
    if k < 0 or k > i:
        print('WARN: new header skipped, the hero was not found', file=sys.stderr)
        return t
    t = t[:k] + nav + t[k:i] + t[j:]
    if t.count(FAV_OLD) == 1:
        t = t.replace(FAV_OLD, FAV_NEW, 1).replace('</body>', ACCT_JS + '</body>', 1)
    else:
        print('WARN: favourites are not tied to accounts, their code was not found', file=sys.stderr)
    return t.replace('</head>', css + '</head>', 1).replace('</body>', HEAD_JS + '</body>', 1)


# Accessibility fixes for the public page (found by Lighthouse on 2026-12-29). Each one stands alone: a target that
# is not found exactly once is skipped with a WARN and the others still apply.
A11Y = [
    # an aria-label on a plain <div> is ignored by screen readers unless the element has a role
    ('<div class="route-map" aria-label=', '<div class="route-map" role="img" aria-label='),
    # the photo button's name must contain the text shown inside it (badges, price); the photo's alt is the title
    ('h("button",{class:"ph-link",type:"button","aria-label":"تفاصيل "+title(c),onclick:', 'h("button",{class:"ph-link",type:"button",onclick:'),
    # green text on the grey chip was under the 4.5:1 contrast ratio; the border keeps the green
    ('.chip.dn{border-color:#0E8A4F;color:#0E8A4F;font-weight:700}', '.chip.dn{border-color:#0E8A4F;color:var(--ink);font-weight:700}'),
    # the car cards are <h3>: they need a section heading above them (hidden from sight, read by screen readers)
    ('<section class="grid" id="grid"', '<h2 style="position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap">السيارات المعروضة</h2><section class="grid" id="grid"'),
]


def a11y(t):
    for a, b in A11Y:
        if b in t:
            continue
        if t.count(a) != 1:
            print('WARN: a11y fix skipped, target found %d times: %s' % (t.count(a), a[:50]), file=sys.stderr)
            continue
        t = t.replace(a, b, 1)
    return t
