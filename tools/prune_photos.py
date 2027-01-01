"""Delete car photos that no car uses any more (cars deleted from the admin), so the site folder
stops growing. Called at the end of build_static.py.

Kept (never deleted):
  * every photo of every car still in the admin, drafts / sold / reserved included, so a hidden car
    that is published again still has its photos;
  * inspection-report photos and review covers;
  * photos of cars from the staff dashboard (STAFF_PHOTOS);
  * any photo id written anywhere else in the site's text files (pages, apps, JSON).
Deleted files stay in the git history, so nothing is lost for good.
Safety: does nothing if the admin has no cars, or if it would delete more than MAX_DELETE photos.
"""
import os, re, sys

HEX = re.compile(r'[0-9a-f]{32}')
MAX_DELETE = 3000
TEXT_EXT = ('.html', '.js', '.json', '.xml', '.webmanifest', '.txt', '.css')


def prune(repo, inv, staff_photos=(), max_delete=MAX_DELETE):
    cars = inv.get('cars') or []
    if not cars:
        print('WARN: prune_photos: admin has no cars, skipped', file=sys.stderr)
        return 0
    keep = set(staff_photos)
    for c in cars:
        for p in (c.get('photos') or []) + (c.get('report') or []):
            if isinstance(p, dict):
                keep.update(v for k, v in p.items() if k in ('id', 't') and isinstance(v, str))
    for r in inv.get('reviews') or []:
        cv = r.get('cover')
        if isinstance(cv, dict):
            keep.update(v for k, v in cv.items() if k in ('id', 't') and isinstance(v, str))
    for it in inv.get('equip') or []:  # the equipment section (tools/equip.py), hidden items included
        for p in (it.get('photos') or []) if isinstance(it, dict) else []:
            if isinstance(p, dict) and isinstance(p.get('id'), str):
                keep.add(p['id'])
    photos_dir = os.path.join(repo, 'assets', 'cars')
    for root, dirs, files in os.walk(repo):
        # store/ is the list of photos that are only in the photo store: it names every such photo, used or not,
        # so it must not count as "still used" or none of them would ever be dropped
        dirs[:] = [d for d in dirs if d != '.git' and os.path.join(root, d) != photos_dir and os.path.join(root, d) != os.path.join(repo, 'store')]
        for fn in files:
            if fn.endswith(TEXT_EXT):
                try:
                    keep.update(HEX.findall(open(os.path.join(root, fn), encoding='utf-8', errors='ignore').read()))
                except OSError:
                    pass
    if not os.path.isdir(photos_dir):
        return 0
    drop = []
    for fn in os.listdir(photos_dir):
        m = re.match(r'([0-9a-f]{32})(?:-m|-s)?\.(?:jpg|webp)$', fn)
        if m and m.group(1) not in keep:
            drop.append(fn)
    total = sum(1 for fn in os.listdir(photos_dir) if fn.endswith(('.jpg', '.webp')))
    # the admin stopped keeping a separate small copy of each photo, so one clean-up can drop up to
    # about half of the files; anything beyond 60% means something is wrong and nothing is deleted
    if len(drop) > max(max_delete, int(total * 0.6)) or (total and len(drop) > total * 0.6):
        print(f'WARN: prune_photos: would delete {len(drop)} photos (limit {max_delete}), skipped', file=sys.stderr)
        return 0
    for fn in drop:
        os.remove(os.path.join(photos_dir, fn))
    if drop:
        print(f'prune_photos: deleted {len(drop)} unused photo files', file=sys.stderr)
    return len(drop)


JPG_REF = re.compile(r'assets/cars/([0-9a-f]{32})(-m)?\.jpg')


def webp_only(repo, inv):
    """Keep a single format (WebP) for car photos on the site: delete <id>.jpg / <id>-m.jpg when both
    WebP copies exist, except for each car's cover photo (link previews on WhatsApp/Facebook use it).
    Then point every page that still names a deleted .jpg at the .webp, and write
    assets/cars/have.json (photo ids the site holds) so the admin can archive its own copies safely."""
    d = os.path.join(repo, 'assets', 'cars')
    if not os.path.isdir(d):
        return
    covers = set()
    for c in inv.get('cars') or []:
        ph = [p for p in (c.get('photos') or []) if isinstance(p, dict) and p.get('id')]
        if ph:
            covers.add(ph[0]['id'])
    for it in inv.get('equip') or []:  # an equipment item's first photo is its link preview too
        ph = [p for p in (it.get('photos') or []) if isinstance(p, dict) and p.get('id')] if isinstance(it, dict) else []
        if ph:
            covers.add(ph[0]['id'])
    names = set(os.listdir(d))
    gone = 0
    for fn in list(names):
        m = re.match(r'([0-9a-f]{32})\.jpg$', fn)
        if not m or m.group(1) in covers:
            continue
        i = m.group(1)
        if i + '.webp' in names and not os.path.getsize(os.path.join(d, i + '.webp')):
            continue  # an empty copy must never replace the original
        if i + '.webp' in names and (i + '-m.webp' in names or i + '-m.jpg' not in names):
            for f in (i + '.jpg', i + '-m.jpg'):
                if f in names and (f == i + '.jpg' or i + '-m.webp' in names):
                    os.remove(os.path.join(d, f)); names.discard(f); gone += 1
    if gone:
        print(f'webp_only: deleted {gone} duplicate .jpg files', file=sys.stderr)

    def fix(m):
        f = m.group(1) + (m.group(2) or '') + '.jpg'
        if f in names:
            return m.group(0)
        w = m.group(1) + (m.group(2) or '') + '.webp'
        return 'assets/cars/' + w if w in names else m.group(0)
    for top in ('index.html', 'car', 'cars', 'saudi', 'egypt', 'en', 'sold', 'equipment', 'advisor'):
        p0 = os.path.join(repo, top)
        files = [p0] if os.path.isfile(p0) else [os.path.join(r, f) for r, _, fs in os.walk(p0) for f in fs if f.endswith(('.html', '.json'))]
        for p in files:
            s = open(p, encoding='utf-8').read()
            t = JPG_REF.sub(fix, s)
            if t != s:
                open(p, 'w', encoding='utf-8').write(t)
    have = sorted(n[:-5] for n in names if re.fullmatch(r'[0-9a-f]{32}\.webp', n))
    import json as _j
    open(os.path.join(d, 'have.json'), 'w').write(_j.dumps({'v': 1, 'ids': have}, separators=(',', ':')))
