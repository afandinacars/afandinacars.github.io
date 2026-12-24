"""The Encar-style filter sheet (one list, each row opens its own page). Works on the finished index.html.
apply(repo, html) -> html with the new sheet, plus cars/opts.json: which car has which option (read from its own notes)."""
import hashlib, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
HAND = {'فتحة سقف': r'بانوراما|فتحة سقف|sunroof', 'فتحة سقف بانوراما': r'بانوراما|panoram', 'كاميرا 360': r'360', 'شاشة على الزجاج HUD': r'\bHUD\b|على الزجاج',
        'فرش جلد': r'فرش جلد|جلد (?:فاخر|طبيعي|بني|أسود|اسود|نابا)|leather', 'شنطة كهربا': r'شنطة كهرب'}


def options(repo):
    notes = json.load(open(os.path.join(repo, 'assets', 'notes.json'), encoding='utf-8'))
    names, cars = [], {}
    known = set(re.findall(r'"([^"]+)"', re.search(r'const OPT_GROUPS=(.*?);\n', open(os.path.join(HERE, 'filter_ui.js'), encoding='utf-8').read(), re.S).group(1)))
    for cid, t in notes.items():
        head = re.search(r'الكماليات(?: \(\d+\))?:\n', t)  # the heading may carry the car's option count
        if not head:
            # a description typed by hand: only the few options nobody words differently
            got = {o for o, rx in HAND.items() if re.search(rx, t, re.I)} & known
            if got:
                cars[cid] = got
                names.extend(o for o in sorted(got) if o not in names)
            continue
        lines = {l[2:].strip() for l in t[head.end():].split('\n') if l.startswith('- ')}
        if lines & {'فتحة سقف بانوراما', 'فتحتين سقف'}:
            lines.add('فتحة سقف')  # a wider roof is still a roof for whoever filters by "sunroof"
        got = lines & known
        # a list typed or edited by hand words a few options its own way ("سقف بانوراما", "كاميرات 360")
        typed = '\n'.join(lines - known)
        if typed:
            got |= {o for o, rx in HAND.items() if re.search(rx, typed, re.I)} & known
        if got & {'فتحة سقف بانوراما'}:
            got.add('فتحة سقف')
        cars[cid] = got
        for o in sorted(got):
            if o not in names:
                names.append(o)
    names.sort()
    body = json.dumps({'o': names, 'm': {k: ''.join('1' if o in v else '0' for o in names) for k, v in cars.items()}}, ensure_ascii=False, separators=(',', ':'))
    open(os.path.join(repo, 'cars', 'opts.json'), 'w', encoding='utf-8').write(body)
    return hashlib.sha1(body.encode()).hexdigest()[:10]


def apply(repo, t):
    js = open(os.path.join(HERE, 'filter_ui.js'), encoding='utf-8').read()
    css = open(os.path.join(HERE, 'filter_ui.css'), encoding='utf-8').read()

    def r(a, b):
        nonlocal t
        if t.count(a) != 1:
            raise ValueError(f'filter_ui: {t.count(a)} matches for {a[:70]!r}')
        t = t.replace(a, b)
    ver = options(repo)
    r('s:new Set(),c:new Set(),l:new Set()', 's:new Set(),c:new Set(),l:new Set(),tr:new Set(),op:new Set(),ck:new Set()')
    r('const SET_KEYS=["b","m","t","f","bd","s","c","l"];', 'const SET_KEYS=["b","m","t","f","bd","s","c","l","tr","op","ck"];')
    r('const URL_KEYS=["q",', 'const URL_KEYS=["tr","op","ck","q",')
    r('const FACETS=[', '''let OPTS=null,_op=null;const hasOpt=(c,o)=>{const s=OPTS&&OPTS.m[c.id];return !!s&&s.charAt(OPTS.o.indexOf(o))==="1"};
function loadOpts(){return _op||(_op=fetch("cars/opts.json?v=''' + ver + '''").then(r=>r.json()).then(j=>{OPTS=j;render()}).catch(()=>{_op=null}))}
const CK={zero:c=>Number(c.km)===0&&c.km!=null&&c.km!==""||/زيرو/.test(c.inspection||"")};
const CK_NAME={zero:"زيرو"};
const FACETS=[
  {k:"tr",label:"ناقل الحركة",val:c=>/يدوي/.test(c.trans||"")?"يدوي":c.trans?"اتوماتيك":"",name:v=>v},''')
    r('  if(skip!=="st"&&F.nw&&!isNew(c))return false;', '''  if(F.op.size){if(OPTS){for(const o of F.op)if(!hasOpt(c,o))return false}else loadOpts()}
  if(skip!=="ck")for(const k of F.ck)if(CK[k]&&!CK[k](c))return false;
  if(skip!=="st"&&F.nw&&!isNew(c))return false;''')
    r('if(F.sold||F.nw)n++;return n}', 'if(F.sold||F.nw)n++;if(F.op.size)n++;if(F.ck.size)n++;return n}')
    r('sum:()=>[F.nw&&"حديثاً"', 'sum:()=>[F.ck.has("zero")&&"زيرو",F.nw&&"حديثاً"')
    r('  if(F.nw)add("عرض"', '  for(const o of F.op)add("الكماليات",o,()=>F.op.delete(o));for(const k of F.ck)add("الحالة",CK_NAME[k]||k,()=>F.ck.delete(k));\n  if(F.nw)add("عرض"')
    # rows for the desktop bar
    r('  {k:"st",label:"حالة العربية",body:secStatus', '''  {k:"op",label:"الكماليات",body:()=>{if(!OPTS){loadOpts();return h("p",{class:"fnote"},"جاري التحميل…")}const pool=state.cars.filter(c=>passes(c));return h("div",null,OPT_GROUPS.flatMap(g=>[h("p",{class:"fnote",style:"margin:10px 0 2px;font-weight:600"},g[0]),...g[1].filter(o=>OPTS.o.includes(o)).map(o=>optRow("checkbox",F.op.has(o),o,pool.filter(c=>hasOpt(c,o)).length,v=>{v?F.op.add(o):F.op.delete(o);apply()}))]))},sum:()=>[...F.op].join("، "),open:false},
  {k:"st",label:"حالة العربية",body:()=>{const b=secStatus();b.prepend(optRow("checkbox",F.ck.has("zero"),"زيرو",state.cars.filter(c=>passes(c)&&CK.zero(c)).length,v=>{v?F.ck.add("zero"):F.ck.delete("zero");apply()}));return b}''')
    a, b = t.index('function renderSheet(){'), t.index('const ICON_FILTER=')
    t = t[:a] + js + t[b:]
    a = t.index('function openSheet(){const d=ensureSheet()')
    t = t[:a] + t[t.index('\n', a) + 1:]
    r('sheetSec=popK||sheetSec;openSheet()', 'sheetSec=null;openSheet()')
    r('$("fToggle").addEventListener("click",()=>{const d=ensureSheet();d.showModal();document.documentElement.style.overflow="hidden";renderSheet()});', '$("fToggle").addEventListener("click",()=>{sheetSec=null;openSheet()});')
    i = t.index('</head>')
    return t[:i] + '<style id="filter-ui">' + css + '</style>' + t[i:]

