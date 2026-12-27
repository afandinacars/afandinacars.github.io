"""Shrink car photos copied from the admin artifact so the public site stays fast.

Usage: python3 -I tools/optimize_photos.py <admin index.html> <repo dir>

Full photos ("id") are capped at 1600px (JPEG q82), thumbnails ("t") at 480px (q72),
and each full photo gets a 900px medium copy "<id>-m.jpg" (q76) for phone cards and car pages.
Files already within the limit are left untouched, so running it again changes nothing.
"""
import json, os, re, sys
from PIL import Image, ImageOps
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import is_stub  # a stand-in for a photo that is only in the photo store: never opened, never remade

html, repo = sys.argv[1], sys.argv[2]
s = open(html, encoding='utf-8').read()
inv = json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>', s, re.S).group(1).replace('\\u003c', '<'))
pics = [p for c in inv['cars'] for p in (c.get('photos') or []) + (c.get('report') or [])]
pics += [r['cover'] for r in (inv.get('reviews') or []) if isinstance(r.get('cover'), dict)]
# optional 3rd argument: folder of staff-dashboard car JSON files (their photos need the same treatment)
if len(sys.argv) > 3 and os.path.isdir(sys.argv[3]):
    for fn in os.listdir(sys.argv[3]):
        if fn.endswith('.json'):
            try:
                d = json.load(open(os.path.join(sys.argv[3], fn), encoding='utf-8'))
                pics += [{k: v for k, v in p.items() if k in ('id', 't') and re.fullmatch(r'[0-9a-f]{32}', str(v))} for p in (d.get('photos') or []) if isinstance(p, dict) and re.fullmatch(r'[0-9a-f]{32}', str(p.get('id', '')))]
            except Exception:
                pass

done = 0
for p in pics:
    for key, mx, q in (('id', 1600, 82), ('t', 480, 72)):
        aid = p.get(key)
        if not aid:
            continue
        f = os.path.join(repo, 'assets', 'cars', aid + '.jpg')
        if not os.path.exists(f) or is_stub(f):
            continue
        try:
            im = Image.open(f)
            if max(im.size) <= mx and im.format == 'JPEG':
                continue
            im = ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((mx, mx), Image.LANCZOS)
            im.save(f, 'JPEG', quality=q, optimize=True)
            done += 1
        except Exception as e:
            print('skip', aid, e, file=sys.stderr)
# medium copy (900px) of every full photo: phone cards and car pages use it instead of the 1600px file
mid = 0
for p in pics:
    aid = p.get('id')
    if not aid:
        continue
    f = os.path.join(repo, 'assets', 'cars', aid + '.jpg')
    m = os.path.join(repo, 'assets', 'cars', aid + '-m.jpg')
    if not os.path.exists(f) or is_stub(f) or os.path.exists(m):
        continue
    try:
        im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
        im.thumbnail((900, 900), Image.LANCZOS)
        im.save(m, 'JPEG', quality=76, optimize=True, progressive=True)
        mid += 1
    except Exception as e:
        print('skip mid', aid, e, file=sys.stderr)
print('optimized', done, 'medium', mid)
# WebP copy of every car photo (full, medium and thumbnail): same picture, about 25% smaller.
# The site shows the .webp and falls back to the .jpg; a copy is (re)made when missing or older.
wd = 0
cars_dir = os.path.join(repo, 'assets', 'cars')
for fn in os.listdir(cars_dir):
    if not fn.endswith('.jpg'):
        continue
    f = os.path.join(cars_dir, fn)
    w = f[:-4] + '.webp'
    # an empty copy (a run cut off while writing) counts as no copy: it is made again
    if os.path.exists(w) and os.path.getsize(w) == 0:
        os.remove(w)
    if is_stub(f) or (os.path.exists(w) and os.path.getmtime(w) >= os.path.getmtime(f)):
        continue
    try:
        Image.open(f).convert('RGB').save(w, 'WEBP', quality=82, method=6)
        if os.path.getsize(w) >= os.path.getsize(f):  # no gain: keep a byte-identical-size copy out of the way
            Image.open(f).convert('RGB').save(w, 'WEBP', quality=78, method=6)
        wd += 1
    except Exception as e:
        print('skip webp', fn, e, file=sys.stderr)
print('webp', wd)
