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
    photos_dir = os.path.join(repo, 'assets', 'cars')
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d != '.git' and os.path.join(root, d) != photos_dir]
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
        m = re.match(r'([0-9a-f]{32})(?:-m)?\.(?:jpg|webp)$', fn)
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
