"""Speed up first paint of the public showroom page.

The app keeps the whole page inside <template id="shell"> and clones it into #app from the
main script, so nothing shows until ~95 KB of JavaScript has run (≈2.4 s on a phone on 4G).
This puts the shell markup straight into #app, so the hero, search and filters paint as soon as
the HTML arrives, and makes the script skip the clone when the markup is already there.
An empty <template id="shell"> stays so code that reads it never hits null.

Usage (also called from build_static.py):  python3 -I tools/prerender.py <repo dir>
Running it again on an already processed page changes nothing.
"""
import json, os, re, sys

CLONE = 'app.appendChild(document.getElementById("shell").content.cloneNode(true));'
GUARD = 'if(!app.firstElementChild)' + CLONE


def prerender(html):
    if GUARD in html:
        return html  # already done
    m = re.search(r'<template id="shell">(.*?)</template>', html, re.S)
    if not m or CLONE not in html or html.count('<div id="app"></div>') < 1:
        print('WARN: prerender skipped (shell/app markers not found)', file=sys.stderr)
        return html
    shell = m.group(1).strip()
    html = html[:m.start()] + '<template id="shell"></template>' + html[m.end():]
    # the real #app container is the first one (the second sits inside a JS string used by the admin export)
    html = html.replace('<div id="app"></div>', '<div id="app">' + shell + '</div>', 1)
    html = html.replace(CLONE, GUARD, 1)
    html = _stable_hero(html)
    return html


def _esc(x):
    return str(x).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _stable_hero(html):
    """Fill the hero parts the script fills, with the same content, so nothing jumps when it runs."""
    try:
        m = re.search(r'<script type="application/json" id="inventory">(.*?)</script>', html, re.S)
        inv = json.loads(m.group(1).replace('\\u003c', '<'))
    except Exception:
        return html
    cars = inv.get('cars') or []
    avail = [c for c in cars if c.get('status') == 'available']
    kr = [c for c in avail if c.get('branch') == 'kr']
    stats = ''.join(f'<div><b>{_esc(n)}</b><span>{_esc(t)}</span></div>' for n, t in
                    ((len(avail), 'سيارة متاحة الآن'), (len(kr), 'في كوريا'), ('3', 'فروع في مصر والسعودية')))
    html = html.replace('<div class="stat" id="stats"></div>', f'<div class="stat" id="stats">{stats}</div>', 1)
    cta = ('<a class="btn btn-accent hero-main" href="#cars">شوف العربيات المتاحة<span aria-hidden="true" class="hero-arrow">↓</span></a>'
           '<a class="btn btn-ghost" href="#request">اطلب عربية مش معروضة</a>')
    if '$("heroCta").append(' in html:
        html = html.replace('<div class="cta-row" id="heroCta"></div>', f'<div class="cta-row" id="heroCta">{cta}</div>', 1)
        html = html.replace('$("heroCta").append(', '$("heroCta").replaceChildren(', 1)
    if inv.get('orders'):
        html = html.replace('id="heroTrack" hidden=""', 'id="heroTrack"', 1)
    # the car grid is filled by the script: hold its space so the sections under it don't flash up and jump down
    html = html.replace('</head>', '<style>#grid:empty{min-height:100vh}</style></head>', 1)
    return html


if __name__ == '__main__':
    p = os.path.join(sys.argv[1], 'index.html')
    s = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8').write(prerender(s))
    print('prerendered', p)
