"""Frees photo space in the admin copy (the Claude artifact keeps at most 5,000 photo files) right after a sync,
so the owner does not have to press the archive button himself.

  python3 -I tools/admin_archive.py <admin index.html> <repo> <out dir>

What it does to a COPY of the admin page (written to <out dir>/index.html; nothing outside the inventory block changes):
  * every photo of a published car that the public site already holds (assets/cars/have.json) and that is not the
    car's cover is marked archived ("a":1), exactly as the page's own archive button does;
  * the cover of a car added COVER_DAYS (3) or more days ago is archived too, but only once a small copy of it
    (320 px) has been made here. The small copies go to <out dir>/cv/<00..7f>.json ({photo id: base64 WebP},
    bucket = first byte of the id / 2); the page shows them in place of an archived cover.
The page itself deletes the archived files from its storage the next time it is opened.

Also writes <out dir>/publish.json: a list of batches, each a list of {"as": served path, "path": file}. Publish the
batches in order; the page (index.html + have.json) is always the LAST batch, so a cover is never marked archived
before its small copy is in place. The cv/ files are listed only in a run that archives a cover. Last line printed: "ARCHIVE OK ..." or "ARCHIVE STOP ..." (then publish nothing).
"""
import base64, io, json, os, re, shutil, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

INV_RE = re.compile(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', re.S)
HEX = re.compile(r'[0-9a-f]{32}')
SITE = os.environ.get('AFANDINA_SITE', 'https://afandinacars.com').rstrip('/')
UA = 'afandina-sync/1'
STUB_MTIME = 946684800
COVER_DAYS = int(os.environ.get('COVER_DAYS', '3'))
THUMB_W = 320
BATCH_BYTES = 40 * 1024 * 1024


def real(path):
    try:
        st = os.stat(path)
        return st.st_size > 0 and int(st.st_mtime) != STUB_MTIME
    except OSError:
        return False


def source(repo, pid):
    d = os.path.join(repo, 'assets', 'cars')
    for suf in ('-m.webp', '-m.jpg', '.webp', '.jpg'):
        p = os.path.join(d, pid + suf)
        if real(p):
            return open(p, 'rb').read()
    for suf in ('-m.webp', '.webp'):
        try:
            req = urllib.request.Request(f'{SITE}/assets/cars/{pid}{suf}', headers={'user-agent': UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                b = r.read()
                if r.status == 200 and len(b) > 500:
                    return b
        except Exception:
            pass
    return None


def thumb(repo, pid):
    from PIL import Image
    try:
        b = source(repo, pid)
        if not b:
            return pid, None
        im = Image.open(io.BytesIO(b)).convert('RGB')
        if im.width > THUMB_W:
            im = im.resize((THUMB_W, max(1, round(im.height * THUMB_W / im.width))), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, 'WEBP', quality=55, method=4)
        return pid, base64.b64encode(out.getvalue()).decode()
    except Exception:
        return pid, None


def bucket(pid):
    return '%02x' % (int(pid[:2], 16) >> 1)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    page, repo, out = sys.argv[1:4]
    raw = open(page, 'rb').read()
    s = raw.decode('utf-8')
    m = INV_RE.search(s)
    if not m:
        print('ARCHIVE STOP inventory block not found'); return 2
    inv = json.loads(m.group(2))
    cars = inv.get('cars') or []
    try:
        have_path = os.path.join(repo, 'assets', 'cars', 'have.json')
        have = set(json.load(open(have_path, encoding='utf-8'))['ids'])
    except Exception as e:
        print('ARCHIVE STOP no usable have.json:', e); return 2
    if len(have) < 50 or not cars:
        print('ARCHIVE STOP have.json or the car list is too small'); return 2

    live = [c for c in cars if not (c.get('draft') and c.get('status') != 'sold')]
    old = (datetime.now(timezone.utc) + timedelta(hours=2) - timedelta(days=COVER_DAYS)).strftime('%Y-%m-%d')

    def cover(c):
        ph = c.get('photos') or []
        p = ph[0] if ph and isinstance(ph[0], dict) else None
        return p if p and isinstance(p.get('id'), str) and HEX.fullmatch(p['id']) else None

    # small copies: every cover that is archived already, or is about to be
    want = set()
    for c in live:
        p = cover(c)
        if p and p['id'] in have and (p.get('a') or (c.get('addedAt') or '9999') <= old):
            want.add(p['id'])
    with ThreadPoolExecutor(16) as ex:
        made = {pid: b for pid, b in ex.map(lambda i: thumb(repo, i), sorted(want)) if b}
    failed = len(want) - len(made)
    covers_ok = not want or failed <= max(5, len(want) // 10)

    n_rest = n_cov = 0
    for c in live:
        for k, lst in (('photos', c.get('photos') or []), ('report', c.get('report') or [])):
            for i, p in enumerate(lst):
                if not isinstance(p, dict) or not p.get('id') or p.get('a') or p['id'] not in have:
                    continue
                if k == 'photos' and i == 0:
                    if not (covers_ok and p['id'] in made and (c.get('addedAt') or '9999') <= old):
                        continue
                    n_cov += 1
                else:
                    n_rest += 1
                p.pop('t', None)
                p['a'] = 1

    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, 'cv'))
    by = {'%02x' % i: {} for i in range(128)}
    for pid, b in made.items():
        by[bucket(pid)][pid] = b
    cvfiles = []
    for k in sorted(by):
        p = os.path.join(out, 'cv', k + '.json')
        open(p, 'w', encoding='utf-8').write(json.dumps(by[k], sort_keys=True, separators=(',', ':')))
        cvfiles.append({'as': f'cv/{k}.json', 'path': os.path.abspath(p)})

    idx = os.path.join(out, 'index.html')
    if n_rest or n_cov:
        js = json.dumps(inv, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
        new = s[:m.start(2)] + js + s[m.end(2):]
        chk = INV_RE.search(new)
        if not chk or json.loads(chk.group(2)) != inv or new[:m.start(2)] != s[:m.start(2)] or new[chk.end(2):] != s[m.end(2):]:
            print('ARCHIVE STOP the rewritten page did not check out'); return 2
        open(idx, 'wb').write(new.encode('utf-8'))
    else:
        open(idx, 'wb').write(raw)
    hv = os.path.join(out, 'have.json')
    shutil.copyfile(have_path, hv)

    batches, cur, size = [], [], 0
    if covers_ok and n_cov:  # the small copies only change when a cover is archived
        for f in cvfiles:
            b = os.path.getsize(f['path'])
            if cur and size + b > BATCH_BYTES:
                batches.append(cur); cur, size = [], 0
            cur.append(f); size += b
        if cur:
            batches.append(cur)
    batches.append([{'as': 'index.html', 'path': os.path.abspath(idx)}, {'as': 'have.json', 'path': os.path.abspath(hv)}])
    json.dump(batches, open(os.path.join(out, 'publish.json'), 'w'), indent=1)
    if not covers_ok:
        print(f'WARN: {failed} of {len(want)} small cover copies could not be made; no cover archived and cv/ left as it is')
    print(f'ARCHIVE OK photos archived now: {n_rest}, covers archived now: {n_cov}, small cover copies: {len(made)}'
          f' (failed {failed}), page changed: {"yes" if (n_rest or n_cov) else "no"}, batches: {len(batches)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
