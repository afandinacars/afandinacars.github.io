"""Parts of the public site added on 2026-12-30 (the owner's list of six): the history card on a car page, the
English view of a car page and the English list pages for Saudi Arabia, the page of recently sold cars, and the
catalogue files for Facebook/Instagram car ads. tools/build_static.py calls these and hands them what they need;
nothing here reads the dashboard's private data.

Every sentence on these pages is either a fact of the car itself or something the owner confirmed for the Arabic
Saudi pages (what the price covers, delivery to every city, the 50/50 offer, the Riyadh address)."""
import csv, html, io, json, os, re
import urllib.parse as up

E = lambda t: html.escape(str(t), quote=True)
AR_MONTH = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
EN_MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
SA_WA, EG_WA = "966569634665", "201113298457"


def ar_day(iso):
    """2026-12-29 -> 29 ديسمبر 2026"""
    m = re.fullmatch(r'(\d{4})-(\d\d)-(\d\d)', str(iso or '')[:10])
    return f"{int(m.group(3))} {AR_MONTH[int(m.group(2)) - 1]} {m.group(1)}" if m and 1 <= int(m.group(2)) <= 12 else ''


def _months(reg, today):
    m = re.fullmatch(r'(\d{4})-(\d\d)', str(reg or '')[:7])
    if not m or not 1 <= int(m.group(2)) <= 12:
        return None
    n = (today.year - int(m.group(1))) * 12 + today.month - int(m.group(2))
    return n if 0 <= n < 600 else None


def _age_ar(n):
    y, m = divmod(n, 12)
    ys = "" if not y else ("سنة" if y == 1 else ("سنتين" if y == 2 else (f"{y} سنين" if y <= 10 else f"{y} سنة")))
    ms = "" if not m else ("شهر" if m == 1 else ("شهرين" if m == 2 else (f"{m} شهور" if m <= 10 else f"{m} شهر")))
    return " و".join(x for x in (ys, ms) if x) or "أقل من شهر"


def _age_en(n):
    y, m = divmod(n, 12)
    ys = "" if not y else (f"{y} year" + ("s" if y > 1 else ""))
    ms = "" if not m else (f"{m} month" + ("s" if m > 1 else ""))
    return " ".join(x for x in (ys, ms) if x) or "under a month"


def _claims_ar(n):
    return "مطالبة تأمين واحدة" if n == 1 else ("مطالبتين تأمين" if n == 2 else (f"{n} مطالبات تأمين" if 3 <= n <= 10 else f"{n} مطالبة تأمين"))


def hist_items(h, today, en=False):
    """the lines of the history card: (kind, text) with kind ok / warn / info. Only what the car's record says:
    a fact that is missing, or one the owner may not want stated, is left out rather than guessed."""
    if not isinstance(h, dict):
        return []
    out = []
    claims = h.get('claims') if isinstance(h.get('claims'), int) else None
    if h.get('clean') is True and not claims:
        out += [('ok', "No accidents on record" if en else "بدون حوادث"),
                ('ok', "No insurance claims" if en else "صفر مطالبات تأمين")]
    elif h.get('clean') is False or claims:
        if claims:
            out.append(('warn', (f"{claims} insurance claim" + ("s" if claims > 1 else "") + " on record") if en else "في سجلها " + _claims_ar(claims)))
        else:
            out.append(('warn', "The inspection report has remarks" if en else "تقرير الفحص فيه ملاحظات"))
    # a car that used to be a rental is simply not given this line (the owner decides whether to say more)
    if h.get('rental') is False:
        out.append(('ok', "Never used as a rental car" if en else "مش عربية إيجار"))
    n = _months(h.get('reg'), today)
    if n is not None:
        y, m = str(h['reg'])[:4], int(str(h['reg'])[5:7])
        out.append(('info', f"First registered {EN_MONTH[m - 1]} {y} ({_age_en(n)} old)" if en else f"أول تسجيل: {AR_MONTH[m - 1]} {y} (عمرها {_age_ar(n)})"))
    return out


def hist_card(h, today, en=False):
    it = hist_items(h, today, en)
    if not it:
        return ''
    warn = any(k == 'warn' for k, _ in it)
    foot = (("From the car's inspection and insurance record in Korea. " + ("Ask us for the full report before you book." if warn else "Ask us on WhatsApp for the full report."))
            if en else ("من سجل العربية وتقرير الفحص في كوريا. " + ("اطلب التقرير الكامل وراجعه قبل الحجز." if warn else "اطلب التقرير الكامل على واتساب.")))
    return (f'<h2>{"Vehicle history" if en else "سجل العربية"}</h2><ul class="hist">'
            + "".join(f'<li class="{k}">{E(t)}</li>' for k, t in it) + f'</ul><p class="hsrc">{E(foot)}</p>')


HIST_CSS = ('.hist{list-style:none;padding:12px 16px;margin:8px 0 6px;background:var(--card);border-radius:12px;display:grid;gap:6px}'
            '.hist li::before{content:"•";display:inline-block;width:1.5em;font-weight:700;color:var(--mut)}'
            '.hist li.ok::before{content:"✓";color:#0E8A4F}.hist li.warn::before{content:"!";color:#B5530A}.hist li.warn{font-weight:700}'
            '.hsrc{color:var(--mut);font-size:.88rem;margin:0 0 16px}'
            '.deal{display:inline-block;background:#E4F5EC;color:#0B5A34;border-radius:10px;padding:.35rem .8rem;margin:-.2rem 0 .7rem;font-size:.95rem}.deal b{white-space:nowrap}'
            '.soldb{background:#FFF6E0;color:#2A1E04;border:1px solid #E9C46A;border-radius:12px;padding:.7rem 1rem;margin:.2rem 0 .9rem;font-weight:700}'
                        '.sim{list-style:none;padding:0;margin:8px 0 18px;display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}'
            '.sim a{display:flex;flex-direction:column;gap:2px;height:100%;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;text-decoration:none;color:inherit;padding-bottom:8px;font-size:.9rem}'
            '.sim img{width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;background:var(--line)}.sim b,.sim span{padding:0 10px}.sim span{color:var(--mut);font-size:.85rem}'
            '.lng{color:#EAF1F4!important;font-weight:600!important;border:1px solid #fff5;border-radius:999px;padding:0 .7rem;font-size:.85rem}'
            '.enb{display:none}html.en .enb{display:block}html.en .ar{display:none}html.en th,html.en td{text-align:left}')


def deal_line(d, en=False):
    """the sentence under the price of a car that costs clearly less than the cars like it (see tools/deal.py)"""
    if not d:
        return ''
    p, n = int(round(d['pct'])), d['n']
    if en:
        return (f'<p class="deal"><b>{"★ Great price" if d["tier"] == 2 else "Good price"}</b> — about {p}% under what a car of this model, year and trim '
                f'usually costs here, after allowing for mileage and equipment (compared with {n} similar cars we list).</p>')
    return (f'<p class="deal"><b>{"★ سعر ممتاز" if d["tier"] == 2 else "سعر كويس"}</b> — أقل بحوالي {p}% من المتوقع لعربية بنفس الموديل والسنة والفئة، '
            f'بعد حساب فرق الممشى والكماليات (مقارنة بـ {n} عربية مشابهة عندنا).</p>')


# ---- English ----
EN_FUEL = {"petrol": "Petrol", "gasoline": "Petrol", "diesel": "Diesel", "hybrid": "Hybrid", "ev": "Electric", "lpg": "LPG"}
EN_BODY = {"suv": "SUV", "sedan": "Sedan", "van": "Van / MPV", "hatchback": "Hatchback", "coupe": "Coupe", "pickup": "Pickup"}
EN_DRIVE = {"fwd": "Front-wheel drive", "rwd": "Rear-wheel drive", "awd": "All-wheel drive", "4wd": "Four-wheel drive"}
EN_COLOR = {"أبيض": "White", "أسود": "Black", "رمادي غامق": "Dark grey", "فضي": "Silver", "أزرق": "Blue", "أبيض لؤلؤي": "Pearl white", "أخضر": "Green",
            "أحمر": "Red", "بني": "Brown", "أصفر": "Yellow", "برتقالي": "Orange", "بنفسجي": "Purple", "ذهبي": "Gold", "بيج": "Beige", "أخضر زيتي": "Olive green",
            "أسمنتي": "Cement grey", "رمادي": "Grey", "رمادي فاتح": "Light grey", "كحلي": "Navy", "أوف وايت": "Off-white", "بني (كاميل)": "Camel brown",
            "اورانج": "Orange", "رمادي مط": "Matte grey"}
EN_BRANCH = {"kr": "In South Korea — ready to ship", "sa-ryd": "Riyadh showroom", "eg-10r": "10th of Ramadan, Egypt", "eg-nasr": "Nasr City, Cairo"}


def en_color(v):
    v = str(v or '').strip()
    if not v:
        return ''
    if v in EN_COLOR:
        return EN_COLOR[v]
    return v if re.fullmatch(r'[\x20-\x7e]+', v) else ''   # already English, or left out: never shown half translated


def en_trans(v):
    v = str(v or '').strip()
    if not v:
        return ''
    if v.lower() in ('manual', 'يدوي', 'مانيوال'):
        return 'Manual'
    if 'اتوماتيك' in v or 'أوتوماتيك' in v or 'سرعات' in v or v.lower().startswith('auto'):
        m = re.match(r'\s*(\d{1,2})\s*سرعات', v)
        return f"{m.group(1)}-speed automatic" if m else "Automatic"
    return v if re.fullmatch(r'[\x20-\x7e]+', v) else ''


def en_name(c):
    return " ".join(str(x) for x in [c.get('year'), c.get('brand'), c.get('model'), c.get('trim')] if x)


def sar(v):
    return f"SAR {int(v):,}"


def en_view(c, cid, site, sa_price, hist, today, deal, b, m):
    """the two English blocks of a car page (shown instead of the Arabic text when the address ends in #en):
    returns (top, body, title). Only for a car that has a Saudi price."""
    nm = en_name(c)
    url = f"{site}car/{cid}/#en"
    km = c.get('km')
    specs = [("Make", c.get('brand')), ("Model", c.get('model')), ("Trim", c.get('trim')), ("Model year", c.get('year')),
             ("Mileage", f"{int(km):,} km" if isinstance(km, (int, float)) else None), ("Fuel", EN_FUEL.get(str(c.get('fuel') or '').lower())),
             ("Engine", f"{int(c['cc']):,} cc" if isinstance(c.get('cc'), (int, float)) and c['cc'] > 0 else None),
             ("Power", f"{c['hp']} hp" if c.get('hp') else None), ("Transmission", en_trans(c.get('trans'))),
             ("Drivetrain", EN_DRIVE.get(str(c.get('drive') or '').lower())), ("Seats", c.get('seats')),
             ("Exterior colour", en_color(c.get('color'))), ("Interior", en_color(c.get('interior'))), ("Location", EN_BRANCH.get(c.get('branch') or ''))]
    rows = "".join(f"<tr><th>{E(k)}</th><td>{E(v)}</td></tr>" for k, v in specs if v not in (None, ""))
    msg = f"Hello Afandina Motors, I'm interested in the {nm}." + (f"\nColour: {en_color(c.get('color'))}" if en_color(c.get('color')) else "") + f"\nCode: {cid}\n{url}"
    wa = "https://wa.me/" + SA_WA + "?text=" + up.quote(msg)
    title = f"{nm} price in Saudi Arabia — {sar(sa_price)}"
    import carpage as cp
    drive = {"fwd": "Front", "rwd": "Rear", "awd": "All", "4wd": "Four"}.get(str(c.get('drive') or '').lower())
    kx = cp.chips([("New" if km == 0 else (f"{int(km):,}" if isinstance(km, (int, float)) else None), "mileage" if km == 0 else "km"), (EN_FUEL.get(str(c.get('fuel') or '').lower()), "fuel"),
                   (f"{int(c['cc']):,}" if isinstance(c.get('cc'), (int, float)) and c['cc'] > 0 else None, "cc"), (drive, "wheel drive"), (c.get('hp') or None, "hp"), (c.get('seats'), "seats")])
    sub = " · ".join(x for x in [str(c.get('trim') or ''), en_color(c.get('color')), "for sale in Saudi Arabia"] if x)
    short = " ".join(str(x) for x in [c.get('year'), c.get('brand'), c.get('model')] if x)
    # (the first part is the bar at the bottom of the screen, the second the page's text)
    top = cp.bar([('', sar(sa_price), "delivered to Riyadh", wa, "Ask on WhatsApp")], 'enb').replace('<div ', '<div lang="en" ', 1)
    body = (f'<div class="enb" lang="en"><h1>{E(short)}<small>{E(sub)}</small></h1>{kx}<div class="box">'
            + cp.price([('', "Price in Saudi Arabia", sar(sa_price), "Includes shipping, customs, VAT and delivery to Riyadh")]) + deal_line(deal, en=True) + '</div>'
            + hist_card(hist, today, en=True) + f'<h2>Specifications</h2><table>{rows}</table>'
            + '<p>Current offer: pay 50% on contract and 50% when the car arrives. We deliver to every city in the Kingdom.</p>'
            + f'<p>Car code: <b>{E(cid)}</b> — send it to us on WhatsApp (+966 56 963 4665) and we will reply with the details.</p>'
            + f'<div class="lk"><a href="{site}en/saudi/{E(b)}/{(E(m) + "/") if m else ""}">More {E(c.get("model") or c.get("brand") or "cars")}</a></div>'
            + f'<nav class="crumb"><a href="{site}en/">Cars in Saudi Arabia</a> › <a href="{site}en/saudi/{E(b)}/">{E(c.get("brand") or "")}</a>'
            + (f' › <a href="{site}en/saudi/{E(b)}/{E(m)}/">{E(c.get("model") or "")}</a>' if m else '') + '</nav></div>')
    return top, body, title


EN_FAQ = [("Does the price include customs, VAT and delivery?",
           "Yes. The price shown in Saudi riyals covers the car's price in Korea, shipping, customs duty, VAT, clearance and delivery to Riyadh."),
          ("Do you deliver outside Riyadh?",
           "Yes, we deliver to every city in the Kingdom, including Jeddah, Makkah, Madinah, Dammam, Khobar, Taif, Abha, Tabuk, Qassim and Hail."),
          ("How do I pay?", "Current offer: 50% when you sign the contract and the remaining 50% when the car arrives."),
          ("Are the cars inspected?", "Every car is listed with its photos, mileage and inspection result, and most come with the Korean inspection report."),
          ("How do I book or see a car?",
           "Message us on WhatsApp at +966 56 963 4665, or visit our showroom in Riyadh: Al Qadisiyah showrooms, Wadi Al-Sarh Street, Al Qadisiyah district.")]

EN_CSS = (':root{--bg:#F3F5F7;--card:#fff;--fg:#0B1E28;--mut:#4F6370;--line:#DDE3E8;--acc:#D2241F;--navy:#002838;--gold:#F0C56A}'
          '@media (prefers-color-scheme:dark){:root{--bg:#0B1419;--card:#13212A;--fg:#E8EEF2;--mut:#9DB0BC;--line:#22343F;color-scheme:dark}}'
          '*{box-sizing:border-box}body{margin:0;font:16px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;background:var(--bg);color:var(--fg)}'
          'header{background:var(--navy);padding:12px max(16px,env(safe-area-inset-left,0px));display:flex;justify-content:space-between;gap:12px;align-items:center}'
          'header a{color:var(--gold);text-decoration:none;font-weight:700}header a.lng{color:#EAF1F4;font-weight:600;border:1px solid #fff5;border-radius:999px;padding:0 .7rem;font-size:.85rem}'
          'main{max-width:1100px;margin:0 auto;padding:16px max(16px,env(safe-area-inset-right,0px)) 40px}'
          '.crumb{font-size:.85rem;color:var(--mut)}.crumb a{color:inherit}h1{font-size:1.6rem;line-height:1.3;margin:.4rem 0 .5rem;text-wrap:balance}'
          '.intro{color:var(--mut);max-width:72ch;margin:0 0 1.2rem}h2{font-size:1.15rem;margin:1.6rem 0 .4rem}'
          'ul.cards{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}'
          'ul.cards li{content-visibility:auto;contain-intrinsic-size:auto 340px}ul.cards a{display:flex;flex-direction:column;gap:3px;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;text-decoration:none;color:inherit;padding-bottom:12px;height:100%}'
          'ul.cards img{width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;background:var(--line)}ul.cards b,ul.cards span,ul.cards strong{padding:0 12px}ul.cards span{color:var(--mut);font-size:.9rem}'
          'ul.cards i{font-style:normal;font-weight:700;color:#0B6B3D;font-size:.85rem;padding:0 12px}@media (prefers-color-scheme:dark){ul.cards i{color:#7FDDAA}}'
          'table.yp{border-collapse:collapse;width:100%;max-width:720px;background:var(--card);border-radius:12px;overflow:hidden;margin:.4rem 0 1.2rem}'
          'table.yp th,table.yp td{padding:.5rem .8rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}table.yp thead th{color:var(--mut);font-weight:600;font-size:.9rem}table.yp a{color:var(--acc)}'
          '.offer{display:inline-flex;align-items:center;gap:10px;flex-wrap:wrap;background:#FFF6E0;border:1px solid #E9C46A;border-radius:12px;padding:.5rem .85rem;margin:.2rem 0 1rem}'
          '.offer span{background:#E9B949;color:#2A1E04;font-weight:700;font-size:.8rem;border-radius:999px;padding:.1rem .6rem}.offer b{color:#2A1E04}'
          '.cta{display:inline-block;margin:18px 0;background:#117A43;color:#fff;font-weight:700;text-decoration:none;padding:.8rem 1.2rem;border-radius:12px}'
          'details{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:.7rem 1rem;margin:.5rem 0}summary{cursor:pointer;font-weight:700}details p{margin:.5rem 0 0;color:var(--mut)}'
          '.rel{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.rel a{border:1px solid var(--line);border-radius:999px;padding:.3rem .8rem;text-decoration:none;color:var(--fg);background:var(--card);font-size:.9rem}'
          'footer{color:var(--mut);font-size:.85rem;text-align:center;padding:20px 16px}')


def _en_card(k, site, first):
    sa = k.get("sap")
    bits = [f"{int(k['km']):,} km" if isinstance(k.get("km"), (int, float)) else "", EN_FUEL.get(str(k.get("fuel") or '').lower(), ""), en_color(k.get("color"))]
    t = " ".join(str(x) for x in [k.get("year"), k.get("brand"), k.get("model"), k.get("trim")] if x)
    img = (f'<img src="{E(k["imgs"])}" alt="{E(t)}" width="480" height="360"' + (' fetchpriority="high"' if first else ' loading="lazy"') + '>') if k.get("imgs") else ''
    badge = ('<i>★ Great price</i>' if k.get("deal") == 2 else ('<i>Good price</i>' if k.get("deal") == 1 else ''))
    return (f'<li><a href="{E(k["url"])}#en">{img}<b>{E(t)}</b><span>{E(" · ".join(x for x in bits if x))}</span>'
            f'<strong>{E(sar(sa)) if sa is not None else "Price on request"}{" · reserved" if k.get("reserved") else ""}</strong>{badge}</a></li>')


def _rng(vals):
    vals = sorted(vals)
    return "" if not vals else (sar(vals[0]) if vals[0] == vals[-1] else f"{sar(vals[0])} to {sar(vals[-1])}")


def en_page(repo, site, path, title, h1, intro, cards, crumbs, related, alt, faq=None, extra='', cap=120, total=None):
    """one English list page; returns its address"""
    url = site + path
    show = cards[:cap]
    li = "".join(_en_card(k, site, i == 0) for i, k in enumerate(show))
    cr = "".join(f' › <a href="{E(site + u)}">{E(t)}</a>' for u, t in crumbs)
    rel = "".join(f'<a href="{E(site + u)}">{E(t)}</a>' for u, t in related)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": title, "url": url, "inLanguage": "en", "description": intro[:300], "isPartOf": {"@type": "WebSite", "name": "Afandina Motors", "url": site}},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Afandina Motors", "item": site + "en/"}]
         + [{"@type": "ListItem", "position": i + 2, "name": t, "item": site + u} for i, (u, t) in enumerate(crumbs)]},
        {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": k["url"] + "#en", "name": " ".join(str(x) for x in [k.get("year"), k.get("brand"), k.get("model"), k.get("trim")] if x)} for i, k in enumerate(show)]}]}
    if faq:
        ld["@graph"].append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    faqh = ("<h2>Questions people ask</h2>" + "".join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q, a in faq)) if faq else ''
    n = total if total is not None else len(cards)
    more = f'<p class="intro" style="margin:1rem 0 0">Showing {len(show)} of {n} cars. Pick a model from the links below to see the rest.</p>' if n > len(show) else ''
    ask = "https://wa.me/" + SA_WA + "?text=" + up.quote(f"Hello Afandina Motors, I'm looking for a car: {h1}\n{url}")
    ar = next((u for a, u in alt.items() if a == 'ar-SA'), site + 'saudi/')
    img = next((k["img"] for k in show if k.get("img")), site + 'assets/og-cover.jpg')
    tt = title + " | Afandina Motors" if len(title) <= 46 else title
    desc = intro if len(intro) <= 230 else intro[:230].rsplit(' ', 1)[0].rstrip(' ,;:—-(') + '…'
    page = (f'<!doctype html><html lang="en" dir="ltr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<title>{E(tt)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{E(url)}">'
            + "".join(f'<link rel="alternate" hreflang="{E(a)}" href="{E(u)}">' for a, u in alt.items())
            + f'<meta name="theme-color" content="#002838"><meta property="og:type" content="website"><meta property="og:site_name" content="Afandina Motors"><meta property="og:locale" content="en_US">'
            f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc[:200])}"><meta property="og:url" content="{E(url)}"><meta property="og:image" content="{E(img)}"><meta name="twitter:card" content="summary_large_image">'
            f'<link rel="icon" type="image/png" sizes="64x64" href="{site}assets/favicon-64.png"><link rel="apple-touch-icon" href="{site}assets/apple-touch-icon.png">'
            f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script><style>{EN_CSS}</style>'
            '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}\'></script></head>'
            f'<body><header><a href="{site}en/">AFANDINA MOTORS</a><a class="lng" lang="ar" href="{E(ar)}">العربية</a></header>'
            f'<main><nav class="crumb"><a href="{site}en/">Cars in Saudi Arabia</a>{cr}</nav><h1>{E(h1)}</h1><p class="intro">{E(intro)}</p>'
            '<p class="offer"><span>Current offer</span><b>Pay 50% on contract, 50% when the car arrives</b></p>'
            f'{extra}{(chr(60) + "ul class=" + chr(34) + "cards" + chr(34) + ">" + li + "</ul>") if li else ""}{more}'
            f'<a class="cta" href="{E(ask)}">Can\'t find your car? Ask us on WhatsApp</a>{faqh}'
            + (f'<h2>Related pages</h2><nav class="rel">{rel}</nav>' if rel else '')
            + '</main><footer>Afandina Motors — cars imported from South Korea to Saudi Arabia, Egypt and the Gulf</footer></body></html>')
    os.makedirs(os.path.join(repo, path), exist_ok=True)
    open(os.path.join(repo, path, 'index.html'), 'w', encoding='utf-8').write(page)
    return url


def en_site(repo, site, cards, there):
    """the English pages for Saudi Arabia: one per model, one per brand and the front page. `there(path)` says whether
    an Arabic page exists, so only real twins are linked. Returns [(url, last change day)]."""
    out = []
    sa = [k for k in cards if 'sa' in k["mk"] and k.get("sap") is not None and k["b"]]
    if not sa:
        return out
    byb = {}
    for k in sa:
        byb.setdefault(k["b"], []).append(k)
    day = lambda v: max([k.get("d") or "" for k in v] + ["2026-12-30"])

    def alt(arp, enp, egp=None):
        a = {"en": site + enp}
        if there(arp):
            a["ar-SA"] = site + arp
        if egp and there(egp):
            a["ar-EG"] = site + egp
        a["x-default"] = a.get("ar-EG") or a.get("ar-SA") or a["en"]
        return a
    brands = []
    for b, cs in sorted(byb.items(), key=lambda x: -len(x[1])):
        B = cs[0]["brand"]
        models = {}
        for k in cs:
            if k["m"]:
                models.setdefault(k["m"], []).append(k)
        mrows = []
        for m, v in sorted(models.items(), key=lambda x: -len(x[1])):
            M = v[0]["model"]
            path = f"en/saudi/{b}/{m}/"
            prices = [k["sap"] for k in v]
            yrs = sorted({k["year"] for k in v if k.get("year")})
            yt = f"{yrs[0]}" if len(yrs) == 1 else (f"{yrs[0]}–{yrs[-1]}" if yrs else "")
            kms = sorted(k["km"] for k in v if isinstance(k.get("km"), (int, float)))
            n = len(v)
            intro = (f"{n} {B} {M} " + ("car" if n == 1 else "cars") + f" imported from South Korea" + (f", model year {yt}" if yt else "") + f". Price {_rng(prices)}, "
                     "including shipping, customs, VAT and delivery to Riyadh. " + (f"Mileage from {int(kms[0]):,} km. " if kms else "")
                     + "Every car is listed with its photos, mileage and Korean inspection result. We deliver to every city in the Kingdom.")
            yrow = ""
            for y in yrs[::-1]:
                g = [k for k in v if k.get("year") == y]
                yrow += f'<tr><th>{E(y)}</th><td>{len(g)}</td><td>{E(_rng([k["sap"] for k in g]))}</td></tr>'
            table = (f'<h2>{E(B)} {E(M)} price in Saudi Arabia by model year</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>Model year</th><th>Cars</th>'
                     f'<th>Price, delivered to Riyadh</th></tr></thead><tbody>{yrow}</tbody></table></div>') if yrow else ''
            faq = [(f"How much is a {B} {M} in Saudi Arabia?",
                    f"The {B} {M} cars we list now cost {_rng(prices)}, including shipping, customs, VAT and delivery to Riyadh. The price depends on the model year, trim and mileage.")] + EN_FAQ[:3] + EN_FAQ[4:]
            order = sorted(v, key=lambda k: (-(k.get("deal") or 0), -(k.get("year") or 0), k["sap"]))
            u = en_page(repo, site, path, f"{B} {M} price in Saudi Arabia — from {sar(min(prices))}", f"{B} {M} for sale in Saudi Arabia", intro, order,
                        [(f"en/saudi/{b}/", B), (path, M)], [(f"en/saudi/{b}/", f"All {B} cars")] + [(f"en/saudi/{b}/{m2}/", f"{B} {v2[0]['model']}") for m2, v2 in sorted(models.items(), key=lambda x: -len(x[1])) if m2 != m][:10] + [("en/", "All cars in Saudi Arabia")],
                        alt(f"saudi/{b}/{m}/", path, f"cars/{b}/{m}/"), faq=faq, extra=table)
            out.append((u, day(v)))
            mrows.append((path, M, n, min(prices)))
        path = f"en/saudi/{b}/"
        prices = [k["sap"] for k in cs]
        rows = "".join(f'<tr><th><a href="{site}{E(u)}">{E(B)} {E(M)}</a></th><td>{n}</td><td>from {E(sar(p))}</td></tr>' for u, M, n, p in mrows)
        table = (f'<h2>{E(B)} models and prices in Saudi Arabia</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>Model</th><th>Cars</th><th>Price, delivered to Riyadh</th></tr></thead>'
                 f'<tbody>{rows}</tbody></table></div>') if rows else ''
        names = ", ".join(M for _, M, _, _ in mrows[:6])
        intro = (f"{len(cs)} {B} cars imported from South Korea for sale in Saudi Arabia" + (f": {names}" if names else "") + f". Price {_rng(prices)}, including shipping, customs, VAT and delivery to Riyadh. "
                 "See them at our Riyadh showroom (Al Qadisiyah showrooms, Wadi Al-Sarh Street) or message us on WhatsApp.")
        # a mix: the best-priced car of each model first
        mix, pools, i = [], [sorted(v, key=lambda k: (-(k.get("deal") or 0), k["sap"])) for _, v in sorted(models.items(), key=lambda x: -len(x[1]))], 0
        while len(mix) < 60 and any(i < len(p) for p in pools):
            for p in pools:
                if i < len(p) and len(mix) < 60:
                    mix.append(p[i])
            i += 1
        u = en_page(repo, site, path, f"{B} price in Saudi Arabia — Korean-import cars from {sar(min(prices))}", f"{B} cars for sale in Saudi Arabia", intro, mix or cs,
                    [(path, B)], [(u2, f"{B} {M}") for u2, M, _, _ in mrows] + [("en/", "All cars in Saudi Arabia")], alt(f"saudi/{b}/", path, f"cars/{b}/"),
                    faq=EN_FAQ[:3], extra=table, cap=60, total=len(cs))
        out.append((u, day(cs)))
        brands.append((path, B, len(cs), min(prices), mix[:8] if mix else cs[:8]))
    rows = "".join(f'<tr><th><a href="{site}{E(u)}">{E(B)}</a></th><td>{n}</td><td>from {E(sar(p))}</td></tr>' for u, B, n, p, _ in brands)
    table = (f'<h2>Brands and prices</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>Brand</th><th>Cars</th><th>Price, delivered to Riyadh</th></tr></thead><tbody>{rows}</tbody></table></div>')
    mix, i = [], 0
    while len(mix) < 60 and any(i < len(x[4]) for x in brands):
        for x in brands:
            if i < len(x[4]) and len(mix) < 60:
                mix.append(x[4][i])
        i += 1
    intro = (f"{len(sa)} cars imported from South Korea for sale in Saudi Arabia: " + ", ".join(B for _, B, _, _, _ in brands[:8])
             + ". Prices are in Saudi riyals and include shipping, customs, VAT and delivery to Riyadh. Every car is listed with its photos, mileage and inspection result, and we deliver to every city in the Kingdom.")
    u = en_page(repo, site, "en/", "Korean-import cars for sale in Saudi Arabia — prices in SAR", "Korean-import cars for sale in Saudi Arabia", intro, mix,
                [], [(u2, f"{B} in Saudi Arabia") for u2, B, _, _, _ in brands], dict(alt("saudi/", "en/", "egypt/"), **{"x-default": site}),
                faq=EN_FAQ, extra=table, cap=60, total=len(sa))
    out.append((u, day(sa)))
    return out


# ---- catalogue files for Facebook / Instagram car ads (Meta "vehicles" catalogue) ----
# Field names and allowed values: developers.facebook.com/docs/marketing-api/auto-ads/reference (read 2026-12-30).
META_BODY = {"suv": "SUV", "sedan": "SEDAN", "van": "MINIVAN", "hatchback": "HATCHBACK", "coupe": "COUPE", "pickup": "TRUCK", "wagon": "WAGON", "convertible": "CONVERTIBLE"}
META_FUEL = {"petrol": "GASOLINE", "gasoline": "GASOLINE", "diesel": "DIESEL", "hybrid": "HYBRID", "ev": "ELECTRIC"}
META_DRIVE = {"fwd": "FWD", "rwd": "RWD", "awd": "AWD", "4wd": "4X4"}
# the showrooms as their Google Business Profiles give them (looked up 2026-12-30)
DEALER = {"sa": {"addr": {"addr1": "Wadi Al-Sarh Street, Al Qadisiyah", "city": "Riyadh", "region": "Riyadh", "postal_code": "13261", "country": "SA"}, "lat": 24.82894, "lng": 46.8284452},
          "eg": {"addr": {"addr1": "Sky Mall, 10th of Ramadan City", "city": "10th of Ramadan", "region": "Al-Sharqia", "country": "EG"}, "lat": 30.3193843, "lng": 31.7385878}}
FEED_COLS = ["vehicle_id", "title", "description", "url", "make", "model", "year", "trim", "mileage.value", "mileage.unit", "image[0].url", "body_style", "price",
             "exterior_color", "state_of_vehicle", "availability", "fuel_type", "transmission", "drivetrain", "address", "latitude", "longitude", "date_first_on_lot",
             "custom_label_0", "custom_label_1"]


def feeds(repo, site, rows):
    """feed/saudi.csv and feed/egypt.csv: one line per available car that has a price in that country and a JPEG
    cover photo on the site. rows: dicts made by build_static.py (public facts only). Returns {market: count}."""
    os.makedirs(os.path.join(repo, 'feed'), exist_ok=True)
    made = {}
    for mk, name in (('sa', 'saudi'), ('eg', 'egypt')):
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator='\n')
        w.writerow(FEED_COLS)
        n = 0
        for r in rows:
            p = (r.get('pr') or {}).get(mk)
            if not p or p[1] not in ('SAR', 'EGP', 'USD') or not r.get('cover') or not r.get('year') or not isinstance(r.get('km'), (int, float)):
                continue
            body = META_BODY.get(str(r.get('body') or '').lower(), 'OTHER')
            tr = 'Manual' if str(r.get('trans') or '').strip().lower() in ('manual', 'يدوي', 'مانيوال') else ('Automatic' if r.get('trans') else '')
            d = DEALER[mk]
            w.writerow([r['id'], r['title'], r['desc'], r['url'], r.get('brand') or '', r.get('model') or '', r['year'], r.get('trim') or '', int(r['km']), 'KM',
                        r['cover'], body, f"{int(p[0])} {p[1]}", r.get('color') or 'غير محدد', 'New' if r['km'] == 0 else 'Used', 'available',
                        META_FUEL.get(str(r.get('fuel') or '').lower(), ''), tr, META_DRIVE.get(str(r.get('drive') or '').lower(), ''),
                        json.dumps(d['addr'], ensure_ascii=False), d['lat'], d['lng'], r.get('d') or '', r.get('deal_label') or '', r.get('model') or ''])
            n += 1
        open(os.path.join(repo, 'feed', name + '.csv'), 'w', encoding='utf-8', newline='').write(buf.getvalue())
        made[mk] = n
    return made


# ---- recently sold ----
def sold_page(repo, site, sold, n7, css_vars):
    """/sold/: the cars sold in the last days, newest first, each linking to its own page"""
    li = ""
    for i, s in enumerate(sold[:90]):
        img = (f'<img src="{E(s["img"])}" alt="{E(s["t"])}" width="480" height="360"' + (' fetchpriority="high"' if i == 0 else ' loading="lazy"') + '>') if s.get("img") else ''
        li += f'<li><a href="{E(s["url"])}">{img}<b>{E(s["t"])}</b><span>اتباعت {E(ar_day(s["d"]))}</span></a></li>'
    title = "عربيات اتباعت قريب من معرض أفندينا موتورز"
    intro = (f"{len(sold)} عربية اتباعت في آخر 30 يوم" + (f"، منهم {n7} في آخر 7 أيام" if n7 and n7 != len(sold) else "") + ". العربيات المطلوبة بتخلص بسرعة: "
             "لو عجبتك واحدة منهم افتح صفحتها هتلاقي المتاح زيها دلوقتي، أو ابعتلنا المواصفات ونجيبلك زيها من كوريا.")
    page = (f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<title>{E(title)}</title><meta name="description" content="{E(intro)}"><link rel="canonical" href="{site}sold/"><meta name="theme-color" content="#002838">'
            f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(intro)}"><meta property="og:url" content="{site}sold/"><meta property="og:image" content="{site}assets/og-cover.jpg">'
            f'<link rel="icon" type="image/png" sizes="64x64" href="{site}assets/favicon-64.png"><style>{css_vars}'
            '*{box-sizing:border-box}body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;background:var(--bg);color:var(--fg)}'
            'header{background:var(--navy);padding:12px max(16px,env(safe-area-inset-left,0px))}header a{color:var(--gold);text-decoration:none;font-weight:700}'
            'main{max-width:1100px;margin:0 auto;padding:16px max(16px,env(safe-area-inset-right,0px)) 40px}.crumb{font-size:.85rem;color:var(--mut)}.crumb a{color:inherit}'
            'h1{font-size:1.6rem;line-height:1.35;margin:.4rem 0 .5rem;text-wrap:balance}.intro{color:var(--mut);max-width:70ch;margin:0 0 1.2rem}'
            'ul.cards{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px}'
            'ul.cards li{content-visibility:auto;contain-intrinsic-size:auto 320px}ul.cards a{display:flex;flex-direction:column;gap:4px;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;text-decoration:none;color:inherit;padding-bottom:12px;height:100%}'
            'ul.cards img{width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;background:var(--line);filter:saturate(.85)}ul.cards b,ul.cards span{padding:0 12px}ul.cards span{color:#B5530A;font-size:.9rem;font-weight:700}'
            '.cta{display:inline-block;margin:18px 8px 0 0;background:#117A43;color:#fff;font-weight:700;text-decoration:none;padding:.8rem 1.2rem;border-radius:12px}footer{color:var(--mut);font-size:.85rem;text-align:center;padding:20px 16px}</style>'
            '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}\'></script></head>'
            f'<body><header><a href="{site}">أفندينا موتورز — AFANDINA MOTORS</a></header><main><nav class="crumb"><a href="{site}">المعرض</a> › اتباعت قريب</nav>'
            f'<h1>عربيات اتباعت قريب</h1><p class="intro">{E(intro)}</p><ul class="cards">{li}</ul>'
            f'<a class="cta" href="{site}#cars">شوف العربيات المتاحة دلوقتي</a><a class="cta" href="{site}#request">اطلب عربية زيها</a>'
            '</main><footer>أفندينا موتورز — استيراد سيارات من كوريا الجنوبية إلى مصر والسعودية والخليج</footer></body></html>')
    os.makedirs(os.path.join(repo, 'sold'), exist_ok=True)
    open(os.path.join(repo, 'sold', 'index.html'), 'w', encoding='utf-8').write(page)


# ---- every page of a language group names the whole group ----
_ALT = re.compile(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">')
_CANON = re.compile(r'<link rel="canonical" href="([^"]+)">')


def fix_hreflang(repo, site):
    """Search engines ignore a language link that the page at the other end does not return. The list pages are
    written one at a time, so a page can be named by its twin without naming it back (the brand pages under cars/
    were, since the day the Saudi pages arrived). This reads every list page once and gives each member of a
    group the same full set. A page whose canonical address is another page is left alone. Returns pages changed."""
    files = {}
    for top in ('cars', 'saudi', 'egypt', 'en'):
        for root, _, fs in os.walk(os.path.join(repo, top)):
            if 'index.html' in fs:
                files[site + os.path.relpath(root, repo).replace(os.sep, '/') + '/'] = os.path.join(root, 'index.html')
    text, groups = {}, {}
    for u, f in files.items():
        s = open(f, encoding='utf-8').read()
        c = _CANON.search(s)
        if not c or c.group(1) != u:
            continue
        text[u] = s
        a = dict(_ALT.findall(s[:6000]))
        if a:
            groups[u] = a
    # join the sets: every address a page names, and every page naming it, end up in one group
    merged = {}
    for u, a in groups.items():
        g = merged.setdefault(u, {})
        g.update(a)
        for lang, v in a.items():
            if lang != 'x-default' and v in text:
                merged.setdefault(v, g)
                if merged[v] is not g:
                    g.update(merged[v])
                    for k in [k for k, x in merged.items() if x is merged[v]]:
                        merged[k] = g
    changed = 0
    for u, g in merged.items():
        if u not in text:
            continue
        keep = {lang: v for lang, v in g.items() if lang != 'x-default' and v in text}
        # the fallback for every other language must be a page that stands for itself, the Egypt one first
        keep['x-default'] = g['x-default'] if g.get('x-default') in text or g.get('x-default') == site else (keep.get('ar-EG') or keep.get('ar-SA') or keep.get('en') or u)
        want = "".join(f'<link rel="alternate" hreflang="{E(lang)}" href="{E(v)}">' for lang, v in sorted(keep.items()))
        s = text[u]
        head = s[:6000]
        new = _ALT.sub('', head)
        c = _CANON.search(new)
        new = new[:c.end()] + want + new[c.end():]
        if new != head:
            open(files[u], 'w', encoding='utf-8').write(new + s[6000:])
            changed += 1
    return changed
