"""The Encar-style filter sheet (one list, each row opens its own page). Works on the finished index.html.
apply(repo, html) -> html with the new sheet, plus cars/opts.json: which car has which option (read from its own notes)."""
import hashlib, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))


def options(repo):
    notes = json.load(open(os.path.join(repo, 'assets', 'notes.json'), encoding='utf-8'))
    names, cars = [], {}
    known = set(re.findall(r'"([^"]+)"', re.search(r'const OPT_GROUPS=(.*?);\n', open(os.path.join(HERE, 'filter_ui.js'), encoding='utf-8').read(), re.S).group(1)))
    for cid, t in notes.items():
        if 'الكماليات:\n' not in t:
            continue
        got = {l[2:].strip() for l in t.split('الكماليات:\n', 1)[1].split('\n') if l.startswith('- ')} & known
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
    r('s:new Set(),c:new Set(),l:new Set()', 's:new Set(),c:new Set(),l:new Set(),tr:new Set(),in:new Set(),op:new Set(),ck:new Set()')
    r('const SET_KEYS=["b","m","t","f","bd","s","c","l"];', 'const SET_KEYS=["b","m","t","f","bd","s","c","l","tr","in","op","ck"];')
    r('const URL_KEYS=["q",', 'const URL_KEYS=["tr","in","op","ck","q",')
    r('const FACETS=[', '''let OPTS=null,_op=null;const hasOpt=(c,o)=>{const s=OPTS&&OPTS.m[c.id];return !!s&&s.charAt(OPTS.o.indexOf(o))==="1"};
function loadOpts(){return _op||(_op=fetch("cars/opts.json?v=''' + ver + '''").then(r=>r.json()).then(j=>{OPTS=j;render()}).catch(()=>{_op=null}))}
const CK={zero:c=>Number(c.km)===0&&c.km!=null&&c.km!==""||/زيرو/.test(c.inspection||""),acc:c=>CK.zero(c)||/بدون حوادث/.test(c.inspection||""),ins:c=>CK.zero(c)||/بدون مطالبات/.test(c.inspection||"")};
const CK_NAME={zero:"زيرو",acc:"بدون حوادث",ins:"بدون مطالبات تأمين"};
const inside=v=>{v=String(v||"").split(/ × | تطريز/)[0].trim();return /كاميل/.test(v)?"بني (كاميل)":v};
const FACETS=[
  {k:"tr",label:"ناقل الحركة",val:c=>/يدوي/.test(c.trans||"")?"يدوي":c.trans?"اتوماتيك":"",name:v=>v},
  {k:"in",label:"لون الفرش",val:c=>inside(c.interior),name:v=>v},''')
    r('  if(skip!=="st"&&F.nw&&!isNew(c))return false;', '''  if(F.op.size){if(OPTS){for(const o of F.op)if(!hasOpt(c,o))return false}else loadOpts()}
  if(skip!=="ck")for(const k of F.ck)if(CK[k]&&!CK[k](c))return false;
  if(skip!=="st"&&F.nw&&!isNew(c))return false;''')
    r('if(F.sold||F.nw)n++;return n}', 'if(F.sold||F.nw)n++;if(F.op.size)n++;if(F.ck.size)n++;return n}')
    r('  if(F.nw)add("عرض"', '  for(const o of F.op)add("الكماليات",o,()=>F.op.delete(o));for(const k of F.ck)add("الحالة",CK_NAME[k]||k,()=>F.ck.delete(k));\n  if(F.nw)add("عرض"')
    # rows for the desktop bar
    r('  {k:"st",label:"حالة العربية",body:secStatus', '''  {k:"op",label:"الكماليات",body:()=>{if(!OPTS){loadOpts();return h("p",{class:"fnote"},"جاري التحميل…")}const pool=state.cars.filter(c=>passes(c));return h("div",null,OPT_GROUPS.flatMap(g=>[h("p",{class:"fnote",style:"margin:10px 0 2px;font-weight:600"},g[0]),...g[1].filter(o=>OPTS.o.includes(o)).map(o=>optRow("checkbox",F.op.has(o),o,pool.filter(c=>hasOpt(c,o)).length,v=>{v?F.op.add(o):F.op.delete(o);apply()}))]))},sum:()=>[...F.op].join("، "),open:false},
  {k:"ck",label:"الفحص والتأمين",body:()=>h("div",null,["acc","ins","zero"].map(k=>optRow("checkbox",F.ck.has(k),CK_NAME[k],state.cars.filter(c=>passes(c)&&CK[k](c)).length,v=>{v?F.ck.add(k):F.ck.delete(k);apply()}))),sum:()=>[...F.ck].map(k=>CK_NAME[k]).join("، "),open:false},
  {k:"st",label:"حالة العربية",body:secStatus''')
    a, b = t.index('function renderSheet(){'), t.index('const ICON_FILTER=')
    t = t[:a] + js + t[b:]
    a = t.index('function openSheet(){const d=ensureSheet()')
    t = t[:a] + t[t.index('\n', a) + 1:]
    r('sheetSec=popK||sheetSec;openSheet()', 'sheetSec=null;openSheet()')
    r('$("fToggle").addEventListener("click",()=>{const d=ensureSheet();d.showModal();document.documentElement.style.overflow="hidden";renderSheet()});', '$("fToggle").addEventListener("click",()=>{sheetSec=null;openSheet()});')
    i = t.index('</head>')
    return t[:i] + '<style id="filter-ui">' + css + '</style>' + t[i:]


if __name__ == '__main__':
    import sys
    repo = sys.argv[1]
    t = apply(repo, open(os.path.join(repo, 'index.html'), encoding='utf-8').read())
    # trial copy at /filter-test/ : not linked from anywhere, hidden from search engines, its own copy of the page
    t = re.sub(r'<link rel="canonical"[^>]*>', '', t)
    t = re.sub(r'<meta name="robots"[^>]*>', '', t).replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="robots" content="noindex,nofollow">', 1)
    os.makedirs(os.path.join(repo, 'filter-test'), exist_ok=True)
    open(os.path.join(repo, 'filter-test', 'index.html'), 'w', encoding='utf-8').write(t)
