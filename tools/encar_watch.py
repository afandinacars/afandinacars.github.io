"""Daily Encar watch for the admin page (the showroom's source of truth).

  python3 -I tools/encar_watch.py ids   ADMIN.html            -> comma-separated Encar ids to check
  python3 -I tools/encar_watch.py apply ADMIN.html RESULTS.json [--dry]

RESULTS.json is the dataset of an apify/cheerio-scraper run over
https://api.encar.com/v1/readside/vehicle/<id> (Korean residential proxy), one item per id:
  ok item:     {"id": "...", "st": "ADVERTISE", "ss": null | "CONTRACT", "pr": 4350, ...}   (pr = Encar's price in 만원)
  failed item: {"#error": true, "#debug": {"url": ".../vehicle/<id>", "errorMessages": [...]}}

Rules (only cars with an Encar id that are not already sold):
  * gone   = Encar answered an empty 404 (served "application/octet-stream") -> hidden from the
             site (draft) and marked sold; permanent.
  * reserved on Encar (salesStatus CONTRACT) -> status «reserved» and hidden from the site (draft),
             every day (even if it was published again by hand); what this script changed is remembered
             in encar.autoHidden / encar.autoStatus and undone by itself if the contract is cancelled.
  * any other failure (timeout, proxy, block) = unknown -> the car is left untouched.
  * price: a car still listed whose Encar price moved gets that price as its purchase price (krw); the sale
             prices are worked out from krw by the admin page and the site build, so they follow by themselves.
             - a move of more than 30% is NOT applied (seller typo, changed listing type): it is reported instead;
             - a purchase price the owner typed by hand is left alone for as long as Encar's own price stays where it
               was when this script last looked (encar.listKrw remembers that price); once Encar moves, Encar wins;
             - a car with no purchase price, or an Encar price that is not a real one (0, 9999…), is skipped;
             - the price before the change is kept in encar.prevKrw, with the day in encar.priceAt;
             - if more than 40% of the checked cars would change price in one run, no price is changed.
Safety: if more than 25% of the checked cars look gone, nothing is changed (Encar or the proxy
is probably misbehaving) and the run reports it.
No Encar id, price or plate is printed: only the counts, the car titles and, for a price change, its percentage.
"""
import json, re, sys
from datetime import datetime, timedelta, timezone

INV_RE = re.compile(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', re.S)


def load(path):
    s = open(path, encoding='utf-8').read()
    m = INV_RE.search(s)
    if not m:
        sys.exit('inventory block not found')
    return s, m, json.loads(m.group(2))


def watched(inv):
    return [c for c in inv.get('cars', []) if (c.get('encar') or {}).get('id') and c.get('status') != 'sold']


def title(c):
    return ' '.join(str(x) for x in (c.get('brand'), c.get('model'), c.get('trim'), c.get('year'), c.get('color')) if x)


PRICE_JUMP = 0.30   # a bigger move than this is reported, not applied
PRICE_MASS = 0.40   # more cars than this changing at once means the data is wrong, not the market


def encar_krw(it):
    """Encar's asking price in won, or None when it is not a real price (same rule as the pull tool)"""
    p = it.get('pr')
    if isinstance(p, str) and re.fullmatch(r'\d+(\.\d+)?', p.strip()):
        p = float(p)
    if isinstance(p, bool) or not isinstance(p, (int, float)):
        return None
    if p <= 0 or p >= 9000000 or re.fullmatch(r'9+', str(int(p))):
        return None
    return int(round(p * 10000))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def prices(items):
    return {str(it['id']): encar_krw(it) for it in items
            if not it.get('#error') and it.get('id') and it.get('st') == 'ADVERTISE' and encar_krw(it)}


def classify(items):
    res = {}
    for it in items:
        if it.get('#error'):
            d = it.get('#debug') or {}
            url = d.get('url') or it.get('#debug.url') or ''
            m = re.search(r'/vehicle/(\d+)', url)
            if not m:
                continue
            msgs = ' '.join(d.get('errorMessages') or it.get('#debug.errorMessages') or [])
            res[m.group(1)] = 'gone' if 'application/octet-stream' in msgs else 'unknown'
        elif it.get('id'):
            if it.get('st') != 'ADVERTISE':
                res[str(it['id'])] = 'gone' if it.get('st') in ('SOLD', 'DELETE', 'DELETED') else 'unknown'
            elif it.get('ss') == 'CONTRACT':
                res[str(it['id'])] = 'reserved'
            else:
                res[str(it['id'])] = 'listed'
    return res


def main():
    cmd, path = sys.argv[1], sys.argv[2]
    s, m, inv = load(path)
    cars = watched(inv)
    if cmd == 'ids':
        print(','.join(str(c['encar']['id']) for c in cars))
        return
    items = json.load(open(sys.argv[3], encoding='utf-8'))
    dry = '--dry' in sys.argv
    res = classify(items)
    today = datetime.now(timezone(timedelta(hours=2))).strftime('%Y-%m-%d')
    checked = [c for c in cars if str(c['encar']['id']) in res]
    gone = [c for c in checked if res[str(c['encar']['id'])] == 'gone']
    unknown = [c for c in cars if res.get(str(c['encar']['id']), 'unknown') == 'unknown']
    if checked and len(gone) > 0.25 * len(checked):
        print(f'STOP: {len(gone)} of {len(checked)} cars look gone — too many, nothing changed (Encar/proxy problem?).')
        sys.exit(2)
    hid, back, sold = [], [], []
    # ---- prices: which cars moved on Encar ----
    seen = prices(items)
    moves, held, manual, held_cars = [], [], 0, set()
    for c in checked:
        e = c['encar']
        new, old = seen.get(str(e['id'])), num(c.get('krw'))
        if not new or res[str(e['id'])] not in ('listed', 'reserved'):
            continue
        last = num(e.get('listKrw'))
        if old > 0 and new != old:
            if last and last == new:
                manual += 1                      # typed by hand since the last look, Encar unchanged: leave it
            elif abs(new - old) / old > PRICE_JUMP:
                held.append((title(c), (new - old) / old * 100))
                held_cars.add(id(c))
            else:
                moves.append((c, new, old))
    price_stop = bool(checked) and len(moves) > PRICE_MASS * len(checked)
    priced = []
    if not price_stop:
        for c, new, old in moves:
            e = c['encar']
            e['prevKrw'] = int(old) if old == int(old) else old
            e['priceAt'] = today
            c['krw'] = new
            priced.append((title(c), (new - old) / old * 100))
        for c in checked:                        # remember Encar's price as of today (written only with a real change)
            e = c['encar']
            new = seen.get(str(e['id']))
            if new and id(c) not in held_cars:   # a held car is reported again until its price is settled by hand
                e['listKrw'] = new
    for c in checked:
        st = res[str(c['encar']['id'])]
        e = c['encar']
        e['checkedAt'] = today
        if st == 'gone':
            was_public = not c.get('draft')
            c['status'] = 'sold'
            c['draft'] = True
            e['goneAt'] = today
            e['wasPublic'] = was_public   # the site keeps a "sold" page for a while, only for a car that was on it
            e.pop('autoHidden', None)
            sold.append((title(c), was_public))
        elif st == 'reserved':
            # hidden from the site and shown as «محجوزة» in the admin; hidden again even if it was published again
            changed = False
            if not c.get('draft'):
                c['draft'] = True
                e['autoHidden'] = 'reserved'
                changed = True
            if c.get('status') != 'reserved':
                c['status'] = 'reserved'
                e['autoStatus'] = 'reserved'
                changed = True
            if changed:
                hid.append(title(c))
        elif st == 'listed' and (e.get('autoHidden') == 'reserved' or e.get('autoStatus') == 'reserved'):
            if e.pop('autoHidden', None) == 'reserved':
                c['draft'] = False
            if e.pop('autoStatus', None) == 'reserved' and c.get('status') == 'reserved':
                c['status'] = 'available'
            back.append(title(c))
    inv.setdefault('settings', {})['encarLastCheck'] = today
    down = sum(1 for _, p in priced if p < 0)
    print(f'checked {len(checked)} of {len(cars)} · gone {len(sold)} · newly hidden as reserved {len(hid)} · back on sale {len(back)} · unknown {len(unknown)}'
          f' · price changed {len(priced)} (down {down}, up {len(priced) - down}) · price held for review {len(held)} · hand-typed price kept {manual}')
    if price_stop:
        print(f'PRICE STOP: {len(moves)} of {len(checked)} cars would change price at once — too many, no price changed.')
    for t, p in sorted(priced, key=lambda x: x[1])[:40]:
        print(f'  PRICE {"down" if p < 0 else "up"} {abs(p):.1f}%  ', t)
    if len(priced) > 40:
        print(f'  … and {len(priced) - 40} more price changes')
    for t, p in held:
        print(f'  PRICE NOT APPLIED ({"down" if p < 0 else "up"} {abs(p):.0f}%, check it by hand)  ', t)
    for t, pub in sold:
        print('  GONE  ', t, '(was public)' if pub else '(was a draft)')
    for t in hid:
        print('  RESERVED (hidden)', t)
    for t in back:
        print('  BACK  ', t)
    if (sold or hid or back or priced) and not dry:
        js = json.dumps(inv, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
        open(path, 'w', encoding='utf-8').write(s[:m.start(2)] + js + s[m.end(2):])
        print('CHANGED')
    else:
        print('NO CHANGE')


if __name__ == '__main__':
    main()
