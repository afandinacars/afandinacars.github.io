"""Make the copy of the owner's dashboard that runs on Cloudflare (afandinacars.com/admin/), from the page saved out of
the Claude artifact. The result holds the purchase prices: write it OUTSIDE any git repository and never commit it.

  python3 -I tools/admin_seed.py <saved dashboard html> <out dir>

Writes <out dir>/index.html.gz and prints the line to put in store/admin-seed.txt ("<name> <bytes> <sha256>").
What changes on the way (the cars, prices and settings are not touched):
  - the page's own pictures (logo, hero) point at the public site's files;
  - car photos are read through the dashboard's own door (/admin/p/<id>), which serves them from the site's photo
    store; the "archived" marks are dropped: off Claude there is no 5,000-file limit, every photo lives in the store;
  - plate blur uses the page's own free plate finder (Claude is not there to find the plates);
  - the page loads /admin/shim.js first: the stand-in for Claude's page tools (save, photo upload, download).
"""
import sys, os, re, json, gzip, hashlib

KNOWN = {"f12fd7cb2e7041627339683dc8e6eb93": "assets/logo.png", "c609bd84c88433314a1323d4fdd3fff5": "assets/logo-t.webp",
         "cdb8170f55023d47599e147bc23f4ff5": "assets/hero-bmw.webp", "0e99f9110f08e3ba07e3c220ecff476e": "assets/hero-kia.webp",
         "4da07f430d881867717866663b27b1dd": "assets/hero-hyundai.webp", "6dc41e5ecf90127c52759db6d298104d": "assets/hero-amg.webp",
         "223e9b07adc369fdd4c261c7d5303146": "assets/hero-bmw-800.webp", "d83652dc4221b36259bb78f8c1507a7f": "assets/hero-bmw.webp",
         "09fbf9c20c4ad26db78924c5ffb222a4": "assets/hero-kia-800.webp", "63515273994a48ea8ddfff55b1e2714f": "assets/hero-kia.webp",
         "d8803f8a8315c5f0c3614d00df3774ca": "assets/hero-hyundai-800.webp", "134fcdf6af19130b25974a1cccdc2674": "assets/hero-hyundai.webp",
         "4ddbc6793f865b91115a278a5691ceb7": "assets/hero-amg-800.webp", "611754baf96947db2a44dfe06a4a7a50": "assets/hero-amg.webp",
         "ca29351a49b8781e109d0012a1269ff0": "assets/logo-t.webp"}

TAG = '<meta name="robots" content="noindex,nofollow"><script src="/admin/shim.js"></script>'


def swap(s, a, b, what):
    if s.count(a) < 1:
        sys.exit('STOP: the dashboard changed, cannot find: ' + what)
    return s.replace(a, b)


def main(src, out):
    s = open(src, encoding='utf-8').read()
    m = re.search(r'(<script type="application/json" id="inventory">)(.*?)(</script>)', s, re.S)
    if not m:
        sys.exit('STOP: no inventory block')
    inv = json.loads(m.group(2))
    cars = inv.get('cars') or []
    dropped = 0
    for c in cars:
        for key in ('photos', 'report'):
            for p in c.get(key) or []:
                if isinstance(p, dict) and p.pop('a', None) is not None:
                    dropped += 1
    body = json.dumps(inv, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    s = s[:m.start(2)] + body + s[m.end(2):]
    for k, v in KNOWN.items():
        s = s.replace('/_blob/' + k, '/' + v)
    s = swap(s, 'const photoUrl=p=>p&&p.id?"/_blob/"+encodeURIComponent(p.id):"";',
             'const photoUrl=p=>p&&p.id?"/admin/p/"+encodeURIComponent(p.id):"";', 'photoUrl')
    s = swap(s, 'const thumbUrl=p=>p&&(p.t||p.id)?"/_blob/"+encodeURIComponent(p.t||p.id):"";',
             'const thumbUrl=p=>p&&(p.t||p.id)?"/admin/p/"+encodeURIComponent(p.id||p.t)+"?m=1":"";', 'thumbUrl')
    s = swap(s, 'fetch("/_blob/"+', 'fetch("/admin/p/"+', 'photo reads')
    # behave as the dashboard does on Claude, not as the public site (same host name here)
    s = s.replace('/(^|\\.)afandinacars\\.com$/.test(location.hostname)', 'false').replace('/afandinacars\\.com$/.test(location.hostname)', 'false')
    s = swap(s, 'else toast("الحفظ ما نجحش ("+(code||"خطأ")+"). جرب تاني.",4000);',
             'else if(code==="login")toast("الدخول انتهى. افتح الداشبورد في تبويب جديد وسجّل دخول، وارجع هنا واحفظ تاني.",8000);else if(code==="shrunk")toast("الحفظ اترفض: الصفحة الجديدة أصغر من نص القديمة. ما اتغيرش حاجة.",8000);else toast("الحفظ ما نجحش ("+(code||"خطأ")+"). جرب تاني.",4000);', 'save message')
    # plate blur: on Claude the page asks Claude where the plates are. Off Claude it uses its own free finder.
    s = swap(s, 'const sp=await getSample();if(!sp){setSampleErr("unavailable");return null}',
             'const sp=await getSample();if(!sp){const out=[];for(const b of blobs){let f=[];try{f=findPlates(await createImageBitmap(b)).map(q=>({x:q.x,y:q.y,w:q.w,h:q.h}))}catch(e){}out.push(f)}setSampleErr("");return out}', 'plate finder')
    if not s.startswith('<!doctype html><html><head>'):
        sys.exit('STOP: the dashboard changed, the page does not start as expected')
    s = s.replace('<head>', '<head>' + TAG, 1)
    os.makedirs(out, exist_ok=True)
    raw = gzip.compress(s.encode('utf-8'), 6, mtime=0)
    open(os.path.join(out, 'index.html.gz'), 'wb').write(raw)
    print('cars', len(cars), '| archived marks dropped', dropped, '| page', len(s.encode('utf-8')), 'bytes | gz', len(raw), file=sys.stderr)
    print('index.html.gz %d %s' % (len(raw), hashlib.sha256(raw).hexdigest()))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[2])
    d = out
    while d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, '.git')):
            sys.exit('STOP: the out folder is inside a git repository; the copy holds internal prices')
        d = os.path.dirname(d)
    main(sys.argv[1], out)
