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
       '.empty .btn-notify{margin-top:14px}.d-tools .btn-alert{border-color:var(--brass)}')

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
  return h("a",{class:"btn btn-line btn-alert",href:"https://wa.me/"+PHONES[key].wa+"?text="+encodeURIComponent(msg),target:"_blank",rel:"noopener"},svg(ICON_BELL),"بلّغني لو السعر نزل");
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
# and `dr` (its place in that order). The card and the open car get the badge, and the sort list gets "الأفضل قيمة" as its first entry, which makes it the order a visitor sees
# first (the dashboard keeps "newest first"). All or nothing, like the swaps above; run before the covers are split,
# because the covers that travel with the page must be the ones of the cars shown first.
_DL = 'c.dl&&c.status==="available"&&h("span",{class:"badge "+(c.dl>1?"dl":"dl1")},c.dl>1?"★ سعر ممتاز":"سعر كويس"),'
DEAL = [
    ('.badge.nw{background:#F1CB72;color:#3A2A05;border-color:transparent}',
     '.badge.nw{background:#F1CB72;color:#3A2A05;border-color:transparent}.badge.dl{background:#0E8A4F;color:#fff;border-color:transparent}.badge.dl1{background:#DDF3E7;color:#0B5A34;border-color:transparent}'),
    ('h("div",{class:"badges"},statusBadge(c),', 'h("div",{class:"badges"},statusBadge(c),' + _DL),
    (_D_NEW, _DL + _D_NEW),
    ('<option value="new">الأحدث إضافة</option>', '<option value="deal">الأفضل قيمة</option><option value="new">الأحدث إضافة</option>'),
    ('list.sort((a,b)=>s==="year"', 'list.sort((a,b)=>s==="deal"?((a.dr||1e9)-(b.dr||1e9))||((b.added||0)-(a.added||0)):s==="year"'),
    ('if($("fSort").value!=="new")p.set("sort",$("fSort").value);', 'if($("fSort").value!=="deal")p.set("sort",$("fSort").value);'),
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
