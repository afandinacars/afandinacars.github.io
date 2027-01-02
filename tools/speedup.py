"""Speed fixes for the public showroom page (index.html), applied after every build.

Usage (also called at the end of build_static.py):  python3 -I tools/speedup.py <repo dir>
Every step checks whether it is already done, so running it again changes nothing.

What it does:
 1. (Google Fonts stays as is: making its stylesheet non-blocking let the font swap in after
    first paint and push the hero down, a visible jump.)
 2. Favicon: points the tab icon at a 64px PNG instead of the 84 KB full logo.
 3. Moves the 90 KB inventory JSON from above the page markup to just before the main script,
    and the search-engine JSON-LD from <head> to the end of <body>, so the hero paints sooner.
 4. setupReveal(): reads every card position first, then adds the classes (was one forced
    layout per card).
 5. Endless CSS animations (hero slideshow, route map, WhatsApp pulse, arrow) wait until the
    page has loaded and stop while they are off screen.
"""
import os, re, sys

REVEAL_OLD = 'els.forEach((el,i)=>{el.classList.add("rv");if(el.getBoundingClientRect().top>innerHeight){el.classList.add("below");el.style.transitionDelay=(i%4)*70+"ms";io.observe(el)}});'
REVEAL_NEW = 'const tops=els.map(el=>el.getBoundingClientRect().top),vh=innerHeight;els.forEach((el,i)=>{el.classList.add("rv");if(tops[i]>vh){el.classList.add("below");el.style.transitionDelay=(i%4)*70+"ms";io.observe(el)}});'
ANIM_MARK = 'id="anim-ctl"'
ANIM = ('<style id="anim-ctl">html:not(.anim-on) .hero-slides img,html:not(.anim-on) .hero-arrow,'
        'html:not(.anim-on) .fab-btn::before,html:not(.anim-on) .route-map .path,'
        '.anim-off,.anim-off *,.anim-off::before{animation-play-state:paused!important}</style>')
ANIM_JS = ('<script id="anim-js">(function(){var d=document.documentElement;'
           'function on(){d.classList.add("anim-on")}'
           'function go(){("requestIdleCallback" in window)?requestIdleCallback(on,{timeout:2500}):setTimeout(on,1200)}'
           'if(document.readyState==="complete")go();else addEventListener("load",go);'
           'if(!("IntersectionObserver" in window))return;'
           'var io=new IntersectionObserver(function(es){es.forEach(function(e){e.target.classList.toggle("anim-off",!e.isIntersecting)})});'
           'document.querySelectorAll(".hero-slides,.route-map").forEach(function(el){io.observe(el)})'
           '})();</script>')


IO_OLD = 'const io=new IntersectionObserver(es=>{for(const en of es)if(en.isIntersecting){en.target.classList.remove("below");io.unobserve(en.target)}},{rootMargin:"0px 0px -8% 0px"});'
REVEAL_IO = ('const io=new IntersectionObserver(es=>{for(const en of es){const t=en.target;'
             'if(en.isIntersecting){t.classList.remove("below");io.unobserve(t)}'
             'else if(!t.dataset.rv){if(en.boundingClientRect.top>(en.rootBounds?en.rootBounds.bottom:innerHeight)){t.classList.add("below");t.style.transitionDelay=(Number(t.dataset.rvi)%4)*70+"ms"}else io.unobserve(t)}'
             't.dataset.rv=1}},{rootMargin:"0px 0px -8% 0px"});'
             'els.forEach((el,i)=>{el.classList.add("rv");el.dataset.rvi=i;io.observe(el)});')
FMT_OLD = 'const fmt=n=>Number(n).toLocaleString("en-US");'
# (whole numbers, which is every price and mileage, are grouped by hand: creating Intl.NumberFormat alone
#  took ~20 ms of the start-up script on phones)
FMT_NEW = ('let _nf;const fmt=n=>{n=Number(n);if(!Number.isInteger(n)||Math.abs(n)>=1e15)return(_nf||(_nf=new Intl.NumberFormat("en-US"))).format(n);'
           'return String(n).replace(/\\B(?=(\\d{3})+$)/g,",")};')
CV_MARK = 'id="cv-css"'
CV_CSS = ('<style id="cv-css">.about,.steps,.reviews,.branches,.req,.track,.site-foot{content-visibility:auto;contain-intrinsic-size:auto 900px}'
          '.grid>.card:nth-child(n+5){content-visibility:auto;contain-intrinsic-size:auto 450px}</style>')


def speedup(html):
    head_end = html.find('</head>')
    # 2. small favicon
    html = html.replace('<link rel="icon" href="assets/logo.png">',
                        '<link rel="icon" type="image/png" sizes="64x64" href="assets/favicon-64.png">', 1)
    # 3a. inventory JSON after the markup, right before the main script (first copy only: the
    #     second one sits inside a JS string used by the admin export)
    inv = re.search(r'<script type="application/json" id="inventory">.*?</script>', html, re.S)
    main_at = html.find('<script id="main">')
    if inv and main_at > inv.end() and html.find('<div id="app">') > inv.start():
        block = inv.group(0)
        html = html[:inv.start()] + html[inv.end():]
        main_at = html.find('<script id="main">')
        html = html[:main_at] + block + html[main_at:]
    # 3b. JSON-LD from <head> to the end of <body>
    head_end = html.find('</head>')
    lds = [m for m in re.finditer(r'<script type="application/ld\+json">.*?</script>', html[:head_end], re.S)]
    if lds:
        blocks = ''.join(m.group(0) for m in lds)
        for m in reversed(lds):
            html = html[:m.start()] + html[m.end():]
        i = html.rfind('</body>')
        html = html[:i] + blocks + html[i:] if i > 0 else html + blocks
    # 3c. hold the space of the market switch and quick-filter chips the script fills in,
    #     so the cars under them don't jump down when it runs
    if 'id="hold-space"' not in html and inv:
        try:
            import json
            cars = json.loads(inv.group(0).split('>', 1)[1].rsplit('</script>', 1)[0].replace('\\u003c', '<')).get('cars') or []
        except Exception:
            cars = []
        live = [c for c in cars if c.get('status') != 'sold' and not c.get('draft')]
        dual = any(c.get('auto') == 'both' or ((c.get('prices') or {}).get('eg') and (c.get('prices') or {}).get('sa')) for c in live)
        css = '#quick:empty{display:block;min-height:40px}'
        if dual:
            html = html.replace('<div class="mk-row" id="mkRow" hidden=""></div>', '<div class="mk-row" id="mkRow"></div>', 1)
            css += '.finder .fbar-wrap{min-height:49.1px}#mkRow:empty{min-height:66px}@media (pointer:coarse) and (min-width:700px){#mkRow:empty{min-height:74px}}'
        if live:
            html = html.replace('</head>', '<style id="hold-space">' + css + '</style></head>', 1)
    # 4. no forced layout per card
    html = html.replace(REVEAL_OLD, REVEAL_NEW, 1)
    # 5. animations
    if ANIM_MARK not in html:
        html = html.replace('</head>', ANIM + '</head>', 1)
        i = html.rfind('</body>')
        html = html[:i] + ANIM_JS + html[i:] if i > 0 else html + ANIM_JS
    # 6. reveal without any forced layout: the observer itself says what is below the fold
    if IO_OLD in html and REVEAL_NEW in html:
        html = html.replace(IO_OLD, '', 1).replace(REVEAL_NEW, REVEAL_IO, 1)
    # 7. one shared number formatter instead of a new one per price/km
    html = html.replace(FMT_OLD, FMT_NEW, 1)
    # 8. skip layout/paint of sections and cards that are off screen until they come near
    if CV_MARK not in html:
        html = html.replace('</head>', CV_CSS + '</head>', 1)
    return html


NOTE_OLD = 'c.note&&h("div",{class:"note"},c.note)'
NOTE_FN = ('function noteBox(c){if(c.note)return h("div",{class:"note"},c.note);if(!c.hn)return null;'
           'const d=h("div",{class:"note"},"…");'
           'carData(c).then(m=>{const t=m&&m.n;if(t){c.note=t;d.textContent=t}else d.remove()});return d}\n')
# One small file per car (car/<id>/d.json: its description and its photos past the cover), asked for when that car is
# opened. Before, every visit pulled the photo list of all cars (300+ KB) and the first opened car pulled every description.
DATA_FN = ('const _cd={};function carData(c){return _cd[c.id]||(_cd[c.id]=fetch("car/"+String(c.id).replace(/[^A-Za-z0-9-]/g,"")+"/d.json?v=__V__")'
           '.then(r=>r.ok?r.json():{}).catch(()=>{delete _cd[c.id];return {}}))}\n')
_DETAIL = {'notes': {}, 'more': {}, 'cover': {}}


def lazy_notes(repo, html):
    """Car descriptions only show in the car's detail view, so ship them as a separate
    cached file (assets/notes.json) that loads the first time a visitor opens a car."""
    import json
    if NOTE_OLD not in html or 'function setupReveal(root){' not in html:
        return html
    m = re.search(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', html, re.S)
    if not m:
        return html
    try:
        inv = json.loads(m.group(2).replace('\\u003c', '<'))
    except Exception:
        return html
    notes = {}
    for c in inv.get('cars') or []:
        if isinstance(c.get('note'), str) and c['note'].strip():
            notes[c['id']] = c.pop('note')
            c['hn'] = 1
    if not notes:
        return html
    body = json.dumps(notes, ensure_ascii=False, separators=(',', ':'))
    # still written whole: the filter builder reads it, and pages kept from before this change ask for it
    open(os.path.join(repo, 'assets', 'notes.json'), 'w', encoding='utf-8').write(body)
    _DETAIL['notes'] = notes
    js = json.dumps(inv, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    html = html[:m.start(2)] + js + html[m.end(2):]
    html = html.replace(NOTE_OLD, 'noteBox(c)', 1)
    html = html.replace('function setupReveal(root){', NOTE_FN + 'function setupReveal(root){', 1)
    return html


# ---- car photos past the cover load from a cached file (cars/photos.json: inside cars/, which every sync commits) ----
# the cards only show photo 1 (photo 2 on mouse hover asks for the file); the full gallery is needed only once a car is opened
OPEN_CAR = 'function openCar(id,fromHash){\n  const c=state.cars.find(x=>x.id===id);if(!c)return;'
PICS_FN = ('function morePics(c){if(!c||(c.photos||[]).length>=(c.np||0))return Promise.resolve();'
           'return carData(c).then(m=>{if(!m||!Array.isArray(m.p)||(c.photos||[]).length>=(c.np||0))return;'
           'let a=c.photos||[];const has=new Set(a.map(p=>p&&p.id));'
           'if(m.c&&!has.has(m.c)){a=[{id:m.c}].concat(a);has.add(m.c)}'
           'c.photos=a.concat(m.p.filter(p=>p&&!has.has(p.id)))})}\n')
PICS_HOOK = 'if((c.photos||[]).length<(c.np||0)){const n0=(c.photos||[]).length;morePics(c).then(()=>{if(curCar===id&&$("detail").open&&(c.photos||[]).length>n0)openCar(id,"pop")})}'


SECOND_OLD = '  const second=(c.photos||[])[1];\n'
HOVER_OLD = ('if(second&&matchMedia("(hover:hover)").matches){\n    const ph=art.querySelector(".ph");let alt=null;\n'
             '    art.addEventListener("mouseenter",()=>{if(alt)return;alt=h("img",{class:"alt",src:thumbUrl(second),alt:""});')
HOVER_NEW = ('if(c.hn||(c.np||0)>(c.photos||[]).length)art.addEventListener("pointerdown",()=>{carData(c)},{passive:true,once:true});\n  '  # the finger is down: the car's file is on its way before the tap lands
             'if((c.np||(c.photos||[]).length)>1&&matchMedia("(hover:hover)").matches){\n    const ph=art.querySelector(".ph");let alt=null;\n'
             '    art.addEventListener("mouseenter",async()=>{if(alt)return;if((c.photos||[]).length<2)await morePics(c);const second=(c.photos||[])[1];if(alt||!second)return;'
             'alt=h("img",{class:"alt",src:thumbUrl(second),alt:""});')


def lazy_photos(repo, html):
    import json
    if OPEN_CAR not in html:
        print('WARN: speedup: openCar hook not found (photos stay inline)', file=sys.stderr)
        return html
    m = re.search(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', html, re.S)
    if not m:
        return html
    inv = json.loads(m.group(2).replace('\\u003c', '<'))
    more = {}
    cover = {}
    KEEP = 2
    if HOVER_OLD in html:
        html = html.replace(HOVER_OLD, HOVER_NEW, 1).replace(SECOND_OLD, '', 1)
        KEEP = 1
        m = re.search(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', html, re.S)
    else:
        print('WARN: speedup: hover photo hook not found (two photos stay inline)', file=sys.stderr)
    for c in inv.get('cars') or []:
        ph = c.get('photos') or []
        for p in ph:
            p.pop('a', None)  # "archived in the admin copy" flag: means nothing to visitors
        if len(ph) > KEEP:
            more[c['id']] = ph[KEEP:]
            if KEEP == 1 and ph[0].get('id'):
                cover[c['id']] = ph[0]['id']
            c['photos'] = ph[:KEEP]
            c['np'] = len(ph)
    if not more:
        return html
    body = json.dumps(more, separators=(',', ':'))
    # still written whole for pages kept from before this change; the page itself now asks car by car
    open(os.path.join(repo, 'cars', 'photos.json'), 'w', encoding='utf-8').write(body)
    _DETAIL['more'] = more
    _DETAIL['cover'] = cover
    js = json.dumps(inv, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    html = html[:m.start(2)] + js + html[m.end(2):]
    html = html.replace(OPEN_CAR, PICS_FN + OPEN_CAR + PICS_HOOK, 1)
    return html


def car_data(repo, html):
    """write car/<id>/d.json for every car that has a description or more photos than its cover, and give the page
    the function that asks for it"""
    import json, hashlib
    if 'carData(c)' not in html:
        return html
    notes, more = _DETAIL['notes'], _DETAIL['more']
    sig = hashlib.sha1()
    n = 0
    for cid in sorted(set(notes) | set(more)):
        safe = re.sub(r'[^A-Za-z0-9-]', '', str(cid))
        if not safe:
            continue
        d = {}
        if more.get(cid):
            d['p'] = more[cid]
            if _DETAIL['cover'].get(cid):
                d['c'] = _DETAIL['cover'][cid]
        if notes.get(cid):
            d['n'] = notes[cid]
        body = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
        folder = os.path.join(repo, 'car', safe)
        os.makedirs(folder, exist_ok=True)
        open(os.path.join(folder, 'd.json'), 'w', encoding='utf-8').write(body)
        sig.update((safe + body).encode())
        n += 1
    fn = DATA_FN.replace('__V__', sig.hexdigest()[:10])
    hook = OPEN_CAR if OPEN_CAR in html else 'function setupReveal(root){'
    if hook not in html:
        print('WARN: speedup: no place for the car data loader', file=sys.stderr)
        return html
    print('car data files:', n, file=sys.stderr)
    return html.replace(hook, fn + hook, 1)


# ---- compact inventory: 1,300+ cars as columns instead of one object per car ----
# Same data, about a third of the text: every field name is written once, and repeated values (brand,
# colour, fuel...) are written once and pointed at. unpackInv() in the page rebuilds the usual state.cars
# before anything else runs, so the rest of the script never notices.
STATE_OLD = 'state=JSON.parse(document.getElementById("inventory").textContent)'
STATE_NEW = 'state=unpackInv(JSON.parse(document.getElementById("inventory").textContent))'
ALPHA = ''.join(chr(i) for i in range(35, 127) if chr(i) not in '<>&\\"')  # '!' = field missing on this car
UNPACK_JS = ('function unpackInv(d){if(!d||!d.k)return d;const A=__A__,n=d.n,at={};for(let i=0;i<A.length;i++)at[A[i]]=i;'
             'const cp=v=>v&&typeof v==="object"?JSON.parse(JSON.stringify(v)):v;'
             'const v=d.c.map(c=>{const t=c[0],r=new Array(n);'
             'if(t===0)for(let i=0;i<n;i++)r[i]=cp(c[1]);'
             'else if(t===1)for(let i=0;i<n;i++){const x=at[c[2][i]];if(x!==undefined)r[i]=cp(c[1][x])}'
             'else if(t===2)for(let i=0;i<n;i++){const x=c[2][i];if(x>=0)r[i]=cp(c[1][x])}'
             'else if(t===3){for(let i=0;i<n;i++)r[i]=c[1][i];for(const i of c[2])r[i]=undefined}'
             'else if(t===6){const M=c[1],T=c[2];for(let i=0;i<n;i++){const row=c[3][i];if(!row)continue;const o={};for(let j=0;j<M.length;j++){if(row[j]===null||row[j]===undefined)continue;o[M[j]]=Object.assign({},T[j],{price:row[j]})}r[i]=o}}'
             'else for(let i=0;i<n;i++)r[i]=c[2][i]||[{id:c[1].substr(i*32,32)}];return r});'
             'const cars=new Array(n);for(let i=0;i<n;i++)cars[i]={__FIELDS__};'
             'd.cars=cars;d.k=d.c=d.n=undefined;return d}\n')


def _pack(inv):
    import json
    cars = inv['cars']
    n = len(cars)
    keys = []
    for c in cars:
        for k in c:
            if k not in keys:
                keys.append(k)
    cols = []
    for k in keys:
        has = [k in c for c in cars]
        if k == 'photos' and all(has):
            ids, odd = [], {}
            for i, c in enumerate(cars):
                ph = c[k]
                if len(ph) == 1 and set(ph[0]) == {'id'} and re.fullmatch(r'[0-9a-f]{32}', str(ph[0]['id'])):
                    ids.append(ph[0]['id'])
                else:
                    ids.append('0' * 32)
                    odd[i] = ph
            cols.append([4, ''.join(ids), odd])
            continue
        if k == 'prices':
            six = _pack_prices(cars, has)
            if six:
                cols.append(six)
                continue
        js = [json.dumps(c[k], ensure_ascii=False) if h else None for c, h in zip(cars, has)]
        uniq = {}
        for x in js:
            if x is not None:
                uniq.setdefault(x, len(uniq))
        vals = [json.loads(x) for x in uniq]
        if len(uniq) == 1 and all(has):
            cols.append([0, vals[0]])
        elif len(uniq) <= len(ALPHA):
            cols.append([1, vals, ''.join('!' if x is None else ALPHA[uniq[x]] for x in js)])
        elif len(uniq) < n * .6:
            cols.append([2, vals, [-1 if x is None else uniq[x] for x in js]])
        else:
            cols.append([3, [c.get(k) for c in cars], [i for i, h in enumerate(has) if not h]])
    out = {a: b for a, b in inv.items() if a != 'cars'}
    out.update(n=n, k=keys, c=cols)
    return out


def _pack_prices(cars, has):
    """type 6: the per-market price objects ({eg:{price,currency,note}, sa:{...}}) as one number per market per car,
    with the other fields written once per market. 130 KB became 12 KB (Jan 2027). None when the shapes differ."""
    markets, tmpl = [], {}
    for c, h in zip(cars, has):
        if not h:
            continue
        v = c['prices']
        if not isinstance(v, dict):
            return None
        for m, o in v.items():
            if not isinstance(o, dict) or 'price' not in o or not isinstance(o['price'], (int, float)) or isinstance(o['price'], bool):
                return None
            rest = {a: b for a, b in o.items() if a != 'price'}
            if m not in tmpl:
                markets.append(m)
                tmpl[m] = rest
            elif tmpl[m] != rest:
                return None
    if not markets:
        return None
    rows = [[c['prices'][m]['price'] if m in c['prices'] else None for m in markets] if h else None for c, h in zip(cars, has)]
    return [6, markets, [tmpl[m] for m in markets], rows]


def _unpack(d):
    """the same as unpackInv() in the page: proves the packed copy gives back exactly the same cars"""
    n, cars = d['n'], [{} for _ in range(d['n'])]
    at = {ch: i for i, ch in enumerate(ALPHA)}
    for k, c in zip(d['k'], d['c']):
        t = c[0]
        miss = set(c[2]) if t == 3 else ()
        for i in range(n):
            if t == 0:
                cars[i][k] = c[1]
            elif t == 1:
                if c[2][i] in at:
                    cars[i][k] = c[1][at[c[2][i]]]
            elif t == 2:
                if c[2][i] >= 0:
                    cars[i][k] = c[1][c[2][i]]
            elif t == 3:
                if i not in miss:
                    cars[i][k] = c[1][i]
            elif t == 6:
                row = c[3][i]
                if row is not None:
                    cars[i][k] = {m: dict(c[2][j], price=row[j]) for j, m in enumerate(c[1]) if row[j] is not None}
            else:
                cars[i][k] = c[2][str(i)] if str(i) in c[2] else [{'id': c[1][i * 32:i * 32 + 32]}]
    return cars


def compact_inventory(html):
    import json
    m = re.search(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', html, re.S)
    if not m or STATE_OLD not in html or 'let state;' not in html:
        return html
    inv = json.loads(m.group(2).replace('\\u003c', '<'))
    if not inv.get('cars'):
        return html
    packed = _pack(inv)
    if not all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', k) for k in packed['k']):
        return html
    # one object literal with every field spelled out: the browser builds 1,300 of these several times
    # faster than adding the fields one by one (a field a car doesn't have comes out undefined)
    fields = ','.join(f'{k}:v[{i}][i]' for i, k in enumerate(packed['k']))
    js = json.dumps(packed, ensure_ascii=False, separators=(',', ':'))
    if _unpack(json.loads(js)) != inv['cars']:
        print('WARN: speedup: compact inventory does not match, kept the plain one', file=sys.stderr)
        return html
    html = html[:m.start(2)] + js.replace('<', '\\u003c') + html[m.end(2):]
    html = html.replace('let state;', UNPACK_JS.replace('__A__', json.dumps(ALPHA)).replace('__FIELDS__', fields) + 'let state;', 1)
    return html.replace(STATE_OLD, STATE_NEW, 1)


# ---- WebP car photos (same picture, ~25% smaller); the .jpg files stay as the fallback ----
WEBP_FALLBACK = ('<script id="webp-fallback">addEventListener("error",function(e){var t=e.target;'
                 'if(t&&t.tagName==="IMG"&&/\\.webp(\\?|$)/.test(t.currentSrc||t.src)&&!t.dataset.jpg){t.dataset.jpg=1;'
                 'if(t.srcset)t.srcset=t.srcset.replace(/\\.webp/g,".jpg");t.src=t.src.replace(/\\.webp/g,".jpg")}},true)</script>')
PHOTO_OLD = ('const photoUrl=p=>p&&p.id?"assets/cars/"+encodeURIComponent(p.id)+".jpg":"";',
             'const thumbUrl=p=>p&&(p.t||p.id)?"assets/cars/"+encodeURIComponent(p.t||p.id)+".jpg":"";',
             'photoUrl(p).replace(/\\.jpg$/,"-m.jpg")')
PHOTO_NEW = ('const photoUrl=p=>p&&p.id?"assets/cars/"+encodeURIComponent(p.id)+".webp":"";',
             'const thumbUrl=p=>p&&(p.t||p.id)?"assets/cars/"+encodeURIComponent(p.t||p.id)+(p.t?".webp":"-m.webp"):"";',
             'photoUrl(p).replace(/\\.webp$/,"-m.webp")')
_IMG_TAG = re.compile(r'<img\b[^>]*>')
_CAR_JPG = re.compile(r'(assets/cars/)([0-9a-f]{32}(?:-m)?)\.jpg')


def webp_html(html, repo, main=False):
    """Point car photos in <img> tags at the .webp copy when it exists; og:image, JSON-LD
    and share links keep the .jpg (WhatsApp/Facebook previews)."""
    if main:
        if PHOTO_OLD[0] in html:
            for o, n in zip(PHOTO_OLD, PHOTO_NEW):
                html = html.replace(o, n, 1)
    def fix(m):
        def one(mm):
            # a photo not copied in yet will get its .webp from optimize_photos.py right after this build
            # (the sync builds first, then fetches and optimizes), so new cars get WebP on their first sync too;
            # a missing .webp still falls back to .jpg in the browser (webp-fallback)
            base = os.path.join(repo, 'assets', 'cars', mm.group(2))
            if os.path.exists(base + '.webp') or not os.path.exists(base + '.jpg'):
                return mm.group(1) + mm.group(2) + '.webp'
            return mm.group(0)
        return _CAR_JPG.sub(one, m.group(0))
    html = _IMG_TAG.sub(fix, html)
    if ('.webp' in html) and 'id="webp-fallback"' not in html:
        i = html.find('</head>')
        if i > 0:
            html = html[:i] + WEBP_FALLBACK + html[i:]
    return html


def webp_pages(repo):
    for top in ('car', 'cars', 'saudi', 'egypt', 'en', 'sold'):
        for root, _, files in os.walk(os.path.join(repo, top)):
            for fn in files:
                if fn.endswith('.html'):
                    p = os.path.join(root, fn)
                    s = open(p, encoding='utf-8').read()
                    t = webp_html(s, repo)
                    if '</body>' in t:
                        t = instant(t)
                    if t != s:
                        open(p, 'w', encoding='utf-8').write(t)


def favicon(repo):
    out = os.path.join(repo, 'assets', 'favicon-64.png')
    src = os.path.join(repo, 'assets', 'logo-t.png')
    if os.path.exists(out) or not os.path.exists(src):
        return
    from PIL import Image
    im = Image.open(src).convert('RGBA')
    im.thumbnail((64, 64), Image.LANCZOS)
    canvas = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    canvas.paste(im, ((64 - im.width) // 2, (64 - im.height) // 2), im)
    canvas.save(out, 'PNG', optimize=True)


# ---- fonts from our own site, cut down to the letters we use (~120 KB instead of ~330 KB, no third-party connections) ----
# files in assets/fonts were made once with pyftsubset from the open-licensed originals (OFL.txt)
_AR = 'U+060C,U+061B,U+061F,U+0621-063A,U+0640-0652,U+0660-066C,U+0670,U+067E,U+0686,U+06A4,U+06AF,U+200C-200F'
_LA = 'U+0020-007E,U+00A0,U+00AB,U+00B0,U+00B2,U+00B7,U+00BB,U+00D7,U+2013,U+2014,U+2018-201E,U+2022,U+2026,U+2190-2193,U+2212'


def own_fonts(repo, t):
    css = ''
    for fam, short, ws in (('Noto Kufi Arabic', 'kufi', (500, 700, 800)), ('IBM Plex Sans Arabic', 'plex', (400, 500, 600))):
        for w in ws:
            for sub, rng in (('arabic', _AR), ('latin', _LA)):
                fn = f'assets/fonts/{short}-{sub}-{w}.woff2'
                if not os.path.exists(os.path.join(repo, fn)):
                    print('WARN: speedup: missing', fn, '(kept Google Fonts)', file=sys.stderr)
                    return t
                css += (f'@font-face{{font-family:"{fam}";font-weight:{w};font-display:swap;'
                        f'src:url(/{fn}) format("woff2");unicode-range:{rng}}}')
    h = t.find('</head>')
    head, rest = t[:h], t[h:]
    head = re.sub(r'<noscript><link rel="stylesheet" href="https://fonts\.googleapis\.com/[^>]*></noscript>', '', head)
    head = re.sub(r'<link [^>]*https://fonts\.(?:googleapis|gstatic)\.com[^>]*>', '', head)
    # the page's own markup repeats the two "connect early" hints after </head>; the fonts are served from this site,
    # so each hint only made the phone open a connection it never used
    k = rest.find('<script id="main">')
    if k > 0:
        rest = re.sub(r'<link rel="preconnect" href="https://fonts\.(?:googleapis|gstatic)\.com"[^>]*>', '', rest[:k]) + rest[k:]
    # first visit: the car photos go first and the fonts load after them; later visits have the fonts on the phone already.
    # The one exception is the heading weight (Kufi 700, 2 x 16 KB): it is asked for at once and before the page is
    # painted, because PageSpeed (2 Jan 2027) showed the hero jumping when that font arrived after the page had settled
    # (CLS 0.145, the one amber figure on the home page). Painted with it from the start, nothing moves.
    early = ''.join(f for f in re.findall(r'@font-face\{[^}]*\}', css) if 'kufi' in f and 'font-weight:700' in f)
    css = css.replace(early, '')
    head += ('<link rel="preload" href="/assets/fonts/kufi-arabic-700.woff2" as="font" type="font/woff2" crossorigin>'
             '<style id="fonts-h">' + early + '</style>')
    return (head + '<style id="fonts" media="not all">' + css + '</style><script>(function(){var f=function(){document.getElementById("fonts").media="all"},n=navigator.serviceWorker;'
            'if(n&&n.controller)f();else addEventListener("load",f)})()</script>' + rest)


# ---- car covers: only the newest 48 travel ahead of the page script; the other ~1,500 ids follow right after it ----
COV_HOOK = 'state.pricing=Object.assign({},PDEF,state.pricing||{});'
# The list is keyed by car, not by position, so a page kept from an earlier build can take a newer list and still
# give every car its own cover. It is asked for at low priority once the first cards are on screen; a failed try is
# repeated once, and until it lands the older cars show the grey outline they already show today.
# It lands after the first cards are drawn, so only what is showing a placeholder is redrawn: the grid, the "seen
# lately" strip, or the open car. A link that opens straight on a filter or a car asks for it at high priority.
COV_JS = ('let _covN=0;function covLoad(){fetch("cars/cov.json?v=__V__",{priority:location.hash.length>1?"high":"low"}).then(r=>r.ok?r.json():Promise.reject()).then(m=>{const got=new Set();'
          'for(const c of state.cars){const id=m[c.id];if(!id||(c.photos||[]).some(p=>p&&p.id===id))continue;c.photos=[{id}].concat(c.photos||[]);got.add(c.id)}'
          'if(document.querySelector("#grid .ph svg.sil"))render();else if(document.querySelector("#recentRow .sil-box"))renderRecent();'
          'if($("detail").open&&curCar&&got.has(curCar))openCar(curCar,"pop")}).catch(()=>{if(_covN++<1)setTimeout(covLoad,4000)})}\n'
          'setTimeout(covLoad,0);\n')
COV_AHEAD = 48


def split_covers(html, repo=None):
    import json, hashlib
    m = re.search(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', html, re.S)
    if not m or COV_HOOK not in html:
        print('WARN: speedup: cover split skipped', file=sys.stderr)
        return html
    d = json.loads(m.group(2).replace('\\u003c', '<'))
    if 'k' not in d or 'photos' not in d['k'] or 'added' not in d['k']:
        return html
    col = d['c'][d['k'].index('photos')]
    if col[0] != 4:
        return html
    n, cars = d['n'], _unpack(d)
    # the covers that travel with the page are those of the cars a visitor sees first: the newest
    order = sorted((i for i in range(n) if cars[i].get('status') != 'sold'), key=lambda i: -(cars[i].get('added') or 0))
    keep = set(order[:COV_AHEAD]) | {int(i) for i in col[2]}
    flags = ''.join('0' if i in keep else '1' for i in range(n))
    # type 5: like type 4, but only the ids marked "0" are here; the rest arrive with #cov
    d['c'][d['k'].index('photos')] = [5, ''.join(col[1][i * 32:i * 32 + 32] for i in range(n) if i in keep), col[2], flags]
    old = 'else for(let i=0;i<n;i++)r[i]=c[2][i]||[{id:c[1].substr(i*32,32)}];return r'
    if html.count(old) != 1:
        print('WARN: speedup: cover split hook not found', file=sys.stderr)
        return html
    a = html[:m.start(2)] + json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c') + html[m.end(2):]
    a = a.replace(old, 'else{let j=0;for(let i=0;i<n;i++)if(c[3][i]==="1")r[i]=[];else{r[i]=c[2][i]||[{id:c[1].substr(j*32,32)}];j++}}return r', 1)
    if not repo:
        return html
    ids = [str(cars[i].get('id') or '') for i in range(n)]
    if len(set(ids)) != n or not all(ids):
        print('WARN: speedup: cover split skipped (car ids not unique)', file=sys.stderr)
        return html
    body = json.dumps({ids[i]: col[1][i * 32:i * 32 + 32] for i in range(n) if i not in keep}, separators=(',', ':'))
    os.makedirs(os.path.join(repo, 'cars'), exist_ok=True)
    open(os.path.join(repo, 'cars', 'cov.json'), 'w', encoding='utf-8').write(body)
    return a.replace(COV_HOOK, COV_JS.replace('__V__', hashlib.sha1(body.encode()).hexdigest()[:10]) + COV_HOOK, 1)


# ---- repeat visits: car photos never change under the same id, so the browser keeps them ----
# Pages: the copy kept from the last visit (up to 12 hours old) opens at once, and the current one is fetched
# behind it. If the site was rebuilt in between, the page is told so and swaps itself (see SW_REG), so nobody is
# left reading old prices. Older than 12 hours: the network answers, and the kept copy is only for being offline.
# The host sends the deploy id in an X-V header on every answer (see tools/cf/build.mjs). A kept page remembers the
# id it came with, so "is there a newer one?" is a headers-only request; the page itself is fetched again only
# after a new deploy. Without that header (any other host) the page is simply fetched again, as before.
SW_JS = r"""const C='afc-photos-v1',P='afc-pages-v1',MAX=432e5;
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
"""
# a newer build arrived behind the kept copy: swap at once if the visitor hasn't started, otherwise offer it
SW_REG = ('<script id="sw-reg">if("serviceWorker"in navigator&&isSecureContext){(function(){var n=navigator.serviceWorker,t=0;'
          '["pointerdown","keydown","wheel","touchstart"].forEach(function(k){addEventListener(k,function(){t=1},{passive:true,once:true})});'
          'n.addEventListener("message",function(e){if(e.data==="af-gone"){location.reload();return}if(e.data!=="af-new")return;var l=0;try{l=+sessionStorage.getItem("afNew")||0}catch(x){}'
          'if(Date.now()-l<6e4)return;function go(){try{sessionStorage.setItem("afNew",Date.now())}catch(x){}location.reload()}'
          'if(!t&&scrollY<80&&!document.querySelector("dialog[open]"))return go();'
          'if(document.getElementById("afNew"))return;var b=document.createElement("button");b.id="afNew";b.type="button";'
          'b.textContent="فيه عربيات وأسعار أحدث — اضغط للتحديث";b.style.cssText="position:fixed;z-index:9;bottom:86px;left:50%;transform:translateX(-50%);'
          'white-space:nowrap;background:#002838;color:#fff;border:1px solid #fff5;border-radius:99px;padding:11px 18px;font:600 14px/1.4 inherit;font-family:inherit;box-shadow:0 6px 24px #0005;cursor:pointer";'
          'b.onclick=go;document.body.appendChild(b)});n.startMessages&&n.startMessages();'
          'addEventListener("load",function(){setTimeout(function(){n.register("/sw.js").then(function(){return n.ready}).then(function(r){'
          'var c=navigator.connection;if(!(c&&c.saveData)&&r.active)r.active.postMessage("af-home")}).catch(function(){})},3000)})})()}</script>')

# ---- the next page gets ready before the tap lands ----
# Chrome/Edge/Samsung: fetched when a link is pointed at, drawn from the moment the finger goes down. Safari: fetched on touch.
NEXT = ('<script type="speculationrules">{"prefetch":[{"where":{"and":[{"href_matches":["/car/*","/cars/*","/saudi/*","/egypt/*","/en/*","/sold/*","/"]},{"not":{"href_matches":"/*#*"}}]},"eagerness":"moderate"}],'
        '"prerender":[{"where":{"href_matches":["/car/*","/cars/*","/saudi/*","/egypt/*","/en/*","/sold/*"]},"eagerness":"conservative"}]}</script>'
        '<script>if(!(HTMLScriptElement.supports&&HTMLScriptElement.supports("speculationrules")))addEventListener("touchstart",function(e){'
        'var a=e.target.closest&&e.target.closest("a[href]");if(a&&a.origin===location.origin&&/^\\/(car|cars|saudi|egypt|en|sold)\\//.test(a.pathname))fetch(a.href).catch(function(){})},{passive:true})</script>')


def instant(t):
    import hashlib
    t = re.sub(r'<meta name="af-build" content="\w+">', '', t)
    if 'id="sw-reg"' not in t:
        i = t.rfind('</body>')
        t = t[:i] + SW_REG + NEXT + t[i:]
    h = hashlib.sha1(t.encode()).hexdigest()[:10]
    return t.replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="af-build" content="' + h + '">', 1)


GRID_OLD = 'grid.replaceChildren(...(list.length?list.map(card):'
GRID_NEW = ('const my=++_rg,first=_boot&&location.hash.length<2?6:list.length;_boot=false;'
            'if(list.length>first){const rest=list.slice(first);const step=()=>{if(my!==_rg||!rest.length)return;grid.append(...rest.splice(0,4).map(card));setTimeout(step,0)};setTimeout(step,0)}'
            'grid.replaceChildren(...(list.length?list.slice(0,first).map(card):')


# A car's photos turn by themselves every 2 seconds once its window is open. They stop for good (for that car) at the
# first touch, click, wheel or key on the photos; they wait while the photos are off screen, the tab is hidden or the
# full-screen viewer is open; and never start for a visitor who asked for less motion or for data saving.
# Each next photo is fetched one step ahead, and the turn waits for it to arrive.
AUTO_HOOK = 'setI(0);\n  const d=$("detail");if(!d.open)d.showModal();'
AUTO_AT = 'function goSlide(track,i,smooth){'
AUTO_FN = ('let _apT=0,_apOff="";\n'
           'function autoPlay(track,n,getI,id){clearInterval(_apT);const cn=navigator.connection;\n'
           '  if(n<2||_apOff===id||(cn&&cn.saveData)||matchMedia("(prefers-reduced-motion: reduce)").matches)return;\n'
           '  const stop=()=>{clearInterval(_apT);_apOff=id},main=track.parentNode,th=main&&main.nextElementSibling;\n'
           '  for(const el of [main,th])if(el)for(const k of ["pointerdown","touchstart","wheel","keydown"])el.addEventListener(k,stop,{passive:true,once:true});\n'
           '  const warm=i=>{const s=track.children[i];if(s)s.querySelectorAll("img").forEach(m=>{if(m.loading==="lazy")m.loading="eager"})};warm(1);\n'
           '  _apT=setInterval(()=>{if(!track.isConnected||!$("detail").open){clearInterval(_apT);return}\n'
           '    if(document.hidden||$("viewer").open)return;const r=track.getBoundingClientRect();if(r.bottom<80||r.top>innerHeight-80)return;\n'
           '    const i=(getI()+1)%n,s=track.children[i],im=s&&s.querySelector("img.fg");if(im&&!im.complete){warm(i);return}\n'
           '    goSlide(track,i,i>0);warm((i+1)%n)},2000)}\n')
SORT_OPT = '<option value="km">الممشى: الأقل</option>'
SORT_OLD = 's==="km"?num(a.km)-num(b.km):'
SORT_NEW = SORT_OLD + 's==="km-d"?((b.km==null||b.km==="")?-1:Number(b.km))-((a.km==null||a.km==="")?-1:Number(a.km)):'
THUMB_OLD = 'if(b&&b.scrollIntoView)b.scrollIntoView({block:"nearest",inline:"nearest"})'
THUMB_NEW = 'if(b&&thumbs.scrollTo)thumbs.scrollTo({left:b.offsetLeft-thumbs.offsetLeft-(thumbs.clientWidth-b.offsetWidth)/2,behavior:"smooth"})'


def tune(t, repo=None):
    """Small public-copy tweaks, each skipped quietly if its target text is gone."""
    # phones: the hero sits under a dark gradient, so the 800px file is plenty (the 1080px one was picked on 2.6x screens)
    # phones get a 560px copy (24 KB instead of 51): the photo sits under a dark gradient there and shows no difference
    _hs = ('assets/hero-bmw-560.webp 560w, ' if (repo and os.path.exists(os.path.join(repo, 'assets', 'hero-bmw-560.webp'))) else '') + 'assets/hero-bmw-800.webp 800w, assets/hero-bmw.webp 1080w'
    _hz = ('(max-width:480px) 40vw, ' if _hs.startswith('assets/hero-bmw-560') else '') + '(max-width:760px) 62vw, 100vw'
    t = t.replace('imagesrcset="assets/hero-bmw-800.webp 800w, assets/hero-bmw.webp 1080w" imagesizes="100vw"',
                  'imagesrcset="' + _hs + '" imagesizes="' + _hz + '"')
    t = t.replace('srcset="assets/hero-bmw-800.webp 800w, assets/hero-bmw.webp 1080w" sizes="100vw"',
                  'srcset="' + _hs + '" sizes="' + _hz + '"')
    # first filter-bar render read scrollLeft, forcing a full-page layout in the middle of the start-up script
    t = t.replace('const sl=bar.scrollLeft;bar.replaceChildren(all,...pills);bar.scrollLeft=sl;',
                  'const sl=bar.firstChild?bar.scrollLeft:0;bar.replaceChildren(all,...pills);if(sl)bar.scrollLeft=sl;')
    # start-up drew the filter bar twice (refreshBrandOptions, then again inside render)
    t = t.replace('refreshBrandOptions();render();fromHash();setupReveal();loadViews();', 'render();fromHash();setupReveal();loadViews();')
    # first draw: 6 cards in the start-up script, the rest of the page of 24 in small steps right after it,
    # so taps and scrolling are not held up (a link to a section, /#branches, still draws them all at once)
    if GRID_OLD in t and 'function render(){' in t:
        t = t.replace(GRID_OLD, GRID_NEW, 1).replace('function render(){', 'let _rg=0,_boot=true;\nfunction render(){', 1)
    elif GRID_NEW not in t:
        print('WARN: speedup: grid hook not found', file=sys.stderr)
    # one more way to sort: highest mileage first (cars with no mileage written go last)
    if SORT_OPT in t and SORT_OLD in t:
        t = t.replace(SORT_OPT, SORT_OPT + '\n          <option value="km-d">الممشى: الأعلى</option>', 1).replace(SORT_OLD, SORT_NEW, 1)
    elif 'value="km-d"' not in t:
        print('WARN: speedup: sort hook not found', file=sys.stderr)
    # a car's photos turn by themselves in its window (see AUTO_FN)
    if AUTO_HOOK in t and AUTO_AT in t and 'function autoPlay(' not in t:
        t = t.replace(AUTO_HOOK, 'setI(0);autoPlay(track,photos.length,()=>gi,c.id);' + AUTO_HOOK[len('setI(0);'):], 1).replace(AUTO_AT, AUTO_FN + AUTO_AT, 1)
        # marking the current thumbnail moved the whole window to bring it on screen; now only the strip itself moves
        t = t.replace(THUMB_OLD, THUMB_NEW, 1)
    elif 'function autoPlay(' not in t:
        print('WARN: speedup: photo auto-play hook not found', file=sys.stderr)
    # sections far below the fold skip layout and paint until they come near the screen
    cv = '<style id="cv">#grid .card{content-visibility:auto;contain-intrinsic-size:auto 420px}@media (max-width:640px){#grid .card{contain-intrinsic-size:auto 470px}}</style>'
    # jumping to a section (menu links, /#branches) needs real card heights, so the skip is switched off first
    cv += ('<script>if(location.hash.length>1)document.getElementById("cv").remove();'
           'document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest(\'a[href^="#"]\');'
           'if(a){var s=document.getElementById("cv");if(s)s.remove()}},true)</script>')
    if 'id="cv"' not in t and '</head>' in t:
        t = t.replace('</head>', cv + '</head>', 1)
    return t


def run(repo):
    favicon(repo)
    open(os.path.join(repo, 'sw.js'), 'w', encoding='utf-8').write(SW_JS)
    p = os.path.join(repo, 'index.html')
    s = open(p, encoding='utf-8').read()
    t = speedup(s)
    t = lazy_notes(repo, t)
    t = lazy_photos(repo, t)
    t = car_data(repo, t)
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from strip_admin import strip_admin, scrub
        t = strip_admin(t)
        t = scrub(t)
    except Exception as e:
        print('WARN: strip_admin skipped:', e, file=sys.stderr)
    t = webp_html(t, repo, main=True)
    t = tune(t, repo)
    try:
        import extras as _ex
        t = _ex.deal_ui(t)
        t = _ex.header_ui(t, os.path.exists(os.path.join(repo, 'sold', 'index.html')), os.path.exists(os.path.join(repo, 'parts', 'index.html')),
                           os.path.exists(os.path.join(repo, 'equipment', 'index.html')), os.path.exists(os.path.join(repo, 'advisor', 'index.html')))
    except Exception as e:
        print('WARN: best-value order skipped:', e, file=sys.stderr)
    t = compact_inventory(t)
    t = split_covers(t, repo)
    t = own_fonts(repo, t)
    if '<link rel="icon" type="image/png" sizes="64x64" href="assets/favicon-64.png">' in t and not os.path.exists(os.path.join(repo, 'assets', 'favicon-64.png')):
        t = t.replace('href="assets/favicon-64.png"', 'href="assets/logo.png"')
    if REVEAL_NEW not in t and 'el.dataset.rvi=i;io.observe(el)' not in t:
        print('WARN: speedup: reveal hook not found', file=sys.stderr)
    # the filter sheet (tools/filter_ui.*); if the page's own filter code ever changes, keep that one and say so
    try:
        import filter_ui
        t = filter_ui.apply(repo, t)
    except Exception as e:
        print('WARN: new filter skipped, the old one stays:', e, file=sys.stderr)
    # price-drop badge + filter and the "tell me" buttons (tools/extras.py); skipped whole if the page's code changed
    try:
        import extras
        t = extras.apply(t)
        t = extras.a11y(t)
    except Exception as e:
        print('WARN: extras skipped:', e, file=sys.stderr)
    t = instant(t)
    if t != s:
        open(p, 'w', encoding='utf-8').write(t)
    webp_pages(repo)


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '.')
