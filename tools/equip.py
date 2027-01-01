"""The equipment section (owner asked for it on 2027-01-01): farm machines, diggers and loaders, forklifts.

It is a showroom of its own at /equipment/, with a link in the header, and never mixes with the cars: the items live in
their own list in the dashboard (state.equip, typed in by hand there) and the home page is not given that list at all.
Each item gets a page, /equipment/<id>/, with the same photo viewer as a car page.

A price shows only where the owner typed one (Saudi riyals, Egyptian pounds, or both); otherwise the item says
"price on request". An item with no photo on the site yet waits for the next run, like a new car does.
Nothing here is read from the cars, and nothing private exists on an item: every field below is meant for the page."""
import html, json, os, re, sys, urllib.parse
E = lambda t: html.escape(str(t), quote=True)

CATS = (('agri', 'جرارات ومعدات زراعية', 'زراعية'), ('dig', 'حفارات ولوادر', 'حفارات ولوادر'), ('fork', 'كلاركات', 'كلاركات'))
CAT = {k: v for k, v, _ in CATS}
SA_WA, EG_WA = '966569634665', '201113298457'
HEX = re.compile(r'[0-9a-f]{32}')


def _num(v, lo, hi):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else None


def clean(raw):
    """the dashboard's list, checked field by field; hidden items and items that make no sense are left out"""
    out, seen = [], set()
    for d in raw if isinstance(raw, list) else []:
        if not isinstance(d, dict):
            continue
        i, name = str(d.get('id') or ''), ' '.join(str(d.get('name') or '').split())[:120]
        if not re.fullmatch(r'e[a-z0-9]{5,15}', i) or i in seen or not name or d.get('cat') not in CAT:
            continue
        if d.get('status') not in ('available', 'sold'):
            continue
        seen.add(i)
        it = {'id': i, 'cat': d['cat'], 'name': name, 'status': d['status']}
        for k in ('brand', 'model'):
            v = ' '.join(str(d.get(k) or '').split())[:60]
            if v:
                it[k] = v
        note = str(d.get('note') or '').strip()[:1500]
        if note:
            it['note'] = note
        for k, lo, hi in (('year', 1960, 2035), ('hours', 0, 200000), ('sa', 1, 10 ** 9), ('eg', 1, 10 ** 10)):
            v = _num(d.get(k), lo, hi)
            if v is not None:
                it[k] = int(v)
        it['photos'] = [{'id': p['id']} for p in (d.get('photos') or []) if isinstance(p, dict) and HEX.fullmatch(str(p.get('id') or ''))][:30]
        it['added'] = str(d.get('added') or '')[:10] if re.fullmatch(r'\d{4}-\d\d-\d\d.*', str(d.get('added') or '')) else ''
        out.append(it)
    return out


def photo_ids(raw):
    """every photo id of every item in the dashboard, hidden ones too (the site must fetch and keep them)"""
    return [{'id': p['id']} for d in (raw if isinstance(raw, list) else []) if isinstance(d, dict)
            for p in (d.get('photos') or []) if isinstance(p, dict) and HEX.fullmatch(str(p.get('id') or ''))]


def _prices(it):
    rows = []
    if it.get('sa'):
        rows.append(('السعودية', f"{it['sa']:,} ر.س"))
    if it.get('eg'):
        rows.append(('مصر', f"{it['eg']:,} ج.م"))
    return rows


def _facts(it):
    return [x for x in (str(it['year']) if it.get('year') else '', f"{it['hours']:,} ساعة" if it.get('hours') is not None else '', it.get('brand') or '') if x]


CSS = (':root{--gold:#F0C56A;--acc:#D2241F}'
       '.eh{margin:0 0 18px}.eh h1{margin:0 0 4px}.eh p{margin:0;color:var(--mut)}'
       '.ef{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 18px}.ef button{font:inherit;font-weight:700;min-height:44px;padding:0 1.1rem;border-radius:999px;border:1.5px solid var(--line);background:var(--card);color:inherit;cursor:pointer}'
       '.ef button[aria-pressed=true]{background:var(--navy);border-color:var(--navy);color:#fff}@media (prefers-color-scheme:dark){.ef button[aria-pressed=true]{background:#F0C56A;border-color:#F0C56A;color:#2A1E04}}'
       '.eg{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px;list-style:none;margin:0;padding:0}@media (max-width:560px){.eg{grid-template-columns:1fr}}'
       '.ec{position:relative;background:var(--card);border:1px solid var(--line);border-radius:18px;overflow:hidden;display:flex;flex-direction:column}'
       '.ec img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;background:var(--line)}'
       '.ec .tg{position:absolute;top:10px;inset-inline-start:10px;background:#002838E6;color:#fff;border-radius:999px;font-size:.78rem;font-weight:700;padding:.1rem .7rem}.ec .tg.sold{background:#B3261E}'
       '.ec .bd{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1}.ec h2{font-size:1.08rem;font-weight:800;line-height:1.5;margin:0}'
       '.ec h2 a{color:inherit;text-decoration:none}.ec h2 a::after{content:"";position:absolute;inset:0}.ec h2 a:focus-visible{outline:none}.ec:has(a:focus-visible){outline:3px solid #2F7FB5;outline-offset:2px}'
       '.ec .fx{display:flex;flex-wrap:wrap;gap:6px;margin:0;padding:0;list-style:none}.ec .fx li{background:var(--bg);border-radius:8px;padding:0 .55rem;font-size:.85rem}'
       '.ec .pr{margin:auto 0 0;padding-top:4px;font-weight:800;font-size:1.05rem;line-height:1.6}.ec .pr small{font-weight:500;color:var(--mut);font-size:.82rem;margin-inline-end:.4em}.ec .pr.ask{font-weight:700;color:var(--mut);font-size:.95rem}'
       '.ec.is-sold img{filter:grayscale(.6);opacity:.8}'
       '.none{background:var(--card);border:1px dashed var(--line);border-radius:18px;padding:36px 20px;text-align:center;color:var(--mut)}.none b{display:block;color:var(--fg);font-size:1.15rem;margin-bottom:4px}'
       '.was{display:flex;gap:10px;flex-wrap:wrap;justify-content:center;margin-top:16px}.was a{background:#117A43;color:#fff;text-decoration:none;font-weight:700;border-radius:12px;padding:.6rem 1.2rem;min-height:44px}'
       '[hidden]{display:none!important}')
# the item page: the car page's photo viewer and bottom bar on this section's shell
ITEM_CSS = ('main{max-width:900px;padding-top:calc(92px + env(safe-area-inset-top,0px))}'
            '.crumbs{font-size:.9rem;color:var(--mut);margin:0 0 6px}.crumbs a{color:inherit}'
            '.spec{width:100%;border-collapse:collapse;background:var(--card);border-radius:14px;overflow:hidden;margin:0 0 14px}.spec th,.spec td{text-align:start;padding:.55rem .9rem;border-bottom:1px solid var(--line)}'
            '.spec tr:last-child th,.spec tr:last-child td{border-bottom:0}.spec th{color:var(--mut);font-weight:500;width:42%}'
            '.desc{background:var(--card);border-radius:14px;padding:14px 16px;margin:0 0 14px;white-space:pre-line}.back{display:inline-block;margin:6px 0 0;color:inherit;font-weight:700}'
            '.bar .in a+a{background:#0B5A34}.soldnote{background:#FDECEA;color:#8C1D18;border-radius:12px;padding:.6rem .9rem;font-weight:700;margin:0 0 14px}')
LIST_JS = ('<script>(function(){var B=[].slice.call(document.querySelectorAll(".ef button")),C=[].slice.call(document.querySelectorAll(".eg>li")),N=document.getElementById("en");'
           'function show(k){var n=0;C.forEach(function(c){var on=!k||c.dataset.cat===k;c.hidden=!on;if(on)n++});B.forEach(function(b){b.setAttribute("aria-pressed",String((b.dataset.cat||"")===(k||"")))});'
           'if(N)N.textContent=n+" معدة"}'
           'B.forEach(function(b){b.addEventListener("click",function(){var k=b.dataset.cat||"";show(k);try{history.replaceState(null,"",k?"#"+k:location.pathname)}catch(e){}})});'
           'var h=location.hash.slice(1);if(h&&B.some(function(b){return b.dataset.cat===h}))show(h)})();</script>')


def _shell(site, sold, path, title, desc, body, css, script, image, ld):
    import extras, parts
    nav = extras.nav_html(' hidden=""', sold, True, site, True, True).replace(f'<a href="{site}equipment/">', f'<a href="{site}equipment/" aria-current="page">')
    return f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)} | أفندينا موتورز</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="{site}{path}"><meta name="theme-color" content="#002838">
<meta property="og:type" content="website"><meta property="og:site_name" content="أفندينا موتورز"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{site}{path}"><meta property="og:image" content="{E(image)}">
<link rel="icon" type="image/png" sizes="64x64" href="{site}assets/favicon-64.png"><link rel="apple-touch-icon" href="{site}assets/apple-touch-icon.png">
<link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/kufi-arabic-500.woff2">
<style>{parts.FONT}{parts.CSS}{css}</style>{extras.nav_css()}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False, separators=(",", ":")).replace("<", chr(92) + "u003c")}</script></head>
<body>{nav}
<main>{body}</main>
{parts.footer(site)}
{extras.HEAD_JS}{script}
</body></html>'''


def _wa(num, it, site):
    text = f"السلام عليكم، أستفسر عن {it['name']}" + (f" موديل {it['year']}" if it.get('year') else '') + f"\nكود: {it['id']}\n{site}equipment/{it['id']}/"
    return 'https://wa.me/' + num + '?text=' + urllib.parse.quote(text)


def _list(site, sold, items, pic):
    cats = [(k, lab) for k, lab, _ in CATS if any(it['cat'] == k for it in items)]
    chips = ''
    if len(cats) > 1:
        chips = ('<div class="ef" role="group" aria-label="نوع المعدة"><button type="button" aria-pressed="true">الكل</button>'
                 + ''.join(f'<button type="button" data-cat="{k}" aria-pressed="false">{E(lab)}</button>' for k, lab in cats) + '</div>')
    cards = ''
    for n, it in enumerate(items):
        pr = _prices(it)
        price = ''.join(f'<div class="pr"><small>{E(c)}</small>{E(a)}</div>' for c, a in pr) or '<div class="pr ask">السعر عند الطلب</div>'
        facts = ''.join(f'<li>{E(x)}</li>' for x in _facts(it))
        soldc = it['status'] == 'sold'
        cards += (f'<li class="ec{" is-sold" if soldc else ""}" data-cat="{it["cat"]}"><img src="{E(pic["small"](it["photos"][0]))}" alt="{E(it["name"])}" width="640" height="480"{"" if n < 3 else " loading=" + chr(34) + "lazy" + chr(34)} decoding="async">'
                  f'<span class="tg{" sold" if soldc else ""}">{"اتباعت" if soldc else E(dict((k, s) for k, _, s in CATS)[it["cat"]])}</span>'
                  f'<div class="bd"><h2><a href="{site}equipment/{it["id"]}/">{E(it["name"])}</a></h2>' + (f'<ul class="fx">{facts}</ul>' if facts else '') + price + '</div></li>')
    if items:
        grid = chips + f'<p class="mut" id="en" style="margin:0 0 12px;color:var(--mut)">{len(items)} معدة</p><ul class="eg">{cards}</ul>'
    else:
        grid = ('<div class="none"><b>بنجهّز المعروضات</b>المعدات هتتعرض هنا قريب. لو محتاج معدة معينة كلمنا على واتساب.'
                f'<div class="was"><a href="https://wa.me/{EG_WA}">واتساب مصر</a><a href="https://wa.me/{SA_WA}">واتساب السعودية</a></div></div>')
    body = ('<div class="eh"><h1>المعدات الزراعية والثقيلة</h1><p>جرارات ومعدات زراعية، حفارات ولوادر، وكلاركات. افتح أي معدة للصور والتفاصيل والتواصل على واتساب.</p></div>' + grid)
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "المعدات الزراعية والثقيلة — أفندينا موتورز", "url": site + "equipment/", "inLanguage": "ar",
          "isPartOf": {"@type": "WebSite", "name": "أفندينا موتورز", "url": site}}
    if items:
        ld["mainEntity"] = {"@type": "ItemList", "numberOfItems": len(items),
                            "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{site}equipment/{it['id']}/", "name": it['name']} for i, it in enumerate(items[:50])]}
    desc = "معدات زراعية وثقيلة من أفندينا موتورز: جرارات ومعدات زراعية، حفارات ولوادر، وكلاركات، بالصور والتفاصيل والتواصل على واتساب."
    image = (site + 'assets/cars/' + items[0]['photos'][0]['id'] + '.jpg') if items else site + 'assets/og-cover.jpg'
    return _shell(site, sold, 'equipment/', 'المعدات الزراعية والثقيلة', desc, body, CSS, LIST_JS if len(cats) > 1 else '', image, ld)


def _item(site, sold, it, pic):
    import carpage as cp
    name, ph = it['name'], it['photos']
    cover = f"{site}assets/cars/{ph[0]['id']}.jpg"
    mid = f"{site}assets/cars/{pic['lighter'](ph[0]['id'])}.jpg"
    hero = (f'<img class="hero" src="{E(mid)}"' + (f' srcset="{E(mid)} 900w, {E(cover)} 1600w" sizes="(max-width:900px) 100vw, 900px"' if mid != cover else '')
            + f' alt="{E(name)}"{pic["dims"](ph[0]["id"]) or ""} fetchpriority="high" decoding="async">')
    slides = [(f"{site}assets/cars/{pic['lighter'](x['id'])}.jpg", f"{site}assets/cars/{x['id']}.jpg", pic['small'](x)) for x in ph]
    pr, soldc = _prices(it), it['status'] == 'sold'
    rows = [('', 'السعر في ' + c, a, '') for c, a in pr] or [('', 'ابعتلنا ونرد عليك بالسعر', 'السعر عند الطلب', '')]
    specs = [('النوع', CAT[it['cat']]), ('الماركة', it.get('brand')), ('الموديل', it.get('model')), ('سنة الصنع', it.get('year')),
             ('ساعات التشغيل', f"{it['hours']:,} ساعة" if it.get('hours') is not None else None), ('كود المعدة', it['id'])]
    table = ''.join(f'<tr><th>{E(k)}</th><td>{E(v)}</td></tr>' for k, v in specs if v not in (None, ''))
    # one WhatsApp button where the price is for one country only; both where it is for both or not written
    if it.get('sa') and not it.get('eg'):
        btn = [(SA_WA, 'واتساب السعودية')]
    elif it.get('eg') and not it.get('sa'):
        btn = [(EG_WA, 'واتساب مصر')]
    else:
        btn = [(EG_WA, 'واتساب مصر'), (SA_WA, 'واتساب السعودية')]
    bar = '<div class="bar"><div class="in">' + ''.join(f'<a href="{E(_wa(n, it, site))}">{t}</a>' for n, t in btn) + '</div></div>'
    sub = ' · '.join(x for x in (it.get('brand'), CAT[it['cat']]) if x)
    body = (f'<p class="crumbs"><a href="{site}">الرئيسية</a> › <a href="{site}equipment/">المعدات</a></p>'
            + cp.gallery(hero, slides, name)
            + f'<h1>{E(name)}<small>{E(sub)}</small></h1>'
            + ('<p class="soldnote">المعدة دي اتباعت. كلمنا لو محتاج واحدة زيها.</p>' if soldc else '')
            + cp.chips([(it.get('year'), 'سنة الصنع'), (f"{it['hours']:,}" if it.get('hours') is not None else None, 'ساعة تشغيل')])
            + '<div class="box">' + cp.price(rows) + '</div>'
            + (f'<div class="desc">{E(it["note"])}</div>' if it.get('note') else '')
            + f'<table class="spec">{table}</table><a class="back" href="{site}equipment/">‹ كل المعدات</a>' + bar)
    url = f"{site}equipment/{it['id']}/"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Product", "name": name, "url": url, "sku": it['id'], "category": CAT[it['cat']], "image": [f"{site}assets/cars/{x['id']}.jpg" for x in ph[:6]],
         **({"brand": {"@type": "Brand", "name": it['brand']}} if it.get('brand') else {}),
         **({"description": it['note'][:300]} if it.get('note') else {}),
         **({"offers": [{"@type": "Offer", "price": it[k], "priceCurrency": cur, "url": url, "availability": "https://schema.org/" + ("SoldOut" if soldc else "InStock")} for k, cur in (('sa', 'SAR'), ('eg', 'EGP')) if it.get(k)]} if pr else {})},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "الرئيسية", "item": site},
                                                        {"@type": "ListItem", "position": 2, "name": "المعدات", "item": site + "equipment/"},
                                                        {"@type": "ListItem", "position": 3, "name": name, "item": url}]}]}
    facts = '، '.join(_facts(it))
    desc = (name + (f" ({facts})" if facts else '') + '. ' + ('السعر: ' + ' أو '.join(f"{a} في {c}" for c, a in pr) + '. ' if pr else 'السعر عند الطلب. ') + 'الصور والتفاصيل والتواصل على واتساب مع أفندينا موتورز.')[:300]
    return _shell(site, sold, f"equipment/{it['id']}/", name, desc, body, CSS + cp.CSS + ITEM_CSS, cp.head(False, False) + cp.JS, cover, ld)


def write(repo, site, raw, sold, pic):
    """writes /equipment/ and a page per item; returns [(address, last change)] for the sitemap.
    pic: the build's own photo helpers {'small', 'lighter', 'dims'}, so these pages name photos as the car pages do."""
    import shutil
    cars = os.path.join(repo, 'assets', 'cars')
    here = lambda i: any(os.path.exists(os.path.join(cars, i + e)) for e in ('.webp', '.jpg'))
    items, wait = [], []
    for it in clean(raw):
        it['photos'] = [p for p in it['photos'] if here(p['id'])]
        (items if it['photos'] else wait).append(it)
    if wait:
        print('WARN: %d equipment item(s) wait for the next run (no photo on the site yet)' % len(wait), file=sys.stderr)
    # for sale first, newest first; sold ones after
    items.sort(key=lambda it: (it['status'] == 'sold', -int(re.sub(r'\D', '', it['added']) or 0), it['id']))
    top = os.path.join(repo, 'equipment')
    if os.path.isdir(top):
        shutil.rmtree(top)
    os.makedirs(top)
    open(os.path.join(top, 'index.html'), 'w', encoding='utf-8').write(_list(site, sold, items, pic))
    urls = [(site + 'equipment/', max([it['added'] for it in items if it['added']] + ['2027-01-01']))]
    for it in items:
        os.makedirs(os.path.join(top, it['id']))
        open(os.path.join(top, it['id'], 'index.html'), 'w', encoding='utf-8').write(_item(site, sold, it, pic))
        urls.append((f"{site}equipment/{it['id']}/", it['added'] or '2027-01-01'))
    return urls
