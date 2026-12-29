"""Car photos that live only in the Cloudflare photo store, not in this repository.

Why: every photo committed here stays in GitHub's history for good, and the repository was growing by about
2 GB a month. From 2026-12-25 a new photo is sent straight to the store and only a line about it is kept here.

  store/photos.txt   one line per photo file that is in the store but not in git: "<name> <bytes> <width> <height>"
  store/up/<xx>.txt  the files the newest sync is sending: "<name> <bytes> <sha256>". The store's door
                     (tools/cf/worker.js, /put) lets a file in only if main's newest commit lists it here.

The build tools look at assets/cars/ to learn which photos and copies exist. In a fresh clone the photos that
are only in the store are missing, so `prepare` puts an empty stand-in of the right size in their place (marked by
its date, 2000-01-01). Stand-ins and new photos are ignored by git (.gitignore).

Commands (run from anywhere; <repo> is the site folder):
  prepare <repo>         before the build: re-check the last upload, then make the stand-ins
  new <repo>             names of the real photo files that git does not hold (not stand-ins), one per line
  reach                  exit 0 if the store's door answers
  collect <repo> direct|git|none
                         after the build: drop the lines of files the build deleted; with "direct" also add the
                         new files and write store/up/
  upload <repo> <sha>    send the files listed in store/up/; prints the names that did not get in; exit 3 if any
  drop <repo>            take the names given on stdin out of store/photos.txt and store/up/
"""
import hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

DOOR = os.environ.get('AFANDINA_STORE', 'https://afandina-photos.mahmoudkotb199.workers.dev').rstrip('/')
RAW = os.environ.get('AFANDINA_RAW', 'https://raw.githubusercontent.com/afandinacars/afandinacars.github.io')
NAME = re.compile(r'[0-9a-f]{32}(?:-m|-s)?\.(?:jpg|webp)')
STUB_MTIME = 946684800  # 2000-01-01 00:00 UTC
UA = 'afandina-sync/1'  # Cloudflare turns away Python's default user agent with a 403


def cars(repo):
    return os.path.join(repo, 'assets', 'cars')


def is_stub(path):
    """True for a stand-in file (an empty file of the photo's size, dated 2000-01-01)."""
    try:
        return int(os.stat(path).st_mtime) == STUB_MTIME
    except OSError:
        return False


_cache = {}


def load(repo):
    """{name: (bytes, width, height)} from store/photos.txt"""
    p = os.path.join(repo, 'store', 'photos.txt')
    d = {}
    if os.path.isfile(p):
        for line in open(p, encoding='utf-8'):
            a = line.split()
            if len(a) >= 2 and NAME.fullmatch(a[0]) and a[1].isdigit():
                d[a[0]] = (int(a[1]), int(a[2]) if len(a) > 3 and a[2].isdigit() else 0, int(a[3]) if len(a) > 3 and a[3].isdigit() else 0)
    return d


def save(repo, d):
    p = os.path.join(repo, 'store', 'photos.txt')
    if not d and not os.path.exists(p):
        return
    os.makedirs(os.path.join(repo, 'store'), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(''.join(f'{n} {v[0]} {v[1]} {v[2]}\n' for n, v in sorted(d.items())))


def dims(repo, name):
    """(width, height) of a photo that is only in the store, or None"""
    if repo not in _cache:
        _cache[repo] = load(repo)
    v = _cache[repo].get(name)
    return (v[1], v[2]) if v and v[1] and v[2] else None


def tickets(repo):
    """{name: (bytes, sha256)} from store/up/"""
    d, up = {}, os.path.join(repo, 'store', 'up')
    if os.path.isdir(up):
        for fn in os.listdir(up):
            if re.fullmatch(r'[0-9a-f]{2}\.txt', fn):
                for line in open(os.path.join(up, fn), encoding='utf-8'):
                    a = line.split()
                    if len(a) == 3 and NAME.fullmatch(a[0]) and a[1].isdigit():
                        d[a[0]] = (int(a[1]), a[2])
    return d


def write_tickets(repo, t):
    up = os.path.join(repo, 'store', 'up')
    if os.path.isdir(up):
        for fn in os.listdir(up):
            if fn.endswith('.txt'):
                os.remove(os.path.join(up, fn))
    if not t:
        return
    os.makedirs(up, exist_ok=True)
    by = {}
    for n, (size, digest) in sorted(t.items()):
        by.setdefault(n[:2], []).append(f'{n} {size} {digest}\n')
    for xx, lines in by.items():
        open(os.path.join(up, xx + '.txt'), 'w', encoding='utf-8').write(''.join(lines))


def tracked(repo):
    out = subprocess.run(['git', '-C', repo, 'ls-files', '-z', '--', 'assets/cars'], capture_output=True, check=True).stdout
    return {p.rsplit('/', 1)[-1] for p in out.decode().split('\0') if p}


def new_files(repo):
    """real photo files that git does not hold: the ones this run fetched or made"""
    d = cars(repo)
    if not os.path.isdir(d):
        return []
    have = tracked(repo)
    return sorted(fn for fn in os.listdir(d) if NAME.fullmatch(fn) and fn not in have and not is_stub(os.path.join(d, fn)))


def call(path, body=None, method=None, timeout=40):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    req = urllib.request.Request(DOOR + path, data=data, method=method or ('POST' if data is not None else 'GET'), headers={'user-agent': UA})
    if isinstance(body, bytes):
        req.add_header('content-type', 'application/octet-stream')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or '{}')
        except Exception:
            return e.code, {}


def reach():
    try:
        s, j = call('/', timeout=15)
        return s == 200 and j.get('service') == 'afandina-photos' and int(j.get('v') or 0) >= 2
    except Exception:
        return False


def has(names):
    """{name: bytes in the store, or 0}"""
    names, out = list(names), {}

    def ask(chunk):
        for attempt in range(3):
            try:
                s, j = call('/has', {'names': chunk})
                if s == 200:
                    return j.get('out') or {}
            except Exception:
                pass
            time.sleep(2 * (attempt + 1))
        raise RuntimeError('the store did not answer')
    with ThreadPoolExecutor(6) as ex:
        for part in ex.map(ask, [names[i:i + 40] for i in range(0, len(names), 40)]):
            out.update(part)
    return out


def prepare(repo):
    d = load(repo)
    t = tickets(repo)
    # the last sync's files: if that run stopped half-way, some lines here name files that never reached the store.
    # Those lines go, so the build asks for the photos again.
    if t and d:
        if reach():
            try:
                got = has([n for n in t if n in d])
                lost = [n for n, size in got.items() if not size]
                for n in lost:
                    d.pop(n, None)
                if lost:
                    save(repo, d)
                    write_tickets(repo, {n: v for n, v in t.items() if n not in lost})
                print(f'store: last upload re-checked, {len(lost)} of {len(got)} files were not in the store' + (' and will be fetched again' if lost else ''))
            except Exception as e:
                print('store: could not re-check the last upload:', e)
        else:
            print('store: not reachable from here, last upload not re-checked')
    cd = cars(repo)
    os.makedirs(cd, exist_ok=True)
    made = 0
    for n, v in d.items():
        f = os.path.join(cd, n)
        if not os.path.exists(f):
            with open(f, 'wb') as fh:
                fh.truncate(v[0])
            os.utime(f, (STUB_MTIME, STUB_MTIME))
            made += 1
    open(os.path.join(cd, '.prepared'), 'w').write(str(len(d)))
    print(f'store: {len(d)} photo files are only in the store, {made} stand-ins made')


def collect(repo, mode):
    from PIL import Image
    d = load(repo)
    cd = cars(repo)
    gone = [n for n in d if not os.path.exists(os.path.join(cd, n))]
    # a line is dropped only when the build deleted its stand-in. Without `prepare` there were no stand-ins,
    # and a build never deletes most of the photos, so in both cases nothing is dropped.
    if gone and (not os.path.exists(os.path.join(cd, '.prepared')) or len(gone) > max(3000, len(d) * 0.6)):
        print(f'WARN: store: {len(gone)} of {len(d)} listed files are not in the folder; the list is left as it is', file=sys.stderr)
        gone = []
    for n in gone:
        d.pop(n)
    added = 0
    if mode == 'direct':
        t = {}
        for n in new_files(repo):
            f = os.path.join(cd, n)
            b = open(f, 'rb').read()
            try:
                with Image.open(f) as im:
                    w, h = im.size
            except Exception:
                w = h = 0
            d[n] = (len(b), w, h)
            t[n] = (len(b), hashlib.sha256(b).hexdigest())
            added += 1
        write_tickets(repo, t)
    if gone or added:
        save(repo, d)
    print(json.dumps({'mode': mode, 'new': added, 'dropped': len(gone), 'in_store_only': len(d)}))


def upload(repo, sha):
    t = tickets(repo)
    if not t:
        print('store: nothing to send', file=sys.stderr)
        return 0
    cd = cars(repo)
    # GitHub must be serving the new commit's list before the door is asked to read it
    first = sorted(t)[0][:2]
    for attempt in range(30):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{RAW}/{sha}/store/up/{first}.txt', headers={'user-agent': UA}), timeout=20) as r:
                if r.status == 200:
                    break
        except Exception:
            pass
        time.sleep(3)
    else:
        print('store: GitHub is not serving the new commit yet', file=sys.stderr)
        print('\n'.join(sorted(t)))
        return 3
    sizes = {}
    state = {'down': 0}

    def send(n):
        f = os.path.join(cd, n)
        if not os.path.isfile(f) or is_stub(f):
            return n, 'nofile'
        if state['down'] >= 12:  # the store stopped answering: do not wait on every remaining file
            return n, 'skipped'
        body = open(f, 'rb').read()
        last = 'err'
        for attempt in range(8):
            j = {}
            try:
                s, j = call(f'/put/{n}?sha={sha}', body, 'PUT')
                last = j.get('out') or f'http{s}'
            except Exception:
                last = 'net'
            if last in ('ok', 'have'):
                if j.get('size') and j['size'] != len(body):
                    sizes[n] = j['size']
                state['down'] = 0
                return n, last
            if last in ('size', 'notphoto', 'sum', 'bad'):
                return n, last
            # 'noticket' is also what the door says when it could not read the list from GitHub: worth two more tries
            if last == 'noticket' and attempt >= 2:
                return n, last
            time.sleep(3 if last == 'nothead' else 2 * (attempt + 1))
        state['down'] += 1
        return n, last

    def one_pass(names):
        state['down'] = 0
        with ThreadPoolExecutor(6) as ex:
            for n, r in ex.map(send, names):
                res[n] = r
        return sorted(n for n in names if res[n] not in ('ok', 'have', 'nofile'))
    # On 2026-12-29 the door refused 3,186 of 7,094 files: it asks GitHub for main's newest commit on every call,
    # GitHub stopped answering it for a while in the middle of a long upload, twelve files in a row failed and the
    # rest were skipped into git. A refusal like that passes by itself, so the files still out are tried again
    # after a rest, up to three more times, before any of them is given up to git.
    res = {}
    left = one_pass(sorted(t))
    for rest in (90, 180, 300):
        if not left:
            break
        why = {}
        for n in left:
            why[res[n]] = why.get(res[n], 0) + 1
        print(f'store: {len(left)} files not taken yet {why}; trying again in {rest} s', file=sys.stderr)
        time.sleep(rest)
        left = one_pass(left)
    failed = sorted(n for n, r in res.items() if r not in ('ok', 'have'))
    if failed:
        why = {}
        for n in failed:
            why[res[n]] = why.get(res[n], 0) + 1
        print(f'store: {len(failed)} files refused for good {why}', file=sys.stderr)
    # believe the store, not the answers: ask it once more what it holds
    try:
        got = has([n for n in res if n not in failed])
        failed = sorted(set(failed) | {n for n, size in got.items() if not size})
    except Exception as e:
        print('store: could not confirm the upload:', e, file=sys.stderr)
    if sizes:
        d = load(repo)
        for n, size in sizes.items():
            if n in d:
                d[n] = (size, d[n][1], d[n][2])
        save(repo, d)
    why = {}
    for n in failed:
        why[res.get(n, '?')] = why.get(res.get(n, '?'), 0) + 1
    print(f'store: sent {len(res) - len(failed)} of {len(res)} files' + (f', not in: {len(failed)} {json.dumps(why)}' if failed else ''), file=sys.stderr)
    if failed:
        print('\n'.join(failed))
        return 3
    return 0


def drop(repo, names):
    names = {n.strip() for n in names if n.strip()}
    d = load(repo)
    for n in names:
        d.pop(n, None)
    save(repo, d)
    write_tickets(repo, {n: v for n, v in tickets(repo).items() if n not in names})
    print(f'store: {len(names)} names taken out of the list', file=sys.stderr)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == 'prepare':
        prepare(a[1])
    elif a[0] == 'new':
        print('\n'.join(new_files(a[1])))
    elif a[0] == 'reach':
        sys.exit(0 if reach() else 1)
    elif a[0] == 'collect':
        collect(a[1], a[2] if len(a) > 2 else 'none')
    elif a[0] == 'upload':
        sys.exit(upload(a[1], a[2]))
    elif a[0] == 'drop':
        drop(a[1], sys.stdin.read().split('\n'))
    else:
        sys.exit(__doc__)
