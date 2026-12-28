"""How the scheduled jobs (site update, exchange rates, Encar watch) reach the owner's dashboard on Cloudflare.

The dashboard page (with the purchase prices) lives in a private store behind afandinacars.com/admin/. A job has no
login. It proves itself by pushing one line to this repo: the SHA-256 of a secret it just made, in store/admin-job.txt.
The Worker (tools/cf-admin/worker.js) lets that secret read and save the page for 90 minutes.

  python3 -I tools/admin_job.py open <repo> <work>
      pushes the pass, then writes into <work> (a folder OUTSIDE any git repository):
        page.html    the dashboard as it is now. To change data (rates, a car's status or price), edit the
                     inventory block of THIS file, then run `save`.
        admin.html   the same data inside the page as it was on Claude: the file tools/build_static.py and
                     tools/optimize_photos.py take. Read-only: changes to it are never saved.
  python3 -I tools/admin_job.py save <work>
      saves <work>/page.html. Exit 3 = someone saved in between (the owner, or another job): run `open` again into a
      new folder, redo the change there, and save again. Nothing was overwritten.
  python3 -I tools/admin_job.py photos <repo> <ids.json>
      for the build's list of photo ids the site does not have yet: fetches each one from the photo store into
      <repo>/assets/cars/<id>.jpg. Prints the ids it could not get; exit 3 if any.
  python3 -I tools/admin_job.py seed <repo> <claude page.html> <work>
      (moving day, or after a change to the dashboard's code) makes both files from a page saved out of the Claude
      artifact with tools/admin_seed.py and puts them in the store, replacing what is there.

  python3 -I tools/admin_job.py recode <repo> <work> <patch.py>
      a change to the dashboard's own code. Takes the page as it is now, runs `python3 -I <patch.py> <in> <out>` on
      its Claude form (the patch must leave the inventory alone), and stores the result as both files. Exit 3 = the
      owner saved while this ran: nothing was changed, run it again. Keep <patch.py> out of this repository when
      it holds wording from the dashboard's settings screens.

Never commit anything from <work>, and never print the inventory: it holds internal prices.
"""
import gzip, hashlib, json, os, re, secrets, subprocess, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

SITE = os.environ.get('AFANDINA_SITE', 'https://afandinacars.com').rstrip('/')
UA = 'afandina-sync/1'  # Cloudflare turns away Python's default user agent
INV = re.compile(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', re.S)
TICKETS = 'store/admin-job.txt'


def outside_git(path):
    d = os.path.abspath(path)
    while True:
        if os.path.isdir(os.path.join(d, '.git')):
            sys.exit('STOP: %s is inside a git repository; the page holds internal prices' % path)
        if d == os.path.dirname(d):
            return
        d = os.path.dirname(d)


def git(repo, *a, check=True):
    r = subprocess.run(['git', '-C', repo] + list(a), capture_output=True, text=True)
    if check and r.returncode:
        sys.exit('git %s failed: %s' % (a[0], (r.stderr or r.stdout).strip()[-400:]))
    return r


def call(method, path, nonce, body=None, headers=None, tries=14):
    """one request to the jobs' door; returns (status, headers, bytes)"""
    h = {'user-agent': UA, 'x-job': nonce}
    h.update(headers or {})
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(SITE + path, data=body, method=method, headers=h), timeout=180) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            data = e.read()
            # 403 right after the push: the Worker has not seen the new commit yet (GitHub can serve the pass file
            # up to five minutes late), so keep asking for a while
            if e.code in (403, 502, 503, 520, 522, 524) and k < tries - 1:
                time.sleep(min(45, 5 + 5 * k))
                continue
            return e.code, e.headers, data
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k >= tries - 1:
                raise
            time.sleep(4 + 3 * k)


def ticket(repo):
    """make a secret, push its hash, return the secret"""
    nonce = secrets.token_hex(32)
    line = '%s %s' % (hashlib.sha256(nonce.encode()).hexdigest(), datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
    p = os.path.join(repo, TICKETS)
    for attempt in range(5):
        old = open(p).read().split('\n') if os.path.exists(p) else []
        keep = [x for x in old if re.fullmatch(r'[0-9a-f]{64} \S+', x)][-11:]
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w').write('\n'.join(keep + [line]) + '\n')
        git(repo, 'add', TICKETS)
        git(repo, '-c', 'user.name=Claude', '-c', 'user.email=noreply@anthropic.com', 'commit', '-q', '-m', 'Pass for a scheduled job', '--', TICKETS)
        if git(repo, '-c', 'push.negotiate=true', 'push', '-q', 'origin', 'HEAD:main', check=False).returncode == 0:
            return nonce
        # main moved: take the pass commit back, bring main in, and write the pass again on top
        git(repo, 'reset', '-q', '--soft', 'HEAD~1')
        git(repo, 'reset', '-q', '--', TICKETS)
        git(repo, 'checkout', '-q', '--', TICKETS, check=False)
        if git(repo, 'pull', '-q', '--rebase', 'origin', 'main', check=False).returncode:
            sys.exit('STOP: could not bring main in before pushing the pass (uncommitted work in the way?)')
        time.sleep(2 + attempt)
    sys.exit('STOP: could not push the pass to main after 5 tries')


def inv_of(html, what):
    m = INV.search(html)
    if not m:
        sys.exit('STOP: no inventory block in ' + what)
    return m


def fetch(nonce, path, what):
    st, h, data = call('GET', path, nonce)
    if st != 200:
        sys.exit('STOP: could not read %s (HTTP %s %s)' % (what, st, data[:80].decode('utf-8', 'replace')))
    return gzip.decompress(data).decode('utf-8'), h.get('x-etag') or ''


def cmd_open(repo, work):
    outside_git(work)
    os.makedirs(work, exist_ok=True)
    nonce = ticket(repo)
    page, etag = fetch(nonce, '/admin-job/page', 'the dashboard')
    base, _ = fetch(nonce, '/admin-job/base', 'the build copy')
    mp, mb = inv_of(page, 'the dashboard'), inv_of(base, 'the build copy')
    inv = json.loads(mp.group(2))
    cars = inv.get('cars') or []
    if len(cars) < 50:
        sys.exit('STOP: the dashboard holds %d cars; refusing to go on' % len(cars))
    open(os.path.join(work, 'page.html'), 'w', encoding='utf-8').write(page)
    open(os.path.join(work, 'admin.html'), 'w', encoding='utf-8').write(base[:mb.start(2)] + mp.group(2) + base[mb.end(2):])
    json.dump({'nonce': nonce, 'etag': etag, 'size': len(page)}, open(os.path.join(work, '.job.json'), 'w'))
    print('opened: %d cars, page.html and admin.html in %s' % (len(cars), work))


def cmd_save(work):
    outside_git(work)
    j = json.load(open(os.path.join(work, '.job.json')))
    page = open(os.path.join(work, 'page.html'), encoding='utf-8').read()
    try:
        cars = json.loads(inv_of(page, 'page.html').group(2)).get('cars')
    except ValueError as e:
        sys.exit('STOP: the inventory in page.html is not valid JSON any more: %s' % e)
    if not isinstance(cars, list) or len(cars) < 50:
        sys.exit('STOP: page.html holds too few cars; nothing saved')
    if '<' in inv_of(page, 'page.html').group(2).replace('\\u003c', ''):
        sys.exit('STOP: a "<" in the inventory must be written \\u003c; nothing saved')
    raw = gzip.compress(page.encode('utf-8'), 6, mtime=0)
    st, h, data = call('PUT', '/admin-job/page', j['nonce'], raw, {'content-type': 'application/gzip', 'if-match': j['etag']})
    try:
        out = json.loads(data)
    except ValueError:
        out = {}
    if st == 200 and out.get('out') == 'ok':
        j['etag'] = out['etag']
        json.dump(j, open(os.path.join(work, '.job.json'), 'w'))
        print('saved: %d cars' % len(cars))
        return
    if st == 409 and out.get('out') == 'conflict':
        print('CONFLICT: someone saved the dashboard in between. Open again into a new folder, redo the change, save again.')
        sys.exit(3)
    sys.exit('STOP: not saved (HTTP %s %s)' % (st, out.get('out') or data[:80].decode('utf-8', 'replace')))


def cmd_photos(repo, ids_file):
    ids = [x for x in json.load(open(ids_file)) if isinstance(x, str) and re.fullmatch(r'[0-9a-f]{32}', x)]
    d = os.path.join(repo, 'assets', 'cars')
    os.makedirs(d, exist_ok=True)

    def one(i):
        dst = os.path.join(d, i + '.jpg')
        if os.path.exists(dst) and os.path.getsize(dst) > 0 and int(os.path.getmtime(dst)) != 946684800:
            return None
        for k in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(SITE + '/assets/cars/' + i + '.jpg', headers={'user-agent': UA}), timeout=60) as r:
                    data = r.read()
                if len(data) > 500 and data[:2] in (b'\xff\xd8', b'\x89P', b'RI'):
                    tmp = dst + '.part'
                    open(tmp, 'wb').write(data)
                    os.replace(tmp, dst)
                    return None
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return i
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                pass
            time.sleep(1 + 2 * k)
        return i

    with ThreadPoolExecutor(8) as ex:
        missing = [x for x in ex.map(one, ids) if x]
    print('photos: %d asked, %d could not be fetched' % (len(ids), len(missing)))
    if missing:
        print(json.dumps(missing))
        sys.exit(3)


def cmd_seed(repo, src, work):
    outside_git(work)
    os.makedirs(work, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    r = subprocess.run([sys.executable, '-I', os.path.join(here, 'admin_seed.py'), src, work], capture_output=True, text=True)
    if r.returncode:
        sys.exit('STOP: admin_seed.py failed: ' + (r.stderr or r.stdout).strip()[-300:])
    live = open(os.path.join(work, 'index.html.gz'), 'rb').read()
    base = gzip.compress(open(src, 'rb').read(), 6, mtime=0)
    nonce = ticket(repo)
    st, h, _ = call('GET', '/admin-job/page', nonce)
    hdr = {'content-type': 'application/gzip'}
    if st == 200:
        hdr['if-match'] = h.get('x-etag') or ''
    elif st != 404:
        sys.exit('STOP: could not reach the store (HTTP %s)' % st)
    for path, body in (('/admin-job/base', base), ('/admin-job/page', live)):
        st, _, data = call('PUT', path, nonce, body, hdr if path.endswith('page') else {'content-type': 'application/gzip'})
        if st != 200:
            sys.exit('STOP: %s not stored (HTTP %s %s)' % (path, st, data[:80].decode('utf-8', 'replace')))
    print('seeded: build copy and dashboard page are in the store (' + (r.stderr.strip().split('\n')[-1] if r.stderr else '') + ')')


def cmd_recode(repo, work, patch):
    outside_git(work)
    os.makedirs(work, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    nonce = ticket(repo)
    page, etag = fetch(nonce, '/admin-job/page', 'the dashboard')
    base, _ = fetch(nonce, '/admin-job/base', 'the build copy')
    mp, mb = inv_of(page, 'the dashboard'), inv_of(base, 'the build copy')
    src, out = os.path.join(work, 'admin.html'), os.path.join(work, 'admin.new.html')
    open(src, 'w', encoding='utf-8').write(base[:mb.start(2)] + mp.group(2) + base[mb.end(2):])
    r = subprocess.run([sys.executable, '-I', patch, src, out], capture_output=True, text=True)
    if r.returncode or not os.path.exists(out):
        sys.exit('STOP: the patch failed: ' + (r.stderr or r.stdout).strip()[-400:])
    new = open(out, encoding='utf-8').read()
    if inv_of(new, 'the patched page').group(2) != mp.group(2):
        sys.exit('STOP: the patch changed the inventory; nothing stored')
    seed = os.path.join(work, 'seed')
    os.makedirs(seed, exist_ok=True)
    r = subprocess.run([sys.executable, '-I', os.path.join(here, 'admin_seed.py'), out, seed], capture_output=True, text=True)
    if r.returncode:
        sys.exit('STOP: admin_seed.py failed: ' + (r.stderr or r.stdout).strip()[-300:])
    live = open(os.path.join(seed, 'index.html.gz'), 'rb').read()
    st, _, data = call('PUT', '/admin-job/page', nonce, live, {'content-type': 'application/gzip', 'if-match': etag})
    if st == 409:
        print('CONFLICT: the owner saved while this ran. Nothing was changed; run it again.')
        sys.exit(3)
    if st != 200:
        sys.exit('STOP: page not stored (HTTP %s %s)' % (st, data[:80].decode('utf-8', 'replace')))
    st, _, data = call('PUT', '/admin-job/base', nonce, gzip.compress(new.encode('utf-8'), 6, mtime=0), {'content-type': 'application/gzip'})
    if st != 200:
        sys.exit('STOP: the page is stored but the build copy is not (HTTP %s): run recode again' % st)
    print('recoded: dashboard page and build copy stored')


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'open':
        cmd_open(a[1], a[2])
    elif len(a) == 2 and a[0] == 'save':
        cmd_save(a[1])
    elif len(a) == 3 and a[0] == 'photos':
        cmd_photos(a[1], a[2])
    elif len(a) == 4 and a[0] == 'seed':
        cmd_seed(a[1], a[2], a[3])
    elif len(a) == 4 and a[0] == 'recode':
        cmd_recode(a[1], a[2], a[3])
    else:
        sys.exit(__doc__)
