"""Weekly cleanup of the photo store (asked for by the owner on 2026-12-29).

A car the owner deletes from his dashboard leaves its photo files behind in the Cloudflare photo store. This finds the
files no car in the dashboard uses any more and deletes them, FOR GOOD, but never in a hurry:

  * a file is "unused" when its 32-letter photo id appears nowhere in the dashboard page, and not in the site's
    record of recently sold cars either (store/sold.json: their pages stay up for 30 days);
  * an unused file is only noted the first time it is seen. It is deleted when a later run, at least 7 days after,
    still finds it unused, and the file itself is at least 7 days old (a photo is uploaded before its car is saved);
  * if more than 35% of the store looks unused, or the dashboard looks wrong, nothing is deleted.

  python3 -I tools/admin_prune.py run <repo> [--dry]

Prints counts only. The last line starts with PRUNE OK, PRUNE DRY or PRUNE STOP.
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import admin_job as J

WAIT = 7 * 86400
NAME = re.compile(r'([0-9a-f]{32})(?:-m|-s)?\.(?:jpg|webp)')


def stop(why):
    print('PRUNE STOP: ' + why)
    sys.exit(2)


def get_json(nonce, path):
    st, _, data = J.call('GET', path, nonce)
    if st != 200:
        stop('could not read %s (HTTP %s)' % (path.split('?')[0], st))
    return json.loads(data)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] != 'run':
        sys.exit(__doc__)
    repo, dry = a[1], '--dry' in a
    nonce = J.ticket(repo)
    page, _ = J.fetch(nonce, '/admin-job/page', 'the dashboard')
    cars = json.loads(J.inv_of(page, 'the dashboard').group(2)).get('cars') or []
    used = set(re.findall(r'(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])', page))
    # a sold car keeps a page on the site for 30 days even after the owner deletes it from the dashboard
    # (tools/build_static.py, store/sold.json): its photos are in use until that page is gone
    try:
        used |= set(re.findall(r'(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])', open(os.path.join(repo, 'store', 'sold.json'), encoding='utf-8').read()))
    except OSError:
        pass
    if len(cars) < 50 or len(used) < 1000:
        stop('the dashboard looks wrong (%d cars, %d photo ids)' % (len(cars), len(used)))
    files, cursor = [], ''
    while True:
        d = get_json(nonce, '/admin-job/photos' + ('?cursor=' + cursor if cursor else ''))
        files += d['files']
        cursor = d.get('cursor')
        if not cursor:
            break
    if len(files) < 1000:
        stop('the photo store listing looks wrong (%d files)' % len(files))
    now = int(time.time())
    unused = {}
    for n, size, up in files:
        m = NAME.fullmatch(n)
        if m and m.group(1) not in used:
            unused[n] = (size, up)
    if len(unused) > 0.35 * len(files):
        stop('%d of %d files look unused, too many to believe; nothing deleted' % (len(unused), len(files)))
    old = get_json(nonce, '/admin-job/state')
    seen = old.get('seen') if isinstance(old.get('seen'), dict) else {}
    state = {n: int(seen.get(n) or now) for n in unused}
    go = sorted(n for n in unused if now - state[n] >= WAIT and now - unused[n][1] >= WAIT)
    freed = sum(unused[n][0] for n in go)
    head = '%d files in the store, %d cars, %d unused (%d newly noted)' % (len(files), len(cars), len(unused), sum(1 for n in unused if n not in seen))
    if dry:
        print('PRUNE DRY: %s; would delete %d files, %.1f MB' % (head, len(go), freed / 1e6))
        return
    done = 0
    for i in range(0, len(go), 1000):
        part = go[i:i + 1000]
        st, _, data = J.call('POST', '/admin-job/prune', nonce, json.dumps({'names': part}).encode(), {'content-type': 'application/json'})
        if st != 200:
            break
        done += len(part)
        for n in part:
            state.pop(n, None)
    st, _, _ = J.call('PUT', '/admin-job/state', nonce, json.dumps({'seen': state, 'at': now}).encode(), {'content-type': 'application/json'})
    if st != 200:
        stop('deleted %d files but could not save the notes (HTTP %s)' % (done, st))
    if done < len(go):
        stop('%s; deleted %d of %d files, then the store refused' % (head, done, len(go)))
    print('PRUNE OK: %s; deleted %d files, %.1f MB' % (head, done, freed / 1e6))


if __name__ == '__main__':
    main()
