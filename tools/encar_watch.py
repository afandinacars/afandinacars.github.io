"""Daily Encar watch for the admin page (the showroom's source of truth).

  python3 -I tools/encar_watch.py ids   ADMIN.html            -> comma-separated Encar ids to check
  python3 -I tools/encar_watch.py apply ADMIN.html RESULTS.json [--dry]

RESULTS.json is the dataset of an apify/cheerio-scraper run over
https://api.encar.com/v1/readside/vehicle/<id> (Korean residential proxy), one item per id:
  ok item:     {"id": "...", "st": "ADVERTISE", "ss": null | "CONTRACT", ...}
  failed item: {"#error": true, "#debug": {"url": ".../vehicle/<id>", "errorMessages": [...]}}

Rules (only cars with an Encar id that are not already sold):
  * gone   = Encar answered an empty 404 (served "application/octet-stream") -> hidden from the
             site (draft) and marked sold; permanent.
  * reserved on Encar (salesStatus CONTRACT) -> status «reserved» and hidden from the site (draft),
             every day (even if it was published again by hand); what this script changed is remembered
             in encar.autoHidden / encar.autoStatus and undone by itself if the contract is cancelled.
  * any other failure (timeout, proxy, block) = unknown -> the car is left untouched.
Safety: if more than 25% of the checked cars look gone, nothing is changed (Encar or the proxy
is probably misbehaving) and the run reports it.
No Encar id, price or plate is printed except the counts and the car titles.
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
    for c in checked:
        st = res[str(c['encar']['id'])]
        e = c['encar']
        e['checkedAt'] = today
        if st == 'gone':
            was_public = not c.get('draft')
            c['status'] = 'sold'
            c['draft'] = True
            e['goneAt'] = today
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
    print(f'checked {len(checked)} of {len(cars)} · gone {len(sold)} · newly hidden as reserved {len(hid)} · back on sale {len(back)} · unknown {len(unknown)}')
    for t, pub in sold:
        print('  GONE  ', t, '(was public)' if pub else '(was a draft)')
    for t in hid:
        print('  RESERVED (hidden)', t)
    for t in back:
        print('  BACK  ', t)
    if (sold or hid or back) and not dry:
        js = json.dumps(inv, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
        open(path, 'w', encoding='utf-8').write(s[:m.start(2)] + js + s[m.end(2):])
        print('CHANGED')
    else:
        print('NO CHANGE')


if __name__ == '__main__':
    main()
