"""Build the public GitHub Pages copy of the Afandina showroom from the artifact HTML.
usage: python3 build_static.py <artifact_html> <repo_dir>
Maps /_blob/<id> -> assets/<file>; car photos -> assets/cars/<id>.jpg (must be copied separately)."""
import sys,re,os,json,hashlib,time
import datetime as _dt0
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))   # the other tools (python3 -I leaves the script's folder out)
src,repo=sys.argv[1],sys.argv[2]
# optional 3rd argument: a folder of car JSON files exported from the staff dashboard's database
STAFF_DIR=sys.argv[3] if len(sys.argv)>3 else None
# Mercedes, BMW, Genesis, Ford, the Palisade, the petrol Grandeur, the petrol K9 and the 2022-2023 petrol/hybrid
# Santa Fe ship to Saudi only. The dashboard page has the same rule (saOnly): change both together.
SA_ONLY=re.compile(r'mercedes|benz|bmw|genesis|ford|porsche|포르쉐|بورش|ferrari|페라리|فيراري|فراري',re.I)
SA_ONLY_TASMAN=re.compile(r'tasman|타스만|تاسمان|طاسمان',re.I)
SA_ONLY_MODEL=re.compile(r'grandeur|그랜저|جراندير|جرانديور|غراندير',re.I)
SA_ONLY_PALISADE=re.compile(r'palisade|팰리세이드|باليسيد|بالسيد|باليساد|بليسيد',re.I)
# "K9" must stand alone (K900 is its name abroad), so EV9, Ioniq9 and G90 are not caught
SA_ONLY_K9=re.compile(r'(?:^|[^a-z0-9])k\s*-?\s*9(?![0-9a-z])|k900|케이\s*9|كي ?9|كيه ?9',re.I)
SA_ONLY_SANTAFE=re.compile(r'santa\s*-?\s*fe|싼타페|سانتا ?في|سنتافي|سانتافيه',re.I)
# the car page's "tell me if the price drops": when the visitor is signed in and the site can send e-mail, the link saves an
# alert in his account (one tap, no WhatsApp); otherwise it stays the WhatsApp message. Car id read from the address.
_ALJS=('<script>(function(){if(!/(?:^|; )af_u=1/.test(document.cookie))return;var a=document.querySelector("p.al a");if(!a)return;var id=(location.pathname.match(/\\/car\\/([A-Za-z0-9-]+)/)||[])[1];if(!id)return;'
       'function api(m,p,b){return fetch("/api/acct/"+p,{method:m,credentials:"same-origin",headers:m==="GET"?{}:{"content-type":"application/json"},body:m==="GET"?void 0:JSON.stringify(b)}).then(function(r){return r.json()})}'
       'Promise.all([api("GET","me"),api("GET","mail")]).then(function(x){var me=x[0].me;if(!me||!x[1].on)return;var on=(me.alerts||[]).indexOf(id)>=0,wa=a.href;'
       'function draw(){a.textContent=on?"🔔 هنبلّغك بالإيميل لو السعر نزل ✓ (اضغط للإلغاء)":"🔔 بلّغني بالإيميل لو سعر العربية دي نزل";a.href="#";a.style.color=on?"#0B5A34":""}draw();'
       'a.addEventListener("click",function(e){e.preventDefault();var b=on?{dropAlert:id}:{addAlert:id};api("PUT","data",b).then(function(j){if(j.me){on=(j.me.alerts||[]).indexOf(id)>=0;draw()}else a.href=wa})})}).catch(function(){})})()</script>')
_DROPS=[]   # cars whose price dropped in this build, for tools/price_mail.py (filled while prices are worked out)
def _sa_only(c):
    if SA_ONLY.search(str(c.get('brand',''))): return True
    if SA_ONLY_TASMAN.search(str(c.get('model',''))): return True   # the Kia Tasman, likewise
    if SA_ONLY_PALISADE.search(str(c.get('model',''))): return True   # the Palisade: every year and fuel
    if (SA_ONLY_MODEL.search(str(c.get('model',''))) or SA_ONLY_K9.search(str(c.get('model','')))) and str(c.get('fuel','')).lower() in ('petrol','gasoline','بنزين'): return True
    # Santa Fe of model years 2022 and 2023, petrol or hybrid, ships to Saudi only as well
    try: y=int(float(c.get('year') or 0))
    except (TypeError,ValueError): y=0
    return bool(SA_ONLY_SANTAFE.search(str(c.get('model','')))) and 2022<=y<=2023 and str(c.get('fuel','')).lower() in ('petrol','gasoline','بنزين','hybrid','hev','هايبرد')
_TXT=('brand','model','trim','body','fuel','trans','drive','color','interior','inspection','branch','status','currency','note','video','addedAt')
_NUMS=('year','km','cc','hp','seats','krw','price')
def _staff_cars():
    out=[]
    if not STAFF_DIR or not os.path.isdir(STAFF_DIR): return out
    for fn in sorted(os.listdir(STAFF_DIR)):
        if not fn.endswith('.json'): continue
        try: d=json.load(open(os.path.join(STAFF_DIR,fn),encoding='utf-8'))
        except Exception: print('WARN: bad staff car file',fn,file=sys.stderr); continue
        if not isinstance(d,dict): continue
        cid=re.sub(r'[^A-Za-z0-9-]','',str(d.get('id') or fn[:-5]))
        if not cid or not d.get('brand') or not d.get('model'): continue
        c={'id':cid}
        for k in _TXT:
            if isinstance(d.get(k),str): c[k]=d[k][:4000]
        for k in _NUMS:
            v=d.get(k)
            if isinstance(v,(int,float)) and not isinstance(v,bool): c[k]=v
        if c.get('status') not in ('available','reserved','sold'): c['status']='available'
        if d.get('auto') in ('both','eg','sa'): c['auto']=d['auto']
        c['photos']=[{k:v for k,v in ph.items() if k in ('id','t') and isinstance(v,str) and re.fullmatch(r'[0-9a-f]{32}',v)}
                     for ph in (d.get('photos') or []) if isinstance(ph,dict) and re.fullmatch(r'[0-9a-f]{32}',str(ph.get('id','')))]
        c['report']=[]
        if d.get('hidden') is True or not c['photos']: c['draft']=True
        c['sample']=False
        out.append(c)
    return out
STAFF=_staff_cars()
STAFF_PHOTOS={x for c in STAFF for p in c['photos'] for x in (p.get('id'),p.get('t')) if x}
s=open(src,encoding='utf-8').read()
# strip any doctype skeleton the artifact service added
i=s.find('<title>'); 
if i>0: s=s[i:]
s=re.sub(r'</body></html>\s*$','',s)
s=s.replace('https://afandinacars.github.io/','https://afandinacars.com/')

# --- per-car view tracking: each opened car becomes its own page path (/car/<id>/),
# which Cloudflare Web Analytics counts (it patches history.pushState).
_TRK=[
 ('if(!fromHash){try{history.replaceState(null,"","#car-"+c.id)}catch(e){location.hash="car-"+c.id}}',
  'if(fromHash!=="pop"){try{if(fromHash)history.replaceState(null,"","/");history.pushState({car:c.id},"","/car/"+c.id+"/")}catch(e){}}'),
 ('$("detail").addEventListener("close",()=>{if(location.hash.startsWith("#car-")){try{history.replaceState(null,"",location.pathname+location.search)}catch(e){}}});',
  '$("detail").addEventListener("close",()=>{if(location.pathname.startsWith("/car/")||location.hash.startsWith("#car-")){try{history.replaceState(null,"","/")}catch(e){}}});\nwindow.addEventListener("popstate",()=>{const m=location.pathname.match(/^\\/car\\/([A-Za-z0-9-]+)\\/?$/);const d=$("detail");if(m){if(!d.open)openCar(m[1],"pop")}else if(d.open)d.close()});'),
]
for _a,_b in _TRK:
    if _a in s: s=s.replace(_a,_b)
    else: print("WARN: tracking hook not found", file=sys.stderr)
# --- keep internal pricing out of the public copy: work out each final price here,
# then drop Korea prices, formulas, margins and commissions from the published data.
import math
def _r(x): return int(math.floor(x+0.5))
def _int(x): return int(x) if float(x).is_integer() else x
def _num(v,d=0):
    try: return float(v) if v not in (None,"") else d
    except: return d
# one spelling per value on the public pages: hand-typed and Encar-imported cars spell the same thing differently
_BRAND_HOME={"KG_Mobility_Ssangyong":"KGM","KG_Mobility":"KGM","KG Mobility":"KGM","Ssangyong":"SsangYong","Mercedes Benz":"Mercedes-Benz","Landrover":"Land Rover","Mini":"MINI"}
_COLOR={"white":"أبيض","pearl white":"أبيض لؤلؤي","black":"أسود","silver":"فضي","bright silver":"فضي فاتح","galaxy silver":"فضي جالاكسي","gray":"رمادي","grey":"رمادي","dark gray":"رمادي غامق","dark grey":"رمادي غامق",
 "blue":"أزرق","sky blue":"أزرق سماوي","navy":"كحلي","red":"أحمر","maroon":"نبيتي","green":"أخضر","dark green":"أخضر غامق","light green":"أخضر فاتح","turquoise":"تركواز","brown":"بني","beige":"بيج",
 "gold":"ذهبي","light gold":"ذهبي فاتح","champagne gold":"ذهبي شامبين","orange":"برتقالي","yellow":"أصفر","purple":"بنفسجي","pink":"وردي",
 "white two-tone":"أبيض لونين","black two-tone":"أسود لونين","silver two-tone":"فضي لونين","gold two-tone":"ذهبي لونين","brown two-tone":"بني لونين"}
_WORDS={"اوارانج":"أورانج","اورانج":"أورانج","اسود":"أسود","اخضر":"أخضر","احمر":"أحمر","اصفر":"أصفر","ابيض":"أبيض","ازرق":"أزرق","بلو":"أزرق","الكنترا":"ألكانترا"}
def _norm_values(cars):
    names={}
    for c in cars:
        if c.get('brand') in _BRAND_HOME: c['brand']=_BRAND_HOME[c['brand']]
        m=re.sub(r'\s+',' ',str(c.get('model') or '')).strip()
        if m: c['model']=m; d=names.setdefault((c.get('brand'),m.lower()),{}); d[m]=d.get(m,0)+1
    for c in cars:
        d=names.get((c.get('brand'),str(c.get('model') or '').lower()))
        if d and len(d)>1: c['model']=max(d,key=lambda k:(d[k],k))   # "TUCSON" x4 vs "Tucson" x48 -> "Tucson"
        t=c.get('trim')
        if isinstance(t,str): t=c['trim']=re.sub(r'\b(\d),(\d)(?=\s|T\b|$)',r'\1.\2',re.sub(r'\s+',' ',t)).strip()
        t=t or ''
        k=c.get('color')
        if isinstance(k,str): c['color']=_COLOR.get(re.sub(r'\s+',' ',k).strip().lower(),k.strip())
        k=c.get('interior')
        if isinstance(k,str) and k:
            k=re.sub(r'\s*[x×]\s*',' × ',k.strip()); c['interior']=' '.join(_WORDS.get(w,w) for w in k.split())
        k=c.get('trans')
        if isinstance(k,str): c['trans']={'manual':'يدوي','automatic':'اتوماتيك','auto':'اتوماتيك'}.get(k.strip().lower(),re.sub(r'(\d)(سرعات)',r'\1 \2',k.strip()).replace('ايسين','آيسين'))
        k=c.get('inspection')
        if isinstance(k,str): c['inspection']='زيرو' if k.strip().lower()=='zero' else re.sub(r'بدون\.\s*','بدون ',k.strip())
        # the trim says it plainly: all-wheel drive, or a hybrid that the source listed as petrol
        if not c.get('drive') and re.search(r'\b(4WD|AWD|xDrive|4MATIC|HTRAC)',t,re.I): c['drive']='awd'
        if c.get('fuel')=='petrol' and re.search(r'\bHEV\b|\bhybrid\b',t,re.I) and not re.search(r'\bmild',t,re.I): c['fuel']='hybrid'

HIST={}; SOLD_DAY={}; SOLD=[]; DEAL={}; ALLST={}
SOLD_FIELDS=('brand','model','trim','year','km','body','cc','hp','fuel','trans','drive','seats','color','interior','inspection','branch','photos','addedAt','note')
SOLD_KEEP=30   # a sold car keeps its page for this many days (owner, 2026-12-30), then the page sends visitors to the model
def _sold_split(inv):
    """Sold cars leave the home page's data. The ones sold in the last SOLD_KEEP days are kept aside (SOLD) for
    their own pages. store/sold.json is the site's own record of them: the day a car was first seen sold, the price
    it had that day (so the page shows the last price it was offered at, not one recalculated with today's exchange
    rate) and the car's public details. The record is what the page is made from, so a sold car the owner deletes
    from the dashboard keeps its "sold" page until the SOLD_KEEP days are over (he clears sold cars out often).
    A car that is still in the dashboard is the dashboard's to decide: put back on sale or hidden, its page goes."""
    f=os.path.join(repo,'store','sold.json')
    try: old=json.load(open(f,encoding='utf-8'))
    except Exception: old={}
    if not isinstance(old,dict): old={}
    today=_dt0.date.today(); new={}
    def fresh(r):
        try: return 0<=(today-_dt0.date.fromisoformat(str(r.get('d'))[:10])).days<=SOLD_KEEP
        except ValueError: return False
    for c in inv.get('cars',[]):
        if c.get('status')!='sold': continue
        cid=str(c.get('id') or '')
        r=dict(old[cid]) if isinstance(old.get(cid),dict) else {'d':SOLD_DAY.get(c.get('id')) or today.isoformat(),'price':c.get('price'),'currency':c.get('currency'),'prices':c.get('prices'),'priceNote':c.get('priceNote')}
        if fresh(r): r['car']={k:c[k] for k in SOLD_FIELDS if c.get(k) not in (None,'')}; r['hist']=HIST.get(c.get('id'))
        else: r.pop('car',None); r.pop('hist',None)
        new[cid]=r
    for cid,r in old.items():
        if cid in new or cid in ALLST or not isinstance(r,dict): continue
        if r.get('car') and fresh(r): new[cid]=r
    for cid,r in new.items():
        if not (isinstance(r.get('car'),dict) and fresh(r)): continue
        c=dict(r['car'],id=cid,status='sold',price=r.get('price'),currency=r.get('currency'),soldAt=str(r['d'])[:10])
        if r.get('prices'): c['prices']=r['prices']
        if r.get('priceNote'): c['priceNote']=r['priceNote']
        if isinstance(r.get('hist'),dict): HIST.setdefault(cid,r['hist'])
        SOLD.append(c)
    inv['cars']=[c for c in inv.get('cars',[]) if c.get('status')!='sold']
    os.makedirs(os.path.dirname(f),exist_ok=True)
    json.dump(new,open(f,'w',encoding='utf-8'),ensure_ascii=False,sort_keys=True,indent=0)
def _rate_deals(inv):
    """see tools/deal.py: each available car next to the cars like it. The home page gets one short list,
    inv['best'] = [ids with a great price, ids with a good price], each in the order the "best value" sort shows
    them: one model after another, so the top of the page is not thirty copies of one car. (A list of ids costs
    3 KB; a field on each of 4,000 cars cost 16.)"""
    try:
        import deal
        rows=[]
        for c in inv.get('cars',[]):
            if c.get('status')!='available': continue
            q=(c.get('prices') or {}).get('sa') or {}
            p,cur=(q.get('price'),q.get('currency')) if isinstance(q.get('price'),(int,float)) else (c.get('price'),c.get('currency'))
            hh=HIST.get(c.get('id')) or {}
            rows.append({'id':c.get('id'),'price':p,'km':c.get('km'),'opts':deal.options_count(c.get('note')),'rental':1 if hh.get('rental') else 0,
                         'ok':hh.get('clean') is True and not hh.get('claims'),
                         'group':(c.get('brand'),c.get('model'),c.get('fuel'),c.get('year'),re.sub(r'\s+',' ',str(c.get('trim') or '').strip().lower()),cur,bool(c.get('prices')))})
        DEAL.update(deal.rate(rows))
    except Exception as e:
        print('WARN: price comparison skipped:',e,file=sys.stderr); return
    byid={c.get('id'):c for c in inv.get('cars',[])}
    q={}; best=[]
    for cid,d in sorted(DEAL.items(),key=lambda x:(-x[1]['tier'],-x[1]['pct'],str(x[0]))):
        q.setdefault((d['tier'],byid[cid].get('brand'),byid[cid].get('model')),[]).append(cid)
    for tier in (2,1):
        g=[v for k,v in sorted(q.items(),key=lambda x:-DEAL[x[1][0]]['pct']) if k[0]==tier]; i=0; row=[]
        while any(i<len(v) for v in g):
            row+=[v[i] for v in g if i<len(v)]; i+=1
        best.append(row)
    if any(best): inv['best']=best
def _public_inventory(html):
    pat=r'(<script type="application/json" id="inventory">)(.*?)(</script>)'
    m=re.search(pat,html,re.S); inv=json.loads(m.group(2).replace('\\u003c','<'))
    P=inv.get('pricing') or {}; E=P.get('eg') or {}
    ALLST.update({str(c.get('id') or ''):c.get('status') for c in inv.get('cars',[])})   # every car in the dashboard, hidden ones too
    # cars added from the staff dashboard join the showroom (newest after the admin's own)
    have={c.get('id') for c in inv.get('cars',[])}
    top=max([c.get('added') or 0 for c in inv.get('cars',[])]+[0])
    for n,c in enumerate(sorted(STAFF,key=lambda c:c.get('addedAt') or '')):
        if c['id'] in have: continue
        c['added']=top+1+n; inv.setdefault('cars',[]).append(c)
    # drafts (e.g. cars pulled from Encar) stay in the admin copy only
    # ...except a car the daily check found sold: it is hidden there (draft) the moment it sells, and it keeps a
    # "sold" page here for SOLD_KEEP days, but only if it was on the site before (its cover photo is here already)
    _cd0=os.path.join(repo,'assets','cars')
    def _sold_shown(c):
        e=c.get('encar') if isinstance(c.get('encar'),dict) else (c.get('kcar') if isinstance(c.get('kcar'),dict) else {})
        ph=(c.get('photos') or [{}])[0]
        return (c.get('status')=='sold' and bool(e.get('goneAt')) and e.get('wasPublic') is not False and isinstance(ph,dict) and bool(ph.get('id'))
                and any(os.path.exists(os.path.join(_cd0,str(ph['id'])+x)) for x in ('.webp','.jpg')))
    inv['cars']=[c for c in inv.get('cars',[]) if not c.get('draft') or _sold_shown(c)]
    # a car with no photo at all would show as an empty grey card: it waits in the admin copy until it has one
    _bare=[c.get('id') for c in inv['cars'] if not [p for p in (c.get('photos') or []) if isinstance(p,dict) and p.get('id')]]
    if _bare:
        print('WARN: not published, no photos yet:',', '.join(map(str,_bare)),file=sys.stderr)
        inv['cars']=[c for c in inv['cars'] if c.get('id') not in _bare]
    # A big batch of new cars goes up in parts. Photos are copied from the admin copy one at a time, so one run takes on
    # at most NEW_PHOTOS_MAX photos the site does not hold yet (cars added first go first); the other new cars wait in
    # the admin copy for the next run instead of holding the whole update back. The second build of the same run (after
    # the photos are copied) must not take on more: the note left by the first build says so for two hours.
    _cdir=os.path.join(repo,'assets','cars'); _note=os.path.join(_cdir,'.newbatch')
    _staffp=globals().get('STAFF_PHOTOS') or set()
    def _lack(c):
        return [x for ph in (c.get('photos') or []) if isinstance(ph,dict) for x in (ph.get('id'),ph.get('t'))
                if x and x not in _staffp and not os.path.exists(os.path.join(_cdir,str(x)+'.webp')) and not os.path.exists(os.path.join(_cdir,str(x)+'.jpg'))]
    try: _again=os.path.exists(_note) and time.time()-os.path.getmtime(_note)<7200
    except OSError: _again=False
    _left=0 if _again else int(os.environ.get('NEW_PHOTOS_MAX','2400')); _wait=[]; _took=0
    for c in sorted(inv['cars'],key=lambda c:(c.get('added') or 0)):
        n=len(_lack(c))
        if not n: continue
        if n<=_left or (not _again and not _took and not _wait): _left-=n; _took+=n
        else: _wait.append(c.get('id'))
    if _wait:
        print('WARN: %d new cars wait for the next run (their photos are not on the site yet)'%len(_wait),file=sys.stderr)
        _w=set(_wait); inv['cars']=[c for c in inv['cars'] if c.get('id') not in _w]
    if _took and not _again:
        try: open(_note,'w').write(str(_took))
        except OSError: pass
    # every published car goes public with its photos as they are: the owner (22 Dec 2026) wants no plate check here;
    # he blurs plates himself from the admin copy when he needs to
    # a car id must never carry its Encar listing number (it would show in the public URL and WhatsApp code)
    for c in inv['cars']:
        if re.match(r'^enc-?\d',str(c.get('id',''))):
            c['id']='c'+hashlib.sha256(str(c['id']).encode()).hexdigest()[:9]
            print('WARN: renamed an Encar-based car id for the public copy',file=sys.stderr)
    # A car whose price in Korea went down: publish what it used to cost HERE (was / wsa), worked out with the same
    # formula from the price before the change. Never the Korean price itself. Only a real drop (DROP_MIN of the
    # car's price or more) that happened in the last DROP_DAYS days counts, so the badge stays worth looking at.
    DROP_MIN=.03; DROP_DAYS=21
    # Two Saudi formulas (owner, 2026-12-29): a sedan uses the numbers in pricing.saSedan, every other body the main
    # ones. Same rule as saP() in the dashboard page.
    _SEDAN_KEYS=('shipKorea','shipSaudi','clearance','customsPct','vatPct','marginUsd','roundSar')
    def _saP(c):
        o=P.get('saSedan')
        if c.get('body')!='sedan' or not isinstance(o,dict): return P
        q=dict(P)
        for k in _SEDAN_KEYS:
            if o.get(k) not in (None,''): q[k]=o[k]
        return q
    def _sa_p(k,Q=None):
        Q=Q or P
        car=k/rate
        usd=car+_num(Q.get('shipKorea'))+car*_num(Q.get('customsPct'))/100+car*_num(Q.get('vatPct'))/100+_num(Q.get('shipSaudi'))+_num(Q.get('clearance'))+_num(Q.get('marginUsd'))
        r=_num(Q.get('roundSar'),1) or 1
        return _int(_r(usd*_num(P.get('sarPerUsd'),3.75)/r)*r)
    def _eg_p(k):
        car=k/rate
        usd=car+_num(E.get('shipping'))+_num(E.get('clearance'))+_num(E.get('commission'))
        r=_num(E.get('roundTo'),1) or 1; egp=_num(E.get('egpPerUsd'))
        return _int(_r(usd*egp/r)*r) if egp>0 else _int(_r(usd/r)*r)
    _today=_dt0.date.today(); _DROPS.clear()
    def _dropped(c,krw):
        e=c.get('encar') if isinstance(c.get('encar'),dict) else {}
        old=_num(e.get('prevKrw'))
        if not (krw and old and old>krw and (old-krw)/old>=DROP_MIN) or c.get('status')=='sold': return 0
        try: age=(_today-_dt0.date.fromisoformat(str(e.get('priceAt'))[:10])).days
        except ValueError: return 0
        return old if 0<=age<=DROP_DAYS else 0
    for c in inv.get('cars',[]):
        c.pop('was',None); c.pop('wsa',None)
        # what the car's own record says (first registration, accidents, insurance claims, rental use): kept for
        # the car page's history card. Only these four facts leave the private record, never where it was bought.
        _e=c.get('encar') if isinstance(c.get('encar'),dict) else (c.get('kcar') if isinstance(c.get('kcar'),dict) else None)
        if _e:
            HIST[c.get('id')]={'reg':str(_e.get('firstRegistration') or '')[:7],'clean':_e.get('clean'),'claims':_e.get('claims'),'rental':_e.get('wasRental')}
            if c.get('status')=='sold' and re.fullmatch(r'\d{4}-\d\d-\d\d',str(_e.get('goneAt') or '')[:10]): SOLD_DAY[c.get('id')]=str(_e['goneAt'])[:10]
        mode='both' if c.get('auto')=='both' else ('eg' if c.get('auto')=='eg' else ('sa' if c.get('auto') else ''))
        # Mercedes, BMW and Genesis ship to Saudi only: Riyadh formula, never an Egypt price
        if mode and _sa_only(c):
            mode='sa'
            if isinstance(c.get('prices'),dict): c['prices'].pop('eg',None)
        krw=_num(c.get('krw')); rate=_num(P.get('krwPerUsd')); Q=_saP(c)
        if mode=='both':
            # customer picks Egypt or Saudi on the page: publish both final prices, never the inputs
            c['prices']=None
            if krw and rate:
                car=krw/rate
                usd=car+_num(Q.get('shipKorea'))+car*_num(Q.get('customsPct'))/100+car*_num(Q.get('vatPct'))/100+_num(Q.get('shipSaudi'))+_num(Q.get('clearance'))+_num(Q.get('marginUsd'))
                r=_num(Q.get('roundSar'),1) or 1
                sa={'price':_int(_r(usd*_num(P.get('sarPerUsd'),3.75)/r)*r),'currency':'SAR','note':'شامل التوصيل للرياض'}
                usd=car+_num(E.get('shipping'))+_num(E.get('clearance'))+_num(E.get('commission'))
                r=_num(E.get('roundTo'),1) or 1; egp=_num(E.get('egpPerUsd'))
                eg={'price':_int(_r(usd*egp/r)*r),'currency':'EGP'} if egp>0 else {'price':_int(_r(usd/r)*r),'currency':'USD'}
                eg['note']=E.get('note') or ''
                c['prices']={'eg':eg,'sa':sa}; c['price']=eg['price']; c['currency']=eg['currency']
                _o=_dropped(c,krw)
                if _o:
                    if _eg_p(krw)==eg['price'] and _eg_p(_o)>eg['price']: c['was']=_eg_p(_o)
                    if _sa_p(krw,Q)==sa['price'] and _sa_p(_o,Q)>sa['price']: c['wsa']=_sa_p(_o,Q)
            else:
                c.pop('prices',None); c['price']=None
        elif mode and krw and rate:
            car=krw/rate
            if mode=='sa':
                usd=car+_num(Q.get('shipKorea'))+car*_num(Q.get('customsPct'))/100+car*_num(Q.get('vatPct'))/100+_num(Q.get('shipSaudi'))+_num(Q.get('clearance'))+_num(Q.get('marginUsd'))
                r=_num(Q.get('roundSar'),1) or 1
                c['price']=_int(_r(usd*_num(P.get('sarPerUsd'),3.75)/r)*r); c['currency']='SAR'; c['priceNote']='شامل التوصيل للرياض'
                _o=_dropped(c,krw)
                if _o and _sa_p(krw,Q)==c['price'] and _sa_p(_o,Q)>c['price']: c['was']=_sa_p(_o,Q)
            else:
                usd=car+_num(E.get('shipping'))+_num(E.get('clearance'))+_num(E.get('commission'))
                r=_num(E.get('roundTo'),1) or 1; egp=_num(E.get('egpPerUsd'))
                if egp>0: c['price']=_int(_r(usd*egp/r)*r); c['currency']='EGP'
                else: c['price']=_int(_r(usd/r)*r); c['currency']='USD'
                if E.get('note'): c['priceNote']=E['note']
                _o=_dropped(c,krw)
                if _o and _eg_p(krw)==c['price'] and _eg_p(_o)>c['price']: c['was']=_eg_p(_o)
        elif mode:
            c['price']=None
        if c.get('was') or c.get('wsa'):
            # for the price-drop e-mails (tools/price_mail.py): the car, its public prices now and before. Key = car + new price,
            # so one drop is mailed once however many builds repeat it
            _pp=c.get('prices') or {}
            _DROPS.append({'id':c['id'],'title':' '.join(str(x) for x in (c.get('brand'),c.get('model'),c.get('year')) if x),'at':str(((c.get('encar') or {}) if isinstance(c.get('encar'),dict) else {}).get('priceAt') or '')[:10],
                'eg':[_pp['eg']['price'],_pp['eg'].get('currency'),c.get('was')] if 'eg' in _pp and c.get('was') else ([c.get('price'),c.get('currency'),c.get('was')] if not _pp and c.get('was') and c.get('currency')!='SAR' else None),
                'sa':[_pp['sa']['price'],'SAR',c.get('wsa')] if 'sa' in _pp and c.get('wsa') else ([c.get('price'),'SAR',c.get('was')] if not _pp and c.get('was') and c.get('currency')=='SAR' else None)})
        for k in ('krw','auto','encar','kcar','draft'): c.pop(k,None)
        # where a car is bought stays private: neither site is named in the public notes or inspection line
        for k in ('note','inspection'):
            if isinstance(c.get(k),str):
                v=re.sub(r'\s*\((?:فحص\s*)?(?:Encar|K\s?Car)\)',lambda m:' (فحص كوريا)' if 'فحص' in m.group(0) else '',c[k],flags=re.I)
                v=re.sub(r'فحص\s+(?:Encar|K\s?Car)','الفحص في كوريا',v,flags=re.I)
                c[k]=re.sub(r'(?i)\b(?:encar|k\s?car)\b','كوريا',v)
    _norm_values(inv.get('cars',[]))  # after the prices: the market rules above read the raw values
    inv['pricing']={}
    # anything the dashboard keeps beside the cars (customer requests, for one) stays in the dashboard: only the
    # parts the public page reads are published
    for _k in [k for k in inv if k not in ('cars','pricing','reviews','orders','settings')]: inv.pop(_k,None)
    _sold_split(inv)
    _rate_deals(inv)
    # Encar import requests are admin-only (they reveal where a car is bought)
    if isinstance(inv.get('settings'),dict):
        for _k in [k for k in inv['settings'] if re.match(r'(?i)enc',k)]: inv['settings'].pop(_k,None)
    # order tracking: publish only a SHA-256 of each order code (never the code or the customer's name)
    _o=[]
    for o in inv.get('orders') or []:
        code=re.sub(r'[^A-Z0-9]','',str(o.get('code') or '').upper())
        if len(code)<6: continue
        _o.append({'h':hashlib.sha256(code.encode()).hexdigest(),'car':o.get('car') or '','country':o.get('country') or 'eg','stage':o.get('stage') or 0,'dates':o.get('dates') or {},'eta':o.get('eta') or '','note':o.get('note') or ''})
    inv['orders']=_o
    js=json.dumps(inv,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    return re.sub(pat,lambda mm:mm.group(1)+js+mm.group(3),html,count=1,flags=re.S)

# --- public-copy fixes (safe to run more than once; each warns if its target text changed)
_FIX=[
 # opening/closing a car rewrote the address to "/car/<id>/" and "/", dropping ?utm_… / ?source=app (ad attribution lost)
 ('history.replaceState(null,"","/")}catch(e){}}});','history.replaceState(null,"","/"+location.search)}catch(e){}}});'),
 ('if(fromHash)history.replaceState(null,"","/");','if(fromHash)history.replaceState(null,"","/"+location.search);'),
 ('history.pushState({car:c.id},"","/car/"+c.id+"/")}','history.pushState({car:c.id},"","/car/"+c.id+"/"+location.search)}'),
 # flag emoji show as the letters "EG" / "SA" on Windows (Chrome/Edge), so use words only
 ('MARKETS={eg:{label:"مصر",flag:"🇪🇬"},sa:{label:"السعودية",flag:"🇸🇦"}}','MARKETS={eg:{label:"مصر",flag:""},sa:{label:"السعودية",flag:""}}'),
 ('MARKETS[k].flag+" "+MARKETS[k].label','MARKETS[k].label'),
 # card photos were the small thumbnail (≤480px) stretched across a phone screen: let phones pick the full photo
 ('if(p)return h("img",{src:thumbUrl(p),alt:title(c),loading:"lazy"});',
  'if(p)return h("img",{src:thumbUrl(p),srcset:thumbUrl(p)!==photoUrl(p)?thumbUrl(p)+" 480w, "+photoUrl(p).replace(/\\.jpg$/,"-m.jpg")+" 900w":null,sizes:"(max-width:640px) 100vw, 360px",alt:title(c),loading:"lazy"});'),
 # Korea cars showed no price at all on the card until a country was picked: say so on the photo
 ('const e=effPrice(c);\n  if(e.pick)return null;',
  'const e=effPrice(c);\n  if(e.pick)return h("div",{class:"ph-price ask"},"اختار البلد فوق عشان يظهر السعر");'),
 # search: more Arabic spellings, words typed without the space ("لاندروفر"), and each car's text is built once
 ('const AR_NAMES={kia:"كيا",','const AR_NAMES={"land rover":"لاند روفر لاندروفر","range rover":"رينج روفر رنج",kgm:"سانج يونج سانغ يونغ ssangyong kg mobility كي جي",actyon:"اكتيون",avante:"افانتي النترا elantra",ford:"فورد",explorer:"اكسبلورر",jeep:"جيب",wrangler:"رانجلر",cherokee:"شيروكي",cadillac:"كاديلاك",escalade:"اسكاليد",lamborghini:"لامبورجيني لامبورغيني",urus:"اوروس",revuelto:"ريفويلتو","rolls-royce":"رولز رويس",ghost:"جوست",g70:"جي 70",g90:"جي 90","g-class":"جي كلاس جيكلاس","a-class":"ايه كلاس","c-class":"سي كلاس","e-class":"اي كلاس","s-class":"اس كلاس","gla-class":"جي ال ايه","glb-class":"جي ال بي","glc-class":"جي ال سي","cle-class":"سي ال اي","4-series":"الفئة الرابعة","5-series":"الفئة الخامسة","7-series":"الفئة السابعة",kia:"كيا",'),
 ('grandeur:"جراندير",palisade','grandeur:"جرانديور جراندير جراندور غرانديور",palisade'),
 ('grandeur:"جراندير",azera:"أزيرا"','grandeur:"جرانديور",azera:"أزيرا"'),
 ('function hayOf(c){\n','const _hay=new WeakMap();\nfunction hayOf(c){\n  if(_hay.has(c))return _hay.get(c);\n'),
 ('  return norm([c.brand,c.model,c.trim,c.year,c.color,c.interior,c.id,FUEL[c.fuel],BODY[c.body],DRIVE[c.drive],(BRANCHES[c.branch]||{}).name,ar&&ar[1],extra.join(" "),c.status&&STATUS[c.status]].join(" "));',
  '  const sq=[c.brand,c.model,ar&&ar[1],...extra].map(x=>norm(x).replace(/\\s+/g,"")).join(" ");\n  const out=norm([c.brand,c.model,c.trim,c.year,c.color,c.interior,c.id,FUEL[c.fuel],BODY[c.body],DRIVE[c.drive],(BRANCHES[c.branch]||{}).name,ar&&ar[1],extra.join(" "),c.status&&STATUS[c.status]].join(" "))+" "+sq;\n  _hay.set(c,out);return out;'),
 # nothing for the chosen country but the other one has it (e.g. G63 ships to Saudi only): say so, one tap to see them
 ('"لسه مفيش عربيات معروضة. تابعنا أو كلمنا على واتساب.")]));','"لسه مفيش عربيات معروضة. تابعنا أو كلمنا على واتساب.",otherMarket())]));'),
 ('const _hay=new WeakMap();','const otherMarket=()=>{if(!market||favView)return null;const o=market==="eg"?"sa":"eg",n=state.cars.filter(c=>passes(c,"mk")&&availIn(c,o)).length;if(!n)return null;const b=h("button",{type:"button",class:"btn btn-accent"},"اعرض "+n+" عربية متاحة "+(o==="sa"?"للسعودية":"لمصر"));b.addEventListener("click",()=>{market=o;F.p1=F.p2=null;apply()});return h("div",{style:"margin-top:14px"},b)};\nconst _hay=new WeakMap();'),
]
def _public_fixes(html):
    for a,b in _FIX:
        if b in html: continue
        if a in html: html=html.replace(a,b)
        else: print("WARN: fix target not found:",a[:60],file=sys.stderr)
    return html
s=_public_inventory(s)
s=_public_fixes(s)
# admin-only Encar import code (it calls the owner's Apify connector) has no use for visitors: leave it out
def _drop_encar_code(html):
    a=html.find('/* ---- Encar import:')
    b=html.find('function encarSettings(){')
    if a<0 or b<a:
        print('WARN: Encar code block not found',file=sys.stderr); return html
    i=html.find('{',b); d=0; end=-1
    for k in range(i,len(html)):
        ch=html[k]
        if ch=='{': d+=1
        elif ch=='}':
            d-=1
            if d==0: end=k+1; break
    if end<0: return html
    html=html[:a]+'function encarSettings(){return ""}'+html[end:]
    for x,y in (('"مسودات Encar"','"مسودات"'),('"Encar ↗"','"المصدر ↗"'),('"K Car ↗"','"المصدر ↗"'),('"افتح الإعلان على K Car وشوف لسه موجود ولا لا (ببلاش)"','""'),('"افتح الإعلان على Encar وشوف لسه موجود ولا لا (ببلاش)"','""')):
        html=html.replace(x,y)
    return html
s=_drop_encar_code(s)
s=s.replace('<span>أنت تشاهد المعرض كمدير — التعديلات تظهر للعملاء بعد الحفظ.</span>','<span></span>',1)
s=re.sub(r'<a class="btn btn-line btn-sm" href="https://dash\.cloudflare\.com/[^"]*"[^>]*>.*?</a>','',s,flags=re.S)
KNOWN={"f12fd7cb2e7041627339683dc8e6eb93":"assets/logo.png","c609bd84c88433314a1323d4fdd3fff5":"assets/logo-t.webp","cdb8170f55023d47599e147bc23f4ff5":"assets/hero-bmw.webp",
"0e99f9110f08e3ba07e3c220ecff476e":"assets/hero-kia.webp","4da07f430d881867717866663b27b1dd":"assets/hero-hyundai.webp","6dc41e5ecf90127c52759db6d298104d":"assets/hero-amg.webp"}
# responsive hero photos + smaller logo (admin copy, 2026-11-30)
KNOWN.update({"223e9b07adc369fdd4c261c7d5303146":"assets/hero-bmw-800.webp","d83652dc4221b36259bb78f8c1507a7f":"assets/hero-bmw.webp",
"09fbf9c20c4ad26db78924c5ffb222a4":"assets/hero-kia-800.webp","63515273994a48ea8ddfff55b1e2714f":"assets/hero-kia.webp",
"d8803f8a8315c5f0c3614d00df3774ca":"assets/hero-hyundai-800.webp","134fcdf6af19130b25974a1cccdc2674":"assets/hero-hyundai.webp",
"4ddbc6793f865b91115a278a5691ceb7":"assets/hero-amg-800.webp","611754baf96947db2a44dfe06a4a7a50":"assets/hero-amg.webp",
"ca29351a49b8781e109d0012a1269ff0":"assets/logo-t.webp"})
for k,v in KNOWN.items(): s=s.replace('/_blob/'+k,v)
# the hero preload is put in <head> below; drop the copy that sits in the page markup
_HPRE=re.search(r'<link rel="preload" as="image" href="assets/hero-bmw[^"]*"[^>]*>',s)
_hpre=_HPRE.group(0) if _HPRE else '<link rel="preload" as="image" href="assets/hero-bmw.webp" fetchpriority="high">'
if _HPRE: s=s.replace(_hpre,'')

# --- speed: load the first hero photo first, open font connections early, move the font CSS into <head>
_FONT=re.search(r'<link rel="stylesheet" href="https://fonts\.googleapis\.com/[^"]+">',s)
_fontlink=_FONT.group(0) if _FONT else ''
if _FONT: s=s.replace(_fontlink,'',1)
s=s.replace('<img src="assets/hero-bmw.webp" alt=""','<img src="assets/hero-bmw.webp" alt="" fetchpriority="high"',1)
# the admin copy has its own loader that fetches every hero slide at once; the staggered loader below replaces it
_ART_HERO='window.addEventListener("load",()=>{if(matchMedia("(prefers-reduced-motion: reduce)").matches)return;setTimeout(()=>document.querySelectorAll(".hero-slides img[data-src]").forEach(i=>{i.srcset=i.dataset.srcset;i.src=i.dataset.src}),1500)});'
if _ART_HERO in s: s=s.replace(_ART_HERO,'',1)
# the other hero slides appear only after 6s+, so fetch them after the page has finished loading
for _h in ('kia','hyundai','amg'):
    s=s.replace(f'<img src="assets/hero-{_h}.webp" alt="" loading="lazy"',f'<img data-src="assets/hero-{_h}.webp" alt=""',1)
# font CSS no longer blocks the first paint: text shows at once in the system font, then swaps
if _fontlink:
    _u=re.search(r'href="([^"]+)"',_fontlink).group(1)
    _fontlink=(f'<link rel="preload" as="style" href="{_u}"><link rel="stylesheet" href="{_u}" media="print" onload="this.media=\'all\'">'
               f'<noscript>{_fontlink}</noscript>')
s=s.replace('const photoUrl=p=>p&&p.id?"/_blob/"+encodeURIComponent(p.id):"";','const photoUrl=p=>p&&p.id?"assets/cars/"+encodeURIComponent(p.id)+".jpg":"";')
s=s.replace('const thumbUrl=p=>p&&(p.t||p.id)?"/_blob/"+encodeURIComponent(p.t||p.id):"";','const thumbUrl=p=>p&&(p.t||p.id)?"assets/cars/"+encodeURIComponent(p.t||p.id)+".jpg":"";')
assert '/_blob/' not in s.split('<script id="main">')[0], 'unmapped blob in markup'
desc='معرض أفندينا موتورز: سيارات كورية مفحوصة متاحة في مصر والسعودية — كيا، هيونداي، جينيسيس وغيرها. تواصل على واتساب.'
head=('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
 '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
 f'<meta name="description" content="{desc}"><meta property="og:title" content="أفندينا موتورز — معرض السيارات">'
 f'<meta property="og:description" content="{desc}"><meta property="og:image" content="https://afandinacars.com/assets/og-cover.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:type" content="website"><meta property="og:url" content="https://afandinacars.com/"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="https://afandinacars.com/assets/og-cover.jpg"><meta name="theme-color" content="#002838"><link rel="apple-touch-icon" href="assets/apple-touch-icon.png"><link rel="manifest" href="manifest.webmanifest"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="أفندينا">'
 '<base href="/"><title>أفندينا موتورز | سيارات كورية مفحوصة في مصر والسعودية</title>'
 '<link rel="canonical" href="https://afandinacars.com/">'
 '<meta name="google-site-verification" content="xJOs4wAqrjDSPvfuxRlrdN_bTEex_lm_G-FJCN1y9n0"><meta name="google-site-verification" content="nUfveMpW1XCtvaza4jiRvvQbSfW8YXLcH7AOXUxS6VM">'
 '<link rel="icon" href="assets/logo.png">'
 '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
 +_hpre+'<link rel="preload" as="image" href="assets/logo-t.webp">'
 +_fontlink+
 '<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px/1.5 system-ui,-apple-system,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style>'
 '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}\'></script>'
 '</head><body>')
# --- count WhatsApp taps per car: each tap is recorded by Cloudflare Web Analytics as a visit to
# /go/wa/<car-id>/<eg|sa>/ (or /go/wa/general/...), then the address goes back to what it was.
_WA_TRACK=r"""<script>
/* hero slides: each one is fetched ~2.5s before its turn (slides change every 6s), not all at once */
addEventListener("load",function(){if(matchMedia("(prefers-reduced-motion: reduce)").matches)return;document.querySelectorAll(".hero-slides img[data-src]").forEach(function(i,n){setTimeout(function(){var ss=i.getAttribute("data-srcset");if(ss)i.srcset=ss;i.src=i.getAttribute("data-src")},Math.max(0,(n+1)*6000-2500-performance.now()))})});
(function(){var pending=null;
function restore(){if(!pending)return;var p=pending;pending=null;
 /* step back over the /go/wa/ entry instead of replacing it, so Back is not left with a duplicate entry */
 if(location.pathname.indexOf("/go/wa/")===0){try{history.back()}catch(_){history.replaceState(p.st,"",p.back)}}}
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[href^="https://wa.me/"]');if(!a)return;
try{var href=decodeURIComponent(a.getAttribute("href")),m=href.match(/كود: ([A-Za-z0-9-]+)/),cc=/wa\.me\/966/.test(href)?"sa":"eg";
pending={back:location.pathname+location.search+location.hash,st:history.state};
history.pushState(history.state,"","/go/wa/"+(m?m[1]:"general")+"/"+cc+"/");
setTimeout(restore,1500)}catch(_){}},true);
/* timers are frozen while the customer is in WhatsApp: restore as soon as the page is visible again */
document.addEventListener("visibilitychange",function(){if(document.visibilityState==="visible")restore()});
window.addEventListener("pageshow",function(){if(location.pathname.indexOf("/go/wa/")===0){if(pending)restore();else history.replaceState(null,"","/"+location.search)}});
})();
</script>"""
# --- Meta Pixel (only when the owner saved a Pixel ID in the admin): PageView, ViewContent per car, Contact per WhatsApp tap
_px=''
try:
    _pid=re.sub(r'\D','',str((json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>',s,re.S).group(1).replace('\\u003c','<')).get('settings') or {}).get('metaPixel') or ''))
except Exception: _pid=''
if 10<=len(_pid)<=20:
    _px=("<script>!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};"
         "if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];"
         "s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');"
         "fbq('init','"+_pid+"');fbq('track','PageView');"
         "(function(){var P=history.pushState,last='';history.pushState=function(st,t,u){var r=P.apply(this,arguments);try{var p=String(u||'');"
         "var m=p.match(/^\\/car\\/([A-Za-z0-9-]+)\\//);if(m&&m[1]!==last){last=m[1];fbq('track','ViewContent',{content_ids:[m[1]],content_type:'vehicle'})}"
         "var w=p.match(/^\\/go\\/wa\\/([A-Za-z0-9-]+)\\/(eg|sa)\\//);if(w)fbq('track','Contact',{content_name:w[1],country:w[2]})}catch(_){}return r}})();</script>"
         '<noscript><img height="1" width="1" style="display:none" alt="" src="https://www.facebook.com/tr?id='+_pid+'&ev=PageView&noscript=1"></noscript>')
    head=head.replace('</head>',_px+'</head>',1)
# --- car cards a little shorter (owner picked this from three options, 2026-12-31): the photo is 4:3 instead of
# square, so the whole car shows, a phone shows a car and a half and a laptop two full rows; tighter text on phones.
# The placeholder heights in tools/speedup.py (id="cv") follow these sizes.
# --- the car's window on a phone (owner, 2027-01-01): photos, then the price and the table of facts, then the long
# description (it used to sit between the photos and the table, pushing the price two screens down). The photo
# column is opened up (display:contents) so its parts can be put in that order; a laptop keeps its two columns.
# --- mobile polish: bigger tap targets, tab title = open car. The floating WhatsApp button is off (owner, 2026-12-31):
# it is hidden, not cut out, because the page's own script fills it in and would stop at a missing element
# (its CSS goes in <head>: at the end of <body> the bigger buttons arrived after first paint and pushed the page down on phones)
_POLISH_CSS="""<style id="polish">
@media (pointer:coarse){.tn-links a,.top-links .btn,.mk-switch button,.qchip{min-height:44px;display:inline-flex;align-items:center}}
#fab{display:none!important}
#grid .ph{aspect-ratio:4/3}
#grid .ph img{object-position:50% 60%}
@media (max-width:640px){#grid .card-body{padding:10px 14px 14px;gap:6px}}
@media (max-width:760px){#dBody .detail-grid{display:flex;flex-direction:column;gap:0}#dBody .detail-grid>.gallery{display:contents}
#dBody .detail-grid>.gallery>*{order:5}#dBody .detail-grid>.gallery>.main{order:1}#dBody .detail-grid>.gallery>.thumbs{order:2}
#dBody .detail-grid>div:not(.gallery){order:3;margin-top:14px}#dBody .detail-grid>.gallery>.note{order:4;margin-top:16px}}
</style>"""
head=head.replace('</head>',_POLISH_CSS+'</head>',1)
_POLISH=r"""<script>
(function(){
var d=document.getElementById("detail"),t=document.getElementById("dTitle"),base=document.title;
if(d&&t&&window.MutationObserver)new MutationObserver(function(){document.title=d.open&&t.textContent.trim()?t.textContent.trim()+" | أفندينا موتورز":base}).observe(d,{attributes:true,attributeFilter:["open"]});
/* Egypt / Saudi inside a car's window (owner, 2027-01-01): the page draws the window again for the other price and
   goes back to its top, away from the switch that was just pressed. The switch's place on the screen is noted before
   the press is handled and given back after it, so the new price shows right where the finger is. */
var y0=null,s0=0;
if(d){document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("#detail .d-mk button");s0=d.scrollTop;y0=b&&b.getAttribute("aria-pressed")!=="true"?b.closest(".d-mk").getBoundingClientRect().top:null},true);
document.addEventListener("click",function(){if(y0===null)return;var y=y0;y0=null;if(!d.open)return;
/* a window that was at its very top stays there while the switch is still in view (a laptop, mostly) */
function put(){var m=d.querySelector(".d-mk");if(!m)return;var r=m.getBoundingClientRect();if(s0<2&&d.scrollTop<2&&r.bottom<=innerHeight-90)return;d.scrollTo({top:d.scrollTop+r.top-y,behavior:"instant"})}
put();requestAnimationFrame(put);var nb=d.querySelector('.d-mk button[aria-pressed="true"]');if(nb)try{nb.focus({preventScroll:true})}catch(x){}})}
})();
</script>"""
out=head+s+_WA_TRACK+_POLISH+'</body></html>'
# page markup goes straight into #app (not a <template> cloned by JS) so the first paint doesn't wait for the script
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from prerender import prerender
out=prerender(out)
os.makedirs(os.path.join(repo,'assets','cars'),exist_ok=True)
open(os.path.join(repo,'index.html'),'w',encoding='utf-8').write(out)
open(os.path.join(repo,'.nojekyll'),'w').write('')
# GitHub Pages serves /404.html for unknown paths, e.g. a reload while the address is still /go/wa/<car>/…
open(os.path.join(repo,'404.html'),'w',encoding='utf-8').write('''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="robots" content="noindex"><meta name="theme-color" content="#002838"><title>الصفحة مش موجودة | أفندينا موتورز</title>
<script>var m=location.pathname.match(/^\\/go\\/wa\\/([A-Za-z0-9-]+)\\//);if(m)location.replace("/"+(m[1]!=="general"?"#car-"+m[1]:""))</script>
<style>body{margin:0;min-height:100vh;display:grid;place-content:center;gap:18px;padding:24px;text-align:center;background:#002838;color:#fff;font:17px/1.8 Tahoma,Arial,sans-serif}img{width:150px;height:auto;margin:auto}h1{font-size:1.45rem;margin:0}p{margin:0;color:#c9d6dc}a{color:#fff}.b{display:flex;flex-wrap:wrap;gap:10px;justify-content:center}.b a{padding:11px 20px;border-radius:10px;border:1px solid #5d7d8a;text-decoration:none}.b a.m{background:#fff;color:#002838;font-weight:700}</style></head>
<body><h1 id="t">الصفحة دي مش موجودة</h1><p id="p">ممكن اللينك قديم. كل العربيات المتاحة دلوقتي على المعرض.</p>
<div class="b"><a class="m" href="/#cars">شوف العربيات المتاحة</a><a href="/#request">اطلب عربيتك</a></div>
<div class="b"><a href="https://wa.me/201113298457">واتساب مصر</a><a href="https://wa.me/966569634665">واتساب السعودية</a></div>
<script>if(/^\\/car\\//.test(location.pathname)){document.getElementById("t").textContent="العربية دي مبقتش معروضة";document.getElementById("p").textContent="غالباً اتباعت. شوف المتاح دلوقتي، أو ابعتلنا المواصفات ونجيبلك زيها من كوريا."}</script></body></html>''')
# ---- per-car share pages, sitemap, structured data ----
import html as _h, shutil as _sh, datetime as _dt
SITE="https://afandinacars.com/"
_inv=json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>',out,re.S).group(1).replace('\\u003c','<'))
# brand names as Encar spells them -> the name people search for (the URL slug stays the same)
BRAND_FIX={"KGM":"KG Mobility SsangYong","KG_Mobility_Ssangyong":"KG Mobility SsangYong","KG_Mobility":"KG Mobility","Ssangyong":"SsangYong","Mercedes Benz":"Mercedes-Benz","Landrover":"Land Rover"}
import more as _more
import carpage as _cp
import advisor as _advisor
# a sold car gets a page only if its photos are already on the site (one sold before it was ever published has none)
_SOLD=[c for c in SOLD if c.get('id') and (c.get('photos') or [{}])[0].get('id') and any(os.path.exists(os.path.join(repo,'assets','cars',str(c['photos'][0]['id'])+e)) for e in ('.webp','.jpg'))]
for _c in _inv.get('cars',[])+_SOLD:
    if _c.get('brand') in BRAND_FIX: _c['brand']=BRAND_FIX[_c['brand']]
FUEL={"petrol":"بنزين","diesel":"ديزل","hybrid":"هايبرد","ev":"كهرباء","lpg":"غاز"}
BR={"eg-10r":"العاشر من رمضان — مصر","eg-nasr":"مدينة نصر — مصر","sa-ryd":"الرياض — السعودية","kr":"في كوريا — جاهزة للشحن"}
AR_BRAND={"Kia":"كيا","Hyundai":"هيونداي","Genesis":"جينيسيس","Mercedes-Benz":"مرسيدس","BMW":"بي إم دبليو","Lexus":"لكزس","Toyota":"تويوتا","Land Rover":"لاند روفر","Ford":"فورد","KG Mobility":"كي جي موبيليتي","SsangYong":"سانج يونج","Renault Korea":"رينو كوريا","Chevrolet":"شيفروليه","KG Mobility SsangYong":"كي جي موبيليتي سانج يونج","Cadillac":"كاديلاك","Jeep":"جيب","Lamborghini":"لامبورغيني","Rolls-Royce":"رولز رويس","Porsche":"بورش","Audi":"أودي","Volkswagen":"فولكس فاجن","Volvo":"فولفو","Mini":"ميني","Bentley":"بنتلي","Ferrari":"فيراري","Maserati":"مازيراتي","Tesla":"تسلا","Nissan":"نيسان","Honda":"هوندا","MINI":"ميني","Lincoln":"لينكولن","Peugeot":"بيجو"}
AR_MODEL={"Sorento":"سورينتو","Sportage":"سبورتاج","Carnival":"كرنفال","Tucson":"توسان","Santa Fe":"سانتافي","Palisade":"باليسيد","K5":"K5","K8":"K8","Seltos":"سيلتوس","Elantra":"إلنترا","Sonata":"سوناتا","Grandeur":"جرانديور","Staria":"ستاريا","EV9":"EV9","EV6":"EV6","Ioniq 5":"أيونيك 5","GV70":"GV70","GV80":"GV80","G80":"G80","Mohave":"موهافي","Niro":"نيرو","Avante":"أفانتي","Azera":"أزيرا","Ray":"راي","C-Class":"سي كلاس","E-Class":"إي كلاس","S-Class":"إس كلاس","GLC-Class":"جي إل سي","GLE-Class":"جي إل إي","G-Class":"جي كلاس","5-Series":"الفئة الخامسة","3-Series":"الفئة الثالثة","7-Series":"الفئة السابعة","X3":"X3","X4":"X4","X5":"X5","X6":"X6","Torres":"توريس","Actyon":"أكتيون","Escalade":"إسكاليد","Wrangler":"رانجلر","Cherokee":"شيروكي","Grand Cherokee":"جراند شيروكي","Urus":"أوروس","Ghost":"جوست","Cullinan":"كولينان","Range Rover Sport":"رينج روفر سبورت","Range Rover":"رينج روفر","Range Rover Velar":"رينج روفر فيلار","Defender":"ديفندر","A-Class":"إيه كلاس","CLE-Class":"سي إل إي","GLA-Class":"جي إل إيه","GLB-Class":"جي إل بي","GLS-Class":"جي إل إس","CLA-Class":"سي إل إيه","4-Series":"الفئة الرابعة","X7":"X7","G90":"G90","GV60":"GV60","Casper":"كاسبر","Kona":"كونا","Venue":"فينيو","Morning":"مورنينج","K3":"K3","K9":"K9","Sonet":"سونيت","Tivoli":"تيفولي","Korando":"كوراندو","Rexton":"ريكستون","Explorer":"إكسبلورر","Range Rover Evoque":"رينج روفر إيفوك","Revuelto":"ريفويلتو","G70":"G70","ES":"ES","M3":"M3","M4":"M4","M5":"M5","M8":"M8","Musso":"موسو","Rexton Sports":"ريكستون سبورتس","Grand Koleos":"جراند كوليوس","Arkana":"أركانا","QM6":"QM6","XM3":"XM3","SM6":"SM6","Nexo":"نيكسو","Ioniq 6":"أيونيك 6","Ioniq 9":"أيونيك 9","Stinger":"ستينجر","EV3":"EV3","Trailblazer":"تريل بليزر","Trax":"تراكس","Spark":"سبارك","Malibu":"ماليبو","Starex":"ستاريكس","Porter":"بورتر","Bongo":"بونجو","Tasman":"تاسمان","Soul":"سول"}
# Avante is the Korean name of the Elantra. Search data of 2027-01-01: people type "هيونداي افانتي", so that name follows the make
AR_MODEL["Avante"]="أفانتي (إلنترا)"
AR_MODEL.update({"Ioniq5":"أيونيك 5","Ioniq6":"أيونيك 6","Ioniq9":"أيونيك 9","CLS-Class":"سي إل إس","Gran Turismo":"جران توريزمو","Mustang":"موستانج","Cooper Convertible":"كوبر كابريوليه"})
AR_BRAND["Renault-KoreaSamsung"]="رينو سامسونج"
# model names typed by hand in another case ("TUCSON") -> the spelling the Arabic names use ("Tucson")
_MK={k.upper():k for k in AR_MODEL}
for _c in _inv.get('cars',[])+_SOLD:
    _m=str(_c.get('model') or '')
    if _m and _m not in AR_MODEL and _m.upper() in _MK: _c['model']=_MK[_m.upper()]
def _slug(t): return re.sub(r'-+','-',re.sub(r'[^a-z0-9]+','-',str(t or '').lower())).strip('-')
def _markets(c):
    """which country pages a car belongs on: Saudi, Egypt or both"""
    pr=c.get('prices') or {}
    if _sa_only(c): return {'sa'}
    if pr.get('eg') and pr.get('sa'): return {'eg','sa'}
    b=str(c.get('branch',''))
    if b.startswith('sa') or c.get('currency')=='SAR': return {'sa'}
    if b.startswith('eg') or c.get('currency')=='EGP': return {'eg'}
    return {'eg','sa'}
_cards=[]
_adv=[]   # the car adviser's list (tools/advisor.py)
DRIVE={"fwd":"دفع أمامي","rwd":"دفع خلفي","awd":"دفع رباعي","4wd":"دفع رباعي"}
import urllib.parse as _up
CUR={"EGP":"ج.م","SAR":"ر.س","USD":"$","KRW":"₩"}
# ---- titles (search data of 2026-12-29: car pages sat at position 8-10 for "سعر <model> <year> في مصر" with no
# clicks, and every title was longer than Google shows). A title now leads with the words people type and the
# price; the site name is added only when there is room for it (Google shows the site name on its own line).
def _tl(t): return t+" | أفندينا موتورز" if len(t)<=48 else t
def _kshort(p,cur):
    """a price short enough for a title, rounded so that a small move in the exchange rate does not change it"""
    if cur=='SAR': return f"{round(p/1000):,} ألف ريال" if p>=10000 else f"{int(p):,} ريال"
    if cur=='USD': return (f"{p/1000:.1f}".rstrip('0').rstrip('.')+" ألف دولار") if p>=10000 else f"{int(p):,} دولار"
    if cur=='EGP': return (f"{p/1e6:.2f}".rstrip('0').rstrip('.')+" مليون جنيه") if p>=1e6 else f"{round(p/1000):,} ألف جنيه"
    return f"{int(p):,} {CUR.get(cur,cur)}"
# other names the same car is searched by (true of the model, not a claim about any one car)
ALSO={"Grandeur":"هيونداي جرانديور هي نفسها هيونداي أزيرا (Azera) المعروفة في الخليج.",
      "K5":"كيا K5 هي الاسم الجديد لكيا أوبتيما (Optima).",
      "K8":"كيا K8 هي بديلة كيا كادينزا (Cadenza / K7).",
      "Avante":"أفانتي هو الاسم الكوري لهيونداي إلنترا (Elantra)."}
for _m in ("G70","G80","G90","GV60","GV70","GV80"): ALSO[_m]="جينيسيس (Genesis) تُكتب أيضاً جنسس أو جينسس."
for _m in ("Range Rover","Range Rover Sport","Range Rover Velar","Range Rover Evoque"): ALSO[_m]="رينج روفر تُكتب أيضاً رنج روفر."
# the words Saudi searchers type (Search Console, 2 Jan 2027): "اي كلاس", "سي كلاس", "بي ام 7", "ام دبليو", "جي ال سي"
ALSO.update({"E-Class":"مرسيدس إي كلاس (اي كلاس، E-Class) ومنها E200 وE300.","C-Class":"مرسيدس سي كلاس (C-Class) ومنها C200 وC300.","S-Class":"مرسيدس إس كلاس (اس كلاس، S-Class) ومنها S450 وS500 وS580 ومايباخ.",
  "GLC-Class":"مرسيدس جي إل سي (جي ال سي، GLC) ومنها GLC 300 وGLC 43.","GLE-Class":"مرسيدس جي إل إي (GLE) ومنها GLE 450.","GLS-Class":"مرسيدس جي إل إس (GLS) ومنها GLS 450 ومايباخ GLS 600.","A-Class":"مرسيدس إيه كلاس (A-Class) ومنها A200 وA250.",
  "CLA-Class":"مرسيدس سي إل إيه (CLA) ومنها CLA 250.","GLA-Class":"مرسيدس جي إل إيه (GLA) ومنها GLA 250.","G-Class":"مرسيدس جي كلاس (G-Class) ومنها G63 AMG.","AMG GT":"مرسيدس AMG GT أربع أبواب (AMG GT 43 وGT 53).",
  "5-Series":"بي إم دبليو الفئة الخامسة (بي ام 5، BMW 5 Series) ومنها 520i و530i.","3-Series":"بي إم دبليو الفئة الثالثة (بي ام 3، BMW 3 Series) ومنها 320i و330i.","7-Series":"بي إم دبليو الفئة السابعة (بي ام 7، BMW 7 Series) ومنها 740i و740d.",
  "4-Series":"بي إم دبليو الفئة الرابعة (بي ام 4، BMW 4 Series) ومنها 420i و430i.","X5":"بي إم دبليو إكس 5 (بي ام X5) ومنها xDrive40i.","X6":"بي إم دبليو إكس 6 (بي ام X6) ومنها xDrive40i.","X7":"بي إم دبليو إكس 7 (بي ام X7) ومنها xDrive40i.",
  "X3":"بي إم دبليو إكس 3 (بي ام X3).","X4":"بي إم دبليو إكس 4 (بي ام X4).","M3":"بي إم دبليو M3 (بي ام M3).","M5":"بي إم دبليو M5 (بي ام M5).","Urus":"لامبورجيني أوروس (Lamborghini Urus) تُكتب أيضاً لامبورغيني.","Revuelto":"لامبورجيني ريفويلتو (Revuelto) تُكتب أيضاً ريفولتو.",
  "Santa Fe":"هيونداي سانتافي تُكتب أيضاً سنتافي وسانتا في.","Sorento":"كيا سورينتو تُكتب أيضاً سورنتو.","Carnival":"كيا كرنفال تُكتب أيضاً كارنيفال.","Avante":"هيونداي أفانتي هي نفسها إلنترا (النترا، Elantra).","Staria":"هيونداي ستاريا (Staria) فان عائلية."})
def _latin(t,en,n=62):
    """adds the Latin name to a title while it still fits what a search result shows"""
    return t+" — "+en if len(t+" — "+en)<=n else t
cdir=os.path.join(repo,'car')
# pages that exist before this build, each with the page to send a visitor to if it is gone afterwards (see _write_redirects)
_before={}
for _d in ('car','cars','saudi','egypt','en'):
    for _r0,_ds,_fs in os.walk(os.path.join(repo,_d)):
        if 'index.html' not in _fs: continue
        _p0=os.path.relpath(_r0,repo).replace(os.sep,'/')+'/'
        if _d=='car':
            with open(os.path.join(_r0,'index.html'),encoding='utf-8') as _f0: _t0=_f0.read()
            _i0=_t0.find('<nav class="crumb">'); _l0=re.findall(r'href="https://afandinacars\.com/(cars/[a-z0-9/-]+/)"',_t0[_i0:_i0+1500].split('</nav>')[0]) if _i0>0 else []
            _before[_p0]=_l0[-1] if _l0 else ''
        else: _before[_p0]=_p0.rstrip('/').rpartition('/')[0]+'/' if '/' in _p0.rstrip('/') else ''
if os.path.isdir(cdir): _sh.rmtree(cdir)
urls=[SITE]; items=[]; _seo_links=[]; _lastmod={}
# ---- facts that make each car page its own page (Google skipped ~110 near-identical new car pages) ----
_live=[o for o in _inv.get('cars',[]) if o.get('status')!='sold' and not o.get('draft')]
_bymodel={}
for o in _live: _bymodel.setdefault((o.get('brand'),o.get('model')),[]).append(o)
YEAR_MIN=4   # a model year gets its own page from this many cars up ("سعر <model> <year>" is what a quarter of searches ask)
_ycount={}
for o in _live:
    if o.get('photos') or o.get('year'):
        for _m0 in _markets(o): _k0=(_slug(o.get('brand')),_slug(o.get('model')),str(o.get('year') or ''),_m0); _ycount[_k0]=_ycount.get(_k0,0)+1
def _ypath(b,m,y,mk):
    """the year page a car belongs to: the general one, or the Saudi one for a car sold only there"""
    if not (b and m and y): return ''
    # the general page counts every car of the year, as long as one of them is sold in Egypt
    if 'eg' in mk and _ytotal.get((b,m,str(y)),0)>=YEAR_MIN: return f"cars/{b}/{m}/{y}/"
    if 'sa' in mk and _ycount.get((b,m,str(y),'sa'),0)>=YEAR_MIN: return f"saudi/{b}/{m}/{y}/"
    return ''
_ytotal={}
for o in _live: _k0=(_slug(o.get('brand')),_slug(o.get('model')),str(o.get('year') or '')); _ytotal[_k0]=_ytotal.get(_k0,0)+1
def _pr(o):
    """one comparable number per car: (amount, currency) of the Saudi price, else the main price"""
    q=(o.get('prices') or {}).get('sa') or {}
    if isinstance(q.get('price'),(int,float)): return q['price'],q.get('currency')
    if isinstance(o.get('price'),(int,float)): return o['price'],o.get('currency')
    return None,None
def _fmt(v,cur): return f"{int(v):,} {CUR.get(cur,cur or '')}"
def _summary(c,ar,where):
    """a short paragraph written from this car's own data (never invented: only fields the car has)"""
    E=lambda t:_h.escape(str(t),quote=True)
    nm=" ".join(x for x in [ar,str(c.get('trim') or '')] if x).strip()
    out=[f"{nm} موديل {c['year']}" if c.get('year') else nm]
    km=c.get('km')
    if km==0: out.append("زيرو (0 كم)")
    elif isinstance(km,(int,float)): out.append(f"ماشية {int(km):,} كم")
    eng=[]
    if FUEL.get(c.get('fuel') or ''): eng.append(FUEL[c['fuel']])
    if isinstance(c.get('cc'),(int,float)) and c['cc']>0: eng.append(f"محرك {int(c['cc']):,} سي سي")
    if c.get('hp'): eng.append(f"{c['hp']} حصان")
    if eng: out.append(" ".join(eng))
    if c.get('trans'): out.append("ناقل "+str(c['trans']))
    if DRIVE.get(c.get('drive') or ''): out.append(DRIVE[c['drive']])
    if c.get('seats'): out.append(f"{c['seats']} مقاعد")
    col=" ".join(x for x in [("لونها "+str(c['color'])) if c.get('color') else "",("وفرشها "+str(c['interior'])) if c.get('interior') else ""] if x)
    if col: out.append(col)
    t="، ".join(out)+"."
    if c.get('inspection'): t+=f" نتيجة الفحص: {c['inspection']}."
    if BR.get(c.get('branch') or ''): t+=f" مكانها: {BR[c['branch']]}."
    pr=c.get('prices') or {}
    ps=[f"{lbl} {_fmt(q['price'],q.get('currency'))}"+(f" ({q['note']})" if q.get('note') else "") for k,lbl in (('eg','السعر في مصر'),('sa','السعر في السعودية')) for q in [pr.get(k) or {}] if isinstance(q.get('price'),(int,float))]
    if ps: t+=" "+"، ".join(ps)+"."
    # where it stands among the same model on the site
    sib=[o for o in _bymodel.get((c.get('brand'),c.get('model')),[]) if o.get('id')!=c.get('id')]
    if sib:
        t+=f" عندنا كمان {len(sib)} {ar or c.get('model')} تانية متاحة"
        kms=[o['km'] for o in sib if isinstance(o.get('km'),(int,float))]
        if isinstance(km,(int,float)) and kms and km<min(kms): t+="، ودي أقل واحدة فيهم ممشى"
        v,cur=_pr(c); vs=[_pr(o) for o in sib]; vs=[x for x,y in vs if x is not None and y==cur]
        if v is not None and vs and v<min(vs): t+="، وأقلهم سعر"
        t+="."
    return E(t)
def _compare(c,ar):
    """a small table of the same model on the site (year, km, price) with links: real, page-specific data"""
    E=lambda t:_h.escape(str(t),quote=True)
    sib=[o for o in _bymodel.get((c.get('brand'),c.get('model')),[]) if o.get('id')!=c.get('id')]
    if not sib: return ''
    sib.sort(key=lambda o:(abs((o.get('year') or 0)-(c.get('year') or 0)),abs((o.get('km') or 0)-(c.get('km') or 0))))
    rows=""
    for o in sib[:8]:
        v,cur=_pr(o); oid=re.sub(r"[^A-Za-z0-9-]","",o.get('id',''))
        rows+=(f'<tr><td><a href="{SITE}car/{E(oid)}/">{E(" ".join(str(x) for x in [o.get("trim"),o.get("color")] if x) or "عرض")}</a></td><td>{E(o.get("year") or "")}</td>'
               f'<td>{E(f"{int(o["km"]):,} كم" if isinstance(o.get("km"),(int,float)) else "")}</td><td>{E(_fmt(v,cur) if v is not None else "عند التواصل")}</td></tr>')
    return (f'<h2>مقارنة مع {E(ar or c.get("model") or "")} التانية عندنا</h2><div style="overflow-x:auto"><table class="cmp"><tr><th>الفئة واللون</th><th>السنة</th><th>الممشى</th><th>السعر</th></tr>{rows}</table></div>')
def _small(ph):
    """the light copy of a photo for list pages: the 480px thumbnail, or the medium copy, or the photo itself"""
    if ph.get("t"): return SITE+"assets/cars/"+str(ph["t"])+".jpg"
    m=os.path.join(repo,"assets","cars",str(ph["id"])+"-m")
    return SITE+"assets/cars/"+str(ph["id"])+("-m.jpg" if os.path.exists(m+".webp") or os.path.exists(m+".jpg") else ".jpg")
_FIRST_MAX=45000
def _first(src):
    """the top photo of a list page is the one the phone waits for. Most are 20 KB; where it is a heavy hand-shot
    photo (60-90 KB), a 640px copy (<id>-s.webp, the width most car photos here already have) is made once and used"""
    m=re.search(r'assets/cars/([0-9a-f]{32})(-m)?\.jpg$',src)
    if not m: return src
    pid=m.group(1); now=_fsize(pid+(m.group(2) or ''))
    if now<=_FIRST_MAX: return src
    out=os.path.join(repo,'assets','cars',pid+'-s.webp')
    if not os.path.exists(out):
        try:
            from PIL import Image, ImageOps
            import store as _st
            f=next((x for x in (os.path.join(repo,'assets','cars',pid+e) for e in ('.jpg','.webp','-m.jpg','-m.webp')) if os.path.exists(x) and not _st.is_stub(x)),None)
            if f is None: return src  # the photo is only in the store (see tools/store.py): nothing here to shrink
            im=ImageOps.exif_transpose(Image.open(f)).convert('RGB')
            im.thumbnail((640,1600),Image.LANCZOS)  # bound by width: an upright photo keeps 640 across too
            im.save(out,'WEBP',quality=70,method=6)
        except Exception as e:
            print('WARN: no light copy for the top photo',pid,e,file=sys.stderr); return src
    return SITE+'assets/cars/'+pid+'-s.webp' if os.path.getsize(out)<now*0.8 else src
def _fsize(name):
    """bytes of a car photo on the site (the WebP copy when there is one), 0 when it is not copied in yet"""
    for ext in (".webp",".jpg"):
        f=os.path.join(repo,"assets","cars",name+ext)
        if os.path.exists(f): return os.path.getsize(f)
    return 0
def _lighter(pid):
    """the 900px copy of a photo, but only where it really is lighter: most imported photos are small already
    and their copy weighs the same, so the photo itself is used"""
    a,b=_fsize(str(pid)),_fsize(str(pid)+"-m")
    return str(pid)+"-m" if a and b and b<a*0.8 else str(pid)
def _dims(pid):
    """width/height of a car's main photo, so the text under it doesn't jump when the photo arrives"""
    try:
        from PIL import Image
        import store as _st
        for ext in ('.webp','.jpg'):
            f=os.path.join(repo,'assets','cars',str(pid)+ext)
            if os.path.exists(f):
                if _st.is_stub(f):  # only in the store: its size was written down when it was sent
                    _d=_st.dims(repo,str(pid)+ext)
                    if _d: return f' width="{_d[0]}" height="{_d[1]}"'
                    continue
                with Image.open(f) as im: return f' width="{im.size[0]}" height="{im.size[1]}"'
    except Exception: pass
    return ''
_titles_seen=set(); _simg={}
def _carpx(cid):
    """the owner's Meta Pixel on a car page (only when a Pixel ID is saved in the dashboard): loaded two seconds after
    the page itself so it never slows the photos down; tells Meta which car was seen and when WhatsApp is tapped"""
    if not (10<=len(_pid)<=20): return ''
    return ("<script>addEventListener('load',function(){setTimeout(function(){!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};"
            "if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];"
            "s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');"
            "fbq('init','"+_pid+"');fbq('track','PageView');fbq('track','ViewContent',{content_ids:['"+cid+"'],content_type:'vehicle'});"
            "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href^=\"https://wa.me/\"]');if(a)fbq('track','Contact',{content_ids:['"+cid+"'],content_type:'vehicle'})},true)},2000)})</script>")
# a price in a search result needs an end date; the end of next month, so pages do not change every day because of it
_pm=_dt.date.today().month+2; _PVU=(_dt.date(_dt.date.today().year+(_pm-1)//12,(_pm-1)%12+1,1)-_dt.timedelta(days=1)).isoformat()
_today=_dt.date.today(); _feed=[]; _soldcards=[]
def _sap(o,mk):
    """a car's Saudi price in riyals, whichever way it is kept (one of two prices, or the car's only price)"""
    q=(o.get('prices') or {}).get('sa') or {}
    if isinstance(q.get('price'),(int,float)): return q['price']
    return o['price'] if 'sa' in mk and o.get('currency')=='SAR' and isinstance(o.get('price'),(int,float)) else None
def _egp(o,mk):
    q=(o.get('prices') or {}).get('eg') or {}
    if isinstance(q.get('price'),(int,float)): return (q['price'],q.get('currency'))
    return (o['price'],o.get('currency')) if 'eg' in mk and o.get('currency') in ('EGP','USD') and isinstance(o.get('price'),(int,float)) else None
_EN={}
for _o in _live:
    _mk0=_markets(_o); _b0,_m0=_slug(_o.get('brand')),_slug(_o.get('model'))
    if _b0 and _sap(_o,_mk0) is not None:
        _EN["saudi/"]="en/"; _EN[f"saudi/{_b0}/"]=f"en/saudi/{_b0}/"
        if _m0: _EN[f"saudi/{_b0}/{_m0}/"]=f"en/saudi/{_b0}/{_m0}/"
def _plines(o):
    q=o.get('prices') or {}
    out=[f"{lbl}: {int(v['price']):,} {CUR.get(v.get('currency'),v.get('currency') or '')}" for k,lbl in (('eg','مصر'),('sa','السعودية')) for v in [q.get(k) or {}] if isinstance(v.get('price'),(int,float))]
    if not out and isinstance(o.get('price'),(int,float)): out=[f"{int(o['price']):,} {CUR.get(o.get('currency'),o.get('currency') or '')}"]
    return out or ["السعر عند التواصل"]
for c in _inv.get('cars',[])+_SOLD:
    _sold=c.get('status')=='sold'
    cid=re.sub(r'[^A-Za-z0-9-]','',c.get('id',''))
    if not cid: continue
    name=" ".join(str(x) for x in [c.get('brand'),c.get('model'),c.get('trim'),c.get('year')] if x)
    price=c.get('price'); cur=c.get('currency') or ''
    ptxt=(f"{int(price):,} {CUR.get(cur,cur)}" if isinstance(price,(int,float)) else "السعر عند التواصل")
    bits=[x for x in [c.get('color'),FUEL.get(c.get('fuel') or ''),(f"{int(c['km']):,} كم" if isinstance(c.get('km'),(int,float)) else None),BR.get(c.get('branch') or '')] if x]
    desc=" · ".join([ptxt]+bits)
    ph=(c.get('photos') or [None])[0]
    img=SITE+"assets/cars/"+ph['id']+".jpg" if ph and ph.get('id') else SITE+"assets/og-cover.jpg"
    url=f"{SITE}car/{cid}/"; target=f"{SITE}#car-{cid}"
    E=lambda t:_h.escape(str(t),quote=True)
    ar=" ".join(x for x in [AR_BRAND.get(c.get('brand') or ''),AR_MODEL.get(c.get('model') or '')] if x)
    _mk=_markets(c)
    where="مصر والسعودية" if _mk=={'eg','sa'} else ("السعودية" if 'sa' in _mk else "مصر")
    _bslug=_slug(c.get('brand')); _mslug=_slug(c.get('model'))
    _yp=_ypath(_bslug,_mslug,c.get('year'),_markets(c)); _arn=' '.join(x for x in (AR_BRAND.get(c.get('brand') or '') or c.get('brand') or '',AR_MODEL.get(c.get('model') or '') or c.get('model') or '') if x)
    _cond="زيرو" if c.get('km')==0 or str(c.get('inspection') or '').strip()=="زيرو" else ("مستعملة" if isinstance(c.get('km'),(int,float)) else "")
    _en=" ".join(str(x) for x in [c.get('brand'),c.get('model'),c.get('trim')] if x)
    seo_t=" ".join(x for x in [ar or _en,str(c.get('year') or ''),_cond,("— اتباعت" if _sold else "للبيع في "+where)] if x)+" — "+_en+(f" {c['color']}" if c.get('color') else "")
    _sday=_more.ar_day(c.get('soldAt')) if _sold else ''
    # the mileage tells apart cars that share model, year and colour (1,143 pages had a repeated <title>)
    _kmt=f" {int(c['km']):,} كم" if isinstance(c.get('km'),(int,float)) and c['km']>0 else ''
    pr=c.get('prices') or {}
    plines=[]
    for k,lbl in (('eg','مصر'),('sa','السعودية')):
        q=pr.get(k) or {}
        if isinstance(q.get('price'),(int,float)): plines.append(f"{lbl}: {int(q['price']):,} {CUR.get(q.get('currency'),q.get('currency') or '')}"+(f" ({q['note']})" if q.get('note') else ""))
    if not plines: plines=[ptxt]
    # a search result shows about 150 characters of this: the price comes first (a quarter of the searches that
    # reach the site ask for "سعر ..."), then what tells this car apart, then the general words
    if plines!=["السعر عند التواصل"]:
        _short=" ".join(str(x) for x in [ar or " ".join(str(x) for x in [c.get('brand'),c.get('model')] if x),c.get('year'),c.get('trim')] if x)
        _pd=" · ".join(x.replace("مصر: ","في مصر ").replace("السعودية: ","في السعودية ") for x in plines)
        desc2=f"{_short}: السعر {_pd}"+("".join(" · "+x for x in bits))+f". {_cond+' ' if _cond else ''}للبيع في {where} — {_en}. سيارة كورية من أفندينا موتورز، تواصل على واتساب."
    else:
        desc2=f"{seo_t}. "+" · ".join(plines+bits)+". سيارة كورية من أفندينا موتورز، تواصل على واتساب."
    if _sold:
        _nav=len(_bymodel.get((c.get('brand'),c.get('model')),[]))
        desc2=(" ".join(str(x) for x in [ar or _en,c.get('year'),c.get('trim')] if x)+f" اتباعت{(' يوم '+_sday) if _sday else ''}."
               +(" آخر سعر: "+" · ".join(plines)+"." if plines!=["السعر عند التواصل"] else "")
               +(f" عندنا دلوقتي {_nav} {_arn} متاحة للبيع، شوفها أو اطلب واحدة زيها من كوريا." if _nav else " اطلب واحدة زيها ونجيبها لك من كوريا.")+" أفندينا موتورز.")
        desc=f"اتباعت{(' يوم '+_sday) if _sday else ''} · "+" · ".join(bits)
    # two cars of the same model, year, colour and mileage (new ones mostly) would share a <title>
    _tt=seo_t+_kmt
    _n1=_arn or _en; _y1=str(c.get('year') or '')
    _qe,_qs=pr.get('eg') or {},pr.get('sa') or {}
    _col=f" — {c['color']}" if c.get('color') else ''
    if isinstance(_qe.get('price'),(int,float)) and isinstance(_qs.get('price'),(int,float)):
        _tt=" ".join(x for x in ["سعر",_n1,_y1] if x)+f": {_kshort(_qe['price'],_qe.get('currency'))} في مصر · {_kshort(_qs['price'],_qs.get('currency'))} في السعودية"
        if len(_tt+_col)<=72: _tt+=_col
    elif isinstance(price,(int,float)) and where!="مصر والسعودية":
        _tt=" ".join(x for x in ["سعر",_n1,_y1,"في",where] if x)+f": {_kshort(price,cur)}"
        for _x in (_col+_kmt,_col):
            if len(_tt+_x)<=70: _tt+=_x; break
    if _sold: _tt=" ".join(x for x in [_n1,_y1] if x)+_col+" — اتباعت، شوف المتاح زيها"
    if _tt in _titles_seen and _kmt and _kmt.strip() not in _tt: _tt+=" —"+_kmt
    if _tt in _titles_seen:
        for _x in (c.get('trim'),c.get('color')," ".join(str(x) for x in (c.get('trim'),c.get('color')) if x)):
            if _x and str(_x) not in _tt and _tt+f" — {_x}" not in _titles_seen: _tt+=f" — {_x}"; break
    if _tt in _titles_seen: _tt+=f" — كود {cid[-4:]}"
    _titles_seen.add(_tt)
    specs=[("الماركة",c.get('brand')),("الموديل",c.get('model')),("الفئة",c.get('trim')),("سنة الصنع",c.get('year')),
      ("الممشى",f"{int(c['km']):,} كم" if isinstance(c.get('km'),(int,float)) else None),("الوقود",FUEL.get(c.get('fuel') or '')),
      ("المحرك",f"{int(c['cc']):,} سي سي" if isinstance(c.get('cc'),(int,float)) else None),("القوة",f"{c['hp']} حصان" if c.get('hp') else None),
      ("ناقل الحركة",c.get('trans')),("الدفع",DRIVE.get(c.get('drive') or '')),("عدد المقاعد",c.get('seats')),
      ("اللون الخارجي",c.get('color')),("لون الفرش",c.get('interior')),("الفحص",c.get('inspection')),("مكان العربية",BR.get(c.get('branch') or ''))]
    rows="".join(f"<tr><th>{E(k)}</th><td>{E(v)}</td></tr>" for k,v in specs if v not in (None,""))
    phs=[x for x in (c.get('photos') or []) if x.get('id')]
    _slides=[(f"{SITE}assets/cars/{_lighter(x['id'])}.jpg",f"{SITE}assets/cars/{x['id']}.jpg",_small(x)) for x in phs]
    # phones take the 900px copy where one is worth having (a 1600px photo is three times the bytes for a screen that
    # cannot show the difference); elsewhere the photo itself
    _mid=(SITE+"assets/cars/"+_lighter(ph["id"])+".jpg") if ph and ph.get("id") else img
    hero=((f'<img class="hero" src="{E(_mid)}" srcset="{E(_mid)} 900w, {E(img)} 1600w" sizes="(max-width:600px) 65vw, (max-width:900px) 100vw, 900px"' if _mid!=img else f'<img class="hero" src="{E(img)}"')
          +f'{_dims(phs[0]["id"])} alt="{E(seo_t)}" fetchpriority="high">') if phs else ''
    note=E(c.get('note') or '').replace('\n','<br>')
    title_line=(f"مرحباً أفندينا موتورز، أستفسر عن {c.get('brand') or ''} {c.get('model') or ''} {c.get('trim') or ''} موديل {c.get('year') or ''}").split()
    def wa(num): return "https://wa.me/"+num+"?text="+_up.quote(" ".join(title_line)+(f"\nاللون: {c['color']}" if c.get('color') else "")+f"\nكود: {cid}\n{url}")
    # Riyadh-formula (Saudi-only) cars: Saudi WhatsApp only
    _dual=bool((pr.get('eg') or {}).get('price') and (pr.get('sa') or {}).get('price'))
    _dl=[f"كان {int(w):,} {CUR.get(q.get('currency'),q.get('currency') or '')}"+(f" في {lbl}" if _dual else "")
         for lbl,w,q in ((('مصر',c.get('was'),pr['eg']),('السعودية',c.get('wsa'),pr['sa'])) if _dual else (('',c.get('was') or c.get('wsa'),{'price':price,'currency':cur}),))
         if isinstance(w,(int,float)) and isinstance(q.get('price'),(int,float)) and w>q['price']]
    _drop=('<p class="drop"><b>▼ السعر نزل</b> '+E(" · ".join(_dl))+'</p>') if _dl else ''
    _alnum="966569634665" if (_mk=={'sa'} or c.get('branch')=='sa-ryd') else "201113298457"
    _mp=f"cars/{_bslug}/{_mslug}/" if _mslug else f"cars/{_bslug}/"
    if _mk=={'sa'}: _mp=f"saudi/{_bslug}/{_mslug}/" if _mslug else f"saudi/{_bslug}/"
    _al=('<p class="al"><a href="'+E("https://wa.me/"+_alnum+"?text="+_up.quote(" ".join(title_line).replace("أستفسر عن","مهتم بـ")+f"\nبلغوني لو سعرها نزل.\nكود: {cid}\n{url}"))+'">🔔 بلّغني لو سعر العربية دي نزل</a></p>') if c.get('status')!='sold' else ''
    if _sold:
        # a sold car: the button asks for one like it
        def wa(num): return "https://wa.me/"+num+"?text="+_up.quote(" ".join(title_line).replace("أستفسر عن","عايز عربية زي")+" اللي اتباعت."+(f"\nاللون: {c['color']}" if c.get('color') else "")+f"\nكود: {cid}\n{url}")
        _al=''; _drop=''
    # a short "related" list (same model, then same brand, then the newest) instead of every car on the site:
    # the full list made each car page ~110 KB with ~800 links and a half-second layout on phones.
    # Search engines still reach every car through the sitemap and the brand/model pages.
    _pool=[o for o in _inv.get('cars',[]) if o.get('status')!='sold' and not o.get('draft') and o.get('id')!=c.get('id')]
    _pool.sort(key=lambda o:(0 if (o.get('brand'),o.get('model'))==(c.get('brand'),c.get('model')) else (1 if o.get('brand')==c.get('brand') else 2),-(o.get('added') or 0)))
    # four cars like this one, with photos: the same model nearest in year and mileage, then the same brand
    _simc=sorted([o for o in _bymodel.get((c.get('brand'),c.get('model')),[]) if o.get('id')!=c.get('id') and (o.get('photos') or [{}])[0].get('id')],key=lambda o:(abs((o.get('year') or 0)-(c.get('year') or 0)),abs((o.get('km') or 0)-(c.get('km') or 0))))[:4]
    if len(_simc)<4: _simc+=[o for o in _pool if o.get('brand')==c.get('brand') and o not in _simc and (o.get('photos') or [{}])[0].get('id')][:4-len(_simc)]
    _simh="".join(f'<li><a href="{SITE}car/{E(re.sub(r"[^A-Za-z0-9-]","",o["id"]))}/"><img src="{E(_small(o["photos"][0]))}" alt="" loading="lazy" width="480" height="360"><b>{E(" ".join(str(x) for x in [AR_BRAND.get(o.get("brand") or "") or o.get("brand"),AR_MODEL.get(o.get("model") or "") or o.get("model"),o.get("year")] if x))}</b><span>{E(" · ".join(([f"{int(o['km']):,} كم"] if isinstance(o.get("km"),(int,float)) else [])+_plines(o)))}</span></a></li>' for o in _simc)
    _simh=('<h2>'+("المتاح زيها دلوقتي" if _sold else "عربيات مشابهة متاحة")+'</h2><ul class="sim">'+_simh+'</ul>') if _simh else ''
    _hh=HIST.get(c.get('id'))
    _histh=_more.hist_card(_hh,_today)
    _dd=None if _sold else DEAL.get(c.get('id'))
    _dealh=_more.deal_line(_dd)
    _qsa=_sap(c,_mk)
    # the country pages are for searchers: a car page names the ones it belongs to
    _tb={'suv':'suv','sedan':'sedan'}.get(str(c.get('body') or '').lower()); _geo=''
    if not _sold:
        _gl=[]
        if 'eg' in _mk: _gl+=[("egypt/","سيارات للبيع في مصر")]+([(f"egypt/{_tb}/","عربيات "+("SUV" if _tb=='suv' else "سيدان")+" في مصر")] if _tb else [])
        if 'sa' in _mk and _mslug: _gl+=[(f"saudi/{_bslug}/{_mslug}/",f"سعر {_arn} في السعودية"),(f"saudi/{_bslug}/",f"سيارات {AR_BRAND.get(c.get('brand') or '') or c.get('brand') or ''} في السعودية"),("saudi/","كل السيارات في السعودية")]
        _geo='<p>'+' · '.join(f'<a href="{SITE}{u}">{E(x)}</a>' for u,x in _gl)+'</p>' if _gl else ''
    _ent=_enb=_enx=''
    if _qsa is not None and 'sa' in _mk and not _sold and (f"saudi/{_bslug}/" in _EN):
        _ent,_enb,_ett=_more.en_view(c,cid,SITE,_qsa,_hh,_today,_dd,_bslug,_mslug if f"saudi/{_bslug}/{_mslug}/" in _EN else '')
        _enx=('<script>(function(){var d=document.documentElement,a=document.title;function s(){var e=location.hash==="#en";d.classList.toggle("en",e);d.lang=e?"en":"ar";d.dir=e?"ltr":"rtl";document.title=e?'
              +json.dumps(_ett+" | Afandina Motors",ensure_ascii=False).replace('<','\\u003c')+':a}s();addEventListener("hashchange",s)})()</script>')
    _incmp={o.get('id') for o in sorted([o for o in _bymodel.get((c.get('brand'),c.get('model')),[]) if o.get('id')!=c.get('id')],key=lambda o:(abs((o.get('year') or 0)-(c.get('year') or 0)),abs((o.get('km') or 0)-(c.get('km') or 0))))[:8]}
    others=[o for o in _pool if o.get('id') not in _incmp][:12]
    olinks="".join(f'<li><a href="{SITE}car/{E(re.sub(r"[^A-Za-z0-9-]","",o["id"]))}/">{E(" ".join(str(x) for x in [AR_BRAND.get(o.get("brand") or ""),AR_MODEL.get(o.get("model") or ""),o.get("trim"),o.get("year"),o.get("color")] if x))}</a></li>' for o in others)
    ld1={"@context":"https://schema.org","@graph":[None,{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"أفندينا موتورز","item":SITE},{"@type":"ListItem","position":2,"name":(AR_BRAND.get(c.get('brand') or '') or c.get('brand') or ''),"item":f"{SITE}cars/{_bslug}/"},{"@type":"ListItem","position":3,"name":seo_t,"item":url}]}]}
    # one price at a time: the countries this car can be asked about, each with its own WhatsApp number
    _walk={k:wa(n) for k,n,ok in (("eg","201113298457",c.get('branch')!='sa-ryd' and _mk!={'sa'}),("sa","966569634665",not str(c.get('branch','')).startswith('eg'))) if ok}
    _cn={"eg":"مصر","sa":"السعودية"}; _was="آخر سعر" if _sold else "السعر"
    _amt=lambda q:f"{int(q['price']):,} {CUR.get(q.get('currency'),q.get('currency') or '')}"
    _prc=[(k,_amt(pr[k]),(pr[k].get('note') or '')) for k in ("eg","sa") if isinstance((pr.get(k) or {}).get('price'),(int,float))]
    _wtx="عايز واحدة زيها" if _sold else "اسأل عنها واتساب"
    _two=len(_prc)==2
    _anyw=lambda k:_walk.get(k) or next(iter(_walk.values()),"https://wa.me/966569634665")
    if _two:
        _prh=_cp.switch()+_cp.price([(k,f"{_was} في {_cn[k]}",a,n) for k,a,n in _prc])
        _bar=[(k,a,f"{_was} في {_cn[k]}",_anyw(k),_wtx) for k,a,n in _prc]; _oth=''
    else:
        if _prc: _k1,_a1,_n1x=_prc[0]
        else:
            _k1="sa" if (cur=='SAR' or _mk=={'sa'} or c.get('branch')=='sa-ryd') else "eg"
            _a1=f"{int(price):,} {CUR.get(cur,cur or '')}" if isinstance(price,(int,float)) else "السعر عند التواصل"
            _n1x=str(c.get('priceNote') or '')
        _haspr=_a1!="السعر عند التواصل"
        _lb=(f"{_was} في {_cn[_k1]}" if _haspr else "ابعتلنا ونرد عليك")
        _prh=_cp.price([('',_lb,_a1,_n1x)]); _bar=[('',_a1 if _haspr else "السعر واتساب",_lb,_anyw(_k1),_wtx)]
        _ok=next((k for k in _walk if k!=_k1),None)
        _oth=(f'<p class="al"><a href="{E(_walk[_ok])}">واتساب {_cn[_ok]}</a></p>') if _ok and _k1 in _walk else ''
    _kx=_cp.chips([("زيرو" if c.get('km')==0 else (f"{int(c['km']):,}" if isinstance(c.get('km'),(int,float)) else None),"الممشى" if c.get('km')==0 else "كم"),(FUEL.get(c.get('fuel') or ''),"الوقود"),
      (f"{int(c['cc']):,}" if isinstance(c.get('cc'),(int,float)) and c['cc']>0 else None,"سي سي"),(str(DRIVE.get(c.get('drive') or '') or '').replace('دفع ',''),"الدفع"),(c.get('hp') or None,"حصان"),(c.get('seats'),"مقاعد")])
    _hs=" · ".join("<bdi>"+E(x)+"</bdi>" for x in [c.get('trim') if ar else None,c.get('color'),(_cond+" " if _cond else "")+("— اتباعت" if _sold else "للبيع في "+where)] if x)
    page=f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(_tl(_tt))}</title><meta name="description" content="{E(desc2[:300])}">
<link rel="canonical" href="{E(url)}"><meta name="theme-color" content="#002838">
<meta property="og:type" content="product"><meta property="og:site_name" content="أفندينا موتورز"><meta property="og:locale" content="ar_EG">
<meta property="og:title" content="{E(seo_t)} — أفندينا موتورز"><meta property="og:description" content="{E(desc)}">
<meta property="og:image" content="{E(img)}"><meta property="og:url" content="{E(url)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{E(img)}">
<link rel="icon" type="image/png" sizes="64x64" href="{SITE}assets/favicon-64.png"><link rel="apple-touch-icon" href="{SITE}assets/apple-touch-icon.png">
<script type="application/ld+json">@@LD@@</script>
<style>:root{{--bg:#F3F5F7;--card:#fff;--fg:#0B1E28;--mut:#4F6370;--line:#DDE3E8;--acc:#D2241F;--navy:#002838;--gold:#F0C56A}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0B1419;--card:#13212A;--fg:#E8EEF2;--mut:#9DB0BC;--line:#22343F;color-scheme:dark}}}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;background:var(--bg);color:var(--fg)}}
header{{background:var(--navy);color:#EAF1F4;padding:12px max(16px,env(safe-area-inset-left,0px))}}header a{{color:var(--gold);text-decoration:none;font-weight:700}}
main{{max-width:900px;margin:0 auto;padding:16px max(16px,env(safe-area-inset-right,0px)) 40px}}
.crumb{{font-size:.85rem;color:var(--mut)}}.crumb a{{color:inherit}}
h1{{font-size:1.45rem;line-height:1.35;margin:.4rem 0 .6rem;text-wrap:balance}}
.price{{font-size:1.15rem;font-weight:700;margin:.8rem 0}}.price div{{margin:.15rem 0}}.drop{{display:inline-block;background:#E4F5EC;color:#0B5A34;border-radius:10px;padding:.3rem .75rem;margin:-.3rem 0 .6rem;font-size:.95rem}}.al{{margin:-6px 0 16px}}.al a{{color:var(--acc);font-weight:700}}
.btns{{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0 18px}}.b{{flex:1 1 180px;text-align:center;padding:.8rem 1rem;border-radius:12px;text-decoration:none;font-weight:700;color:#fff;background:#117A43}}.b.sa{{background:#0E6B3A}}.b.all{{background:var(--acc)}}
table{{width:100%;border-collapse:collapse;background:var(--card);border-radius:12px;overflow:hidden;margin:8px 0 18px}}th,td{{padding:.55rem .8rem;border-bottom:1px solid var(--line);text-align:right;vertical-align:top}}th{{width:38%;color:var(--mut);font-weight:600}}
.note{{background:var(--card);border-radius:12px;padding:14px 16px;white-space:normal}}h2{{font-size:1.15rem;margin:1.4rem 0 .4rem}}
.sum{{background:var(--card);border-radius:12px;padding:12px 16px;margin:0 0 14px}}table.cmp th{{width:auto}}table.cmp a{{color:var(--acc)}}
ul.o{{padding-inline-start:1.2rem}}ul.o a{{color:var(--acc)}}footer{{color:var(--mut);font-size:.85rem;text-align:center;padding:20px 16px}}
@@XCSS@@</style>{_cp.head(_two,_two)}{_enx}{_carpx(cid)}
<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}}'></script></head>
<body><header><a href="{SITE}">أفندينا موتورز</a>{'<a class="lng ar" href="#en" lang="en">English</a><a class="lng enb" href="#" lang="ar">العربية</a>' if _enb else ''}</header>
<main>{_cp.gallery(hero,_slides,seo_t)}
<div class="ar"><h1>{E(" ".join(str(x) for x in [ar or _en,c.get('year')] if x))}<small>{_hs}</small></h1>{('<p class="soldb">العربية دي اتباعت'+((' يوم '+E(_sday)) if _sday else '')+'. تحت هتلاقي المتاح زيها دلوقتي، أو اطلب واحدة زيها ونجيبها لك من كوريا.</p>') if _sold else ''}
{_kx}<div class="box">{_prh}{_drop}{_dealh}{_al}{_oth}</div>{_ALJS if _al else ''}
{_simh if _sold else ''}{_histh}
<h2>المواصفات</h2><table>{rows}</table>
<p class="sum">{_summary(c,ar,where).replace("السعر في مصر","آخر سعر في مصر").replace("السعر في السعودية","آخر سعر في السعودية") if _sold else _summary(c,ar,where)}</p>
{('<h2>تفاصيل العربية</h2><div class="note">'+note+'</div>') if note else ''}
<p>كود العربية: <b>{E(cid)}</b> — ابعته على واتساب وهنرد عليك بالتفاصيل{'' if _sold else ' والسعر النهائي'}.</p>
<div class="lk">{'' if _sold else '<a href="'+E(target)+'">افتحها في المعرض (مقارنة)</a>'}{('<a href="'+E(SITE+_mp)+'">كل '+E(_arn)+' المتاحة</a>') if _bymodel.get((c.get('brand'),c.get('model'))) else '<a href="'+SITE+'#request">اطلب عربية زيها</a>'}</div>
{'' if _sold else _simh}
{_compare(c,ar)}
{('<h2>عربيات تانية متاحة</h2><ul class="o">'+olinks+'</ul><p>'+(('<a href="'+SITE+_yp+'">سعر '+E(_arn)+' '+E(c.get('year'))+'</a> · ') if _yp else '')+'<a href="'+SITE+'cars/'+_bslug+'/">كل عربيات '+E(AR_BRAND.get(c.get('brand') or '') or c.get('brand') or '')+'</a> · <a href="'+SITE+'">كل العربيات في المعرض</a></p>') if olinks else ''}{_geo}
<nav class="crumb"><a href="{SITE}">المعرض</a> › <a href="{SITE}cars/{_bslug}/">{E(AR_BRAND.get(c.get('brand') or '') or c.get('brand') or '')}</a>{(' › <a href="'+SITE+'cars/'+_bslug+'/'+_mslug+'/">'+E(AR_MODEL.get(c.get('model') or '') or c.get('model') or '')+'</a>') if _mslug and (not _sold or _bymodel.get((c.get('brand'),c.get('model')))) else ''}</nav></div>{_enb}
</main><footer>أفندينا موتورز — استيراد سيارات من كوريا الجنوبية إلى مصر والسعودية والخليج</footer>
{_cp.bar(_bar,"ar")}{_ent}@@XJS@@<script>(function(){{try{{var k="afandina-v-{cid}",d=new Date().toISOString().slice(0,10);if(localStorage.getItem(k)===d)return;localStorage.setItem(k,d)}}catch(e){{}}
try{{fetch("https://afandina-views.mahmoudkotb199.workers.dev/hit/{cid}",{{method:"POST",mode:"cors",keepalive:true}}).catch(function(){{}})}}catch(e){{}}}})();</script>
</body></html>"""
    page=page.replace('@@XCSS@@',_more.HIST_CSS+_cp.CSS).replace('@@XJS@@',_cp.JS)
    os.makedirs(os.path.join(cdir,cid),exist_ok=True)
    urls.append(url); _simg[url]=[x['id'] for x in phs[:5]]
    offer={"@type":"Offer","availability":"https://schema.org/"+("SoldOut" if _sold else ("LimitedAvailability" if c.get('status')=='reserved' else "InStock")),"url":url}
    if isinstance(price,(int,float)) and cur in ("EGP","SAR","USD"): offer.update(price=int(price),priceCurrency=cur)
    item={"@type":"Car","name":name,"brand":{"@type":"Brand","name":c.get('brand')},"model":c.get('model'),"image":img,"url":url,"offers":offer}
    if c.get('year'): item["vehicleModelDate"]=str(c['year'])
    if c.get('color'): item["color"]=c['color']
    if isinstance(c.get('km'),(int,float)): item["mileageFromOdometer"]={"@type":"QuantitativeValue","value":c['km'],"unitCode":"KMT"}
    _lastmod[url]=str((c.get('soldAt') if _sold else c.get('addedAt')) or '')[:10]
    if _sold: _soldcards.append({"url":url,"t":" ".join(str(x) for x in [ar or _en,c.get('year'),c.get('trim'),c.get('color')] if x),"img":_small(phs[0]) if phs else "","d":str(c.get('soldAt') or '')[:10]})
    else: items.append(item); _seo_links.append((url,seo_t))
    if not _sold and c.get('status')=='available' and phs and os.path.exists(os.path.join(repo,'assets','cars',phs[0]['id']+'.jpg')):
        # one line of the ads catalogue (tools/more.py): public facts only
        _fd=(" ".join(str(x) for x in [ar or _en,c.get('trim')] if x)+(f" موديل {c['year']}" if c.get('year') else "")+"، "
             +("زيرو" if c.get('km')==0 else (f"ماشية {int(c['km']):,} كم" if isinstance(c.get('km'),(int,float)) else ""))
             +(f"، {FUEL[c['fuel']]}" if FUEL.get(c.get('fuel') or '') else "")+(f"، لونها {c['color']}" if c.get('color') else "")+". مستوردة من كوريا الجنوبية ومعاها نتيجة الفحص.")
        _feed.append({"id":cid,"title":" ".join(str(x) for x in [ar or _en,c.get('trim'),c.get('year')] if x),"desc":_fd,"url":url,"brand":c.get('brand'),"model":c.get('model'),"year":c.get('year'),"trim":str(c.get('trim') or '').strip(),
                      "km":c.get('km'),"cover":SITE+"assets/cars/"+phs[0]['id']+".jpg","body":c.get('body'),"color":c.get('color'),"fuel":c.get('fuel'),"trans":c.get('trans'),"drive":c.get('drive'),
                      "d":str(c.get('addedAt') or '')[:10],"pr":{k2:v2 for k2,v2 in (("sa",(_qsa,'SAR') if _qsa is not None else None),("eg",_egp(c,_mk))) if v2},
                      "deal_label":{2:"great price",1:"good price"}.get((_dd or {}).get('tier'),'')})
    if not _sold and c.get('status')=='available' and phs:
        try: _adv.append(_advisor.row(c,cid,ar or " ".join(str(x) for x in [c.get('brand'),c.get('model')] if x),_egp(c,_mk) if 'eg' in _mk else None,_qsa if 'sa' in _mk else None,(_dd or {}).get('tier') or 0,_small(phs[0])[len(SITE):],c.get('added') or 0))
        except Exception as _e: print('WARN: adviser row skipped:',_e,file=sys.stderr)
    if not _sold: _cards.append({"id":cid,"deal":(_dd or {}).get('tier') or 0,"sap":_qsa,"url":url,"t":seo_t,"imgs":_small(phs[0]) if phs else "","img":(SITE+"assets/cars/"+E(phs[0].get("t") or phs[0]["id"])+".jpg") if phs else "","p":plines,"km":c.get('km'),"year":c.get('year'),
                   "brand":c.get('brand') or '',"model":c.get('model') or '',"b":_bslug,"m":_mslug,"mk":_mk,"reserved":c.get('status')=='reserved',"color":c.get('color') or '',"fuel":c.get('fuel') or '',"trim":str(c.get('trim') or '').strip(),"drop":bool(_dl),"seats":c.get('seats'),"cc":c.get('cc'),"hp":c.get('hp'),"drive":c.get('drive') or '',"body":c.get('body') or '',
                   "pr":{k2:v2 for k2,v2 in {"sa":(lambda q:(q['price'],q.get('currency')) if isinstance(q.get('price'),(int,float)) else None)((c.get('prices') or {}).get('sa') or {}),
                                              "eg":(lambda q:(q['price'],q.get('currency')) if isinstance(q.get('price'),(int,float)) else None)((c.get('prices') or {}).get('eg') or {}),
                                              "any":_pr(c) if _pr(c)[0] is not None else None}.items() if v2},"d":str(c.get('addedAt') or '')[:10],
                   "psa":next((x for x in plines if x.startswith('السعودية:')),None) or (plines[0] if 'sa' in _mk and _mk!={'eg','sa'} else "السعر عند التواصل")})
    _ld1=dict(item);_ld1['name']=seo_t;_ld1['description']=desc2[:500]
    # Google shows the price under a result only for Product markup, and does not count Car as one by itself
    # (its documentation: use both types). A car with no price stays a plain Car: a Product must have a price.
    _ic={"زيرو":"https://schema.org/NewCondition","مستعملة":"https://schema.org/UsedCondition"}.get(_cond)
    if 'price' in offer:
        _ld1['@type']=["Product","Car"]; _ld1['sku']=cid
        _ld1['offers']=dict(offer,priceValidUntil=_PVU,seller={"@type":"Organization","name":"أفندينا موتورز","url":SITE},**({"itemCondition":_ic} if _ic else {}))
    if _ic: _ld1['itemCondition']=_ic
    if FUEL.get(c.get('fuel') or ''): _ld1['fuelType']=FUEL[c['fuel']]
    if c.get('trans'): _ld1['vehicleTransmission']=str(c['trans'])
    if phs: _ld1['image']=[SITE+'assets/cars/'+x['id']+'.jpg' for x in phs[:8]]
    ld1['@graph'][0]=_ld1
    page=page.replace('@@LD@@',json.dumps(ld1,ensure_ascii=False).replace('<','\\u003c'))
    open(os.path.join(cdir,cid,'index.html'),'w',encoding='utf-8').write(page)
# ---- landing pages that match what customers search: brand, brand+model, country ----
_ldir=os.path.join(repo,'cars')
if os.path.isdir(_ldir): _sh.rmtree(_ldir)
for _d in ('saudi','egypt'):
    if os.path.isdir(os.path.join(repo,_d)): _sh.rmtree(os.path.join(repo,_d))
HUB_CAP=60
_TPLL="2026-12-30"   # the day the list pages' own layout and wording last changed
def _hub(cards,cap=HUB_CAP):
    """big pages (a country or a brand) show a mix of cap cars, the newest of every model first; every car is
    still listed on its own model page, which these pages link to. Cars with no model page are always kept."""
    if len(cards)<=cap: return cards
    keep=[k for k in cards if not k["m"]]; g={}
    for k in cards:
        if k["m"]: g.setdefault((k["b"],k["m"]),[]).append(k)
    q=list(g.values()); i=0
    while len(keep)<cap and any(i<len(x) for x in q):
        for x in q:
            if i<len(x) and len(keep)<cap: keep.append(x[i])
        i+=1
    return keep
def _cut(t,n=230):
    """a page description that ends on a whole word"""
    t=str(t).strip()
    return t if len(t)<=n else t[:n].rsplit(' ',1)[0].rstrip(' ،؛:·—-(')+'…'
# The Riyadh showroom, told to Google as a local business on the Saudi pages (same name, address and phone as its
# Google Business Profile, so the two are read as one place).
RIYADH_LD={"@type":"AutoDealer","@id":SITE+"saudi/#riyadh","name":"شركة أفندينا موتورز — الرياض","url":SITE+"saudi/","image":SITE+"assets/og-cover.jpg",
           "telephone":"+966569634665","currenciesAccepted":"SAR","areaServed":{"@type":"Country","name":"المملكة العربية السعودية"},
           "address":{"@type":"PostalAddress","streetAddress":"معارض القادسية، شارع وادي السرح","addressLocality":"الرياض","postalCode":"13261","addressCountry":"SA"},
           "parentOrganization":{"@type":"Organization","name":"أفندينا موتورز — AFANDINA MOTORS","url":SITE}}
def _landing(path,title,h1,intro,cards,crumbs,related,canonical=None,faq=None,extra='',sa=False,hub=False,alt=None,alert=True,allcards=None,morehref=None):
    _all=allcards or cards
    if hub: cards=_hub(cards)
    E=lambda t:_h.escape(str(t),quote=True)
    url=SITE+path; canon=canonical or url
    # an Arabic Saudi page that has an English twin (tools/more.py) says so, and so does its Egypt twin
    alt=dict(alt or {})
    _sau=next((u for u in list(alt.values())+[url] if u.startswith(SITE) and u[len(SITE):] in _EN),None)
    if _sau and canon==url:
        alt.setdefault('ar-SA',_sau); alt['en']=SITE+_EN[_sau[len(SITE):]]; alt.setdefault('x-default',_sau)
    _pl=lambda k:(k["psa"].replace('السعودية: ','') if sa else " · ".join(k["p"]))
    li="".join(f'''<li><a href="{E(k["url"])}">{('<img src="'+(_first(k["imgs"]) if _i==0 else k["imgs"])+'" alt="'+E(k["t"])+'" width="480" height="360"'+(' fetchpriority="high"' if _i==0 else ' loading="lazy"')+'>') if k["img"] else ''}<b>{E(k["t"])}</b><span>{E(_pl(k))}{(" · محجوزة" if k["reserved"] else "")}{(' · <i class="dn">▼ السعر نزل</i>' if k.get("drop") else "")}{(' · <i class="dn">'+("★ سعر ممتاز" if k.get("deal")==2 else ("سعر زين" if sa else "سعر كويس"))+'</i>') if k.get("deal") else ""}</span></a></li>''' for _i,k in enumerate(cards))
    rel="".join(f'<a href="{E(SITE+u)}">{E(t)}</a>' for u,t in related)
    cr="".join(f' › <a href="{E(SITE+u)}">{E(t)}</a>' for u,t in crumbs)
    ld={"@context":"https://schema.org","@graph":[
        {"@type":"CollectionPage","name":title,"url":url,"description":intro[:300],"isPartOf":{"@type":"WebSite","name":"أفندينا موتورز","url":SITE}},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"أفندينا موتورز","item":SITE}]+[{"@type":"ListItem","position":i+2,"name":t,"item":SITE+u} for i,(u,t) in enumerate(crumbs)]},
        {"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"url":k["url"],"name":k["t"]} for i,k in enumerate(cards)]}]}
    if sa: ld["@graph"].append(RIYADH_LD)
    if faq: ld["@graph"].append({"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faq]})
    faqh=("<h2>"+("أسئلة شائعة" )+"</h2>"+"".join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q,a in faq)) if faq else ''
    cta=("ما لقيت السيارة اللي تبيها؟ اطلبها ونجيبها لك من كوريا" if sa else "مش لاقي العربية اللي عايزها؟ اطلبها ونجيبها لك من كوريا")
    _what=crumbs[-1][1] if crumbs else h1
    _alert=('<a class="cta al" href="'+E("https://wa.me/"+("966569634665" if sa else "201113298457")+"?text="+_up.quote(f"مرحباً أفندينا موتورز، بلغوني أول ما تنزل عربية جديدة من: {_what}\n{url}"))+'">🔔 '+("بلّغني أول ما تنزل سيارة جديدة" if sa else "بلّغني أول ما تنزل عربية جديدة")+'</a>') if alert else ''
    more=(f'<p class="intro" style="margin:1rem 0 0">{len(cards)} من {len(_all)} '+("سيارة. اختر الموديل من الروابط تحت، أو " if sa else "عربية. اختار الموديل من الروابط تحت، أو ")+f'<a href="{E(morehref or SITE+"#cars")}" style="color:var(--acc)">'+("شوف كل السيارات بالفلاتر" if sa else "شوف كل العربيات بالفلاتر")+'</a>.</p>') if len(_all)>len(cards) else ''
    page=f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(_tl(title))}</title><meta name="description" content="{E(_cut(intro))}">
<link rel="canonical" href="{E(canon)}">{"".join(f'<link rel="alternate" hreflang="{_a}" href="{E(_u)}">' for _a,_u in (alt or {}).items())}<meta name="theme-color" content="#002838">
<meta property="og:type" content="website"><meta property="og:site_name" content="أفندينا موتورز"><meta property="og:locale" content="{'ar_SA' if sa else 'ar_EG'}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(_cut(intro,200))}"><meta property="og:url" content="{E(url)}">
<meta property="og:image" content="{E(next((k['img'] for k in cards if k['img']),SITE+'assets/og-cover.jpg'))}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="64x64" href="{SITE}assets/favicon-64.png"><link rel="apple-touch-icon" href="{SITE}assets/apple-touch-icon.png">
<script type="application/ld+json">{json.dumps(ld,ensure_ascii=False).replace('<','\\u003c')}</script>
<style>:root{{--bg:#F3F5F7;--card:#fff;--fg:#0B1E28;--mut:#4F6370;--line:#DDE3E8;--acc:#D2241F;--navy:#002838;--gold:#F0C56A}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0B1419;--card:#13212A;--fg:#E8EEF2;--mut:#9DB0BC;--line:#22343F;color-scheme:dark}}}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;background:var(--bg);color:var(--fg)}}
header{{background:var(--navy);padding:12px max(16px,env(safe-area-inset-left,0px))}}header a{{color:var(--gold);text-decoration:none;font-weight:700}}
main{{max-width:1100px;margin:0 auto;padding:16px max(16px,env(safe-area-inset-right,0px)) 40px}}
.crumb{{font-size:.85rem;color:var(--mut)}}.crumb a{{color:inherit}}h1{{font-size:1.6rem;line-height:1.35;margin:.4rem 0 .5rem;text-wrap:balance}}
.intro{{color:var(--mut);max-width:70ch;margin:0 0 1.2rem}}
ul.cards{{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}}
ul.cards li{{content-visibility:auto;contain-intrinsic-size:auto 340px}}ul.cards a{{display:flex;flex-direction:column;gap:4px;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;text-decoration:none;color:inherit;padding-bottom:12px;height:100%}}
ul.cards img{{width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;background:var(--line)}}ul.cards b,ul.cards span{{padding:0 12px}}ul.cards span{{color:var(--mut);font-size:.9rem}}ul.cards i.dn{{font-style:normal;font-weight:700;color:#0E8A4F;white-space:nowrap}}.cta.al{{display:table;background:none;color:var(--fg);border:1.5px solid var(--line);margin:-8px 0 18px}}
.cta{{display:inline-block;margin:18px 0;background:#1FA855;color:#fff;font-weight:700;text-decoration:none;padding:.8rem 1.2rem;border-radius:12px}}
.rel{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}}.rel a{{border:1px solid var(--line);border-radius:999px;padding:.3rem .8rem;text-decoration:none;color:var(--fg);background:var(--card);font-size:.9rem}}
h2{{font-size:1.15rem;margin:1.6rem 0 .3rem}}.offer{{display:inline-flex;align-items:center;gap:10px;flex-wrap:wrap;background:#FFF6E0;border:1px solid #E9C46A;border-radius:12px;padding:.5rem .85rem;margin:.2rem 0 1rem}}.offer span{{background:#E9B949;color:#2A1E04;font-weight:700;font-size:.8rem;border-radius:999px;padding:.1rem .6rem}}.offer b{{color:#2A1E04}}
details{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:.7rem 1rem;margin:.5rem 0}}summary{{cursor:pointer;font-weight:700}}details p{{margin:.5rem 0 0;color:var(--mut)}}
.guide p,.guide li{{max-width:75ch}}.guide table{{border-collapse:collapse;width:100%;background:var(--card);border-radius:12px;overflow:hidden}}.guide th,.guide td{{padding:.55rem .8rem;border-bottom:1px solid var(--line);text-align:right}}.guide a{{color:var(--acc)}}
table.yp{{border-collapse:collapse;width:100%;max-width:720px;background:var(--card);border-radius:12px;overflow:hidden;margin:.4rem 0 1.2rem}}table.yp th,table.yp td{{padding:.5rem .8rem;border-bottom:1px solid var(--line);text-align:right;vertical-align:top}}table.yp thead th{{color:var(--mut);font-weight:600;font-size:.9rem}}
.sold{{display:none;background:#FFF6E0;color:#2A1E04;border:1px solid #E9C46A;border-radius:12px;padding:.6rem .9rem;margin:.8rem 0 0;font-weight:700}}.sold:target{{display:block}}
footer{{color:var(--mut);font-size:.85rem;text-align:center;padding:20px 16px}}</style>
<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}}'></script></head>
<body><header><a href="{SITE}">أفندينا موتورز — AFANDINA MOTORS</a>{('<a href="'+E(SITE+_EN[path])+'" lang="en" style="float:left;color:#EAF1F4;font-weight:600;border:1px solid #fff5;border-radius:999px;padding:0 .7rem;font-size:.85rem">English</a>') if path in _EN and canon==url else ''}</header>
<main><nav class="crumb"><a href="{SITE}">المعرض</a>{cr}</nav><h1>{E(h1)}</h1><p class="intro">{E(intro)}</p>
<p id="sold" class="sold">{"السيارة اللي فتحتها ما عادت معروضة. هذي السيارات المتوفرة مثلها الحين." if sa else "العربية اللي فتحتها مبقتش معروضة. دي المتاح زيها دلوقتي."}</p>
<p class="offer"><span>عرض حالياً</span><b>{"50% عند التعاقد و50% عند وصول السيارة" if sa else "50% عند التعاقد و50% عند وصول العربية"}</b></p>
{extra}{('<ul class="cards">'+li+'</ul>') if li else ''}{more}
<a class="cta" href="{SITE}#request">{E(cta)}</a>{_alert}
{faqh}
{('<h2>صفحات قريبة</h2><nav class="rel">'+rel+'</nav>') if rel else ''}
</main><footer><nav class="rel" style="justify-content:center;margin:0 0 12px"><a href="{SITE}egypt/">سيارات للبيع في مصر</a><a href="{SITE}saudi/">سيارات للبيع في السعودية</a><a href="{SITE}cars/">كل الماركات</a><a href="{SITE}advisor/">رشّحلي عربية</a></nav>أفندينا موتورز — استيراد سيارات من كوريا الجنوبية إلى مصر والسعودية والخليج</footer></body></html>"""
    os.makedirs(os.path.join(repo,path),exist_ok=True)
    open(os.path.join(repo,path,'index.html'),'w',encoding='utf-8').write(page)
    if canon==url: urls.append(url)
    _lastmod[url]=max([k.get("d") or "" for k in _all]+[_TPLL])
def _stats(v,sa=False,prices=True):
    """facts about one model on the site, from its own cars: years, km range, price range, colours, fuel"""
    out=[]
    kms=[k["km"] for k in v if isinstance(k.get("km"),(int,float))]
    if kms:
        z=sum(1 for x in kms if x==0)
        if z==len(kms): out.append("كلها زيرو")
        else:
            u=[x for x in kms if x>0]
            out.append((f"الممشى من {min(u):,} لـ {max(u):,} كم" if min(u)!=max(u) else f"الممشى {u[0]:,} كم")+(f" (ومنها {z} زيرو)" if z else ""))
    ps={}
    for k in v:
        _p=k.get("pr") or {}
        q=(_p.get("sa") or (_p.get("any") if (_p.get("any") or (0,""))[1]=="SAR" else None)) if sa else _p.get("any")
        if q: ps.setdefault(q[1],[]).append(q[0])
    if not prices: ps={}
    for cur,xs in ps.items():
        if len(xs)>1 and min(xs)!=max(xs): out.append(f"الأسعار من {int(min(xs)):,} لـ {int(max(xs)):,} {CUR.get(cur,cur)}")
        elif xs: out.append(f"السعر {int(xs[0]):,} {CUR.get(cur,cur)}")
    cols=[x for x,_ in __import__('collections').Counter(k.get("color") for k in v if k.get("color")).most_common(5)]
    if cols: out.append("الألوان المتاحة: "+"، ".join(cols))
    fu=sorted({FUEL.get(k.get("fuel") or "") for k in v if FUEL.get(k.get("fuel") or "")})
    if fu: out.append("الوقود: "+" و".join(fu))
    return ("؛ ".join(out)+".") if out else ""
def _mprices(v,sa=False):
    """price range of a set of cars per market: [(market, text)]. Each market in the currency most of its cars use."""
    out=[]
    for code,lbl in ((('sa','السعودية'),) if sa else (('eg','مصر'),('sa','السعودية'))):
        by={}
        for k in v:
            _p=k.get("pr") or {}; a=_p.get("any")
            q=_p.get(code) or (a if a and code in k["mk"] and ((a[1]=="SAR")==(code=='sa')) else None)
            if q and q[1]: by.setdefault(q[1],[]).append(q[0])
        if not by: continue
        cur,xs=max(by.items(),key=lambda x:len(x[1]))
        out.append((lbl,(f"من {int(min(xs)):,} لـ {int(max(xs)):,} {CUR.get(cur,cur)}" if min(xs)!=max(xs) else f"{int(xs[0]):,} {CUR.get(cur,cur)}")))
    return out
def _from(v,code):
    """": من 23.4 ألف دولار" — the lowest price of a set of cars in one market, short enough for a title"""
    by={}
    for k in v:
        _p=k.get("pr") or {}; a=_p.get("any"); q=_p.get(code) or (a if a and code in k["mk"] and ((a[1]=="SAR")==(code=='sa')) else None)
        if q and q[1]: by.setdefault(q[1],[]).append(q[0])
    if not by: return ''
    cur,xs=max(by.items(),key=lambda x:len(x[1]))
    return ": "+("من " if min(xs)!=max(xs) else "")+_kshort(min(xs),cur)
def _ptext(pr,both):
    return "؛ ".join((f"في {lbl} " if both else "")+t for lbl,t in pr)
def _hasyear(g,sa):
    return len(g)>=YEAR_MIN and (sa or any('eg' in k["mk"] for k in g))
def _trimtable(v,sa=False,count=None):
    """price by trim inside one model year, cheapest first"""
    by={}; _same={}
    for k in v:
        t=re.sub(r'\s+',' ',re.sub(r'(?i)(\d\.\d) ?turbo\b',r'\1T',k.get("trim") or '')).strip()
        # "X-Line" and "x line" are one trim: the first spelling met is the one shown
        if t: _n0=re.sub(r'[^0-9a-z\u0600-\u06ff]+','',t.lower()); t=_same.setdefault(_n0,t); by.setdefault(t,[]).append(k)
    if len(by)<2: return '',[]
    low=lambda g: min([((k.get("pr") or {}).get("sa") or (k.get("pr") or {}).get("any") or (10**12,))[0] for k in g])
    q=sorted(by.items(),key=lambda x:low(x[1]))
    rows="".join(f"<tr><th><bdi>{_h.escape(t)}</bdi></th><td>{(count or _n)(len(g))}</td><td>{'<br>'.join(_h.escape(('' if sa else lbl+': ')+x) for lbl,x in _mprices(g,sa)) or 'عند التواصل'}</td></tr>" for t,g in q)
    return ('<div style="overflow-x:auto"><table class="yp"><thead><tr><th>الفئة</th><th>المتاح</th><th>السعر</th></tr></thead><tbody>'+rows+'</tbody></table></div>'),[t for t,_ in q]
def _yearpages(v,b,m,B,M,sa):
    """a page per model year that has enough cars: "سعر <model> <year> في ..." with prices by trim"""
    N=_ar(B,M); root='saudi' if sa else 'cars'; base=f"{root}/{b}/{m}/"
    rows=[(y,g,pr) for y,g,pr in _yearrows(v,sa) if pr and _hasyear(g,sa)]
    for y,g,pr in rows:
        mk=set().union(*[k["mk"] for k in g]); both=(not sa and mk=={'eg','sa'}); w='السعودية' if sa else ("مصر والسعودية" if both else "مصر")
        path=f"{base}{y}/"; tt,trims=_trimtable(g,sa,_ns if sa else _n)
        kms=[k for k in g if isinstance(k.get("km"),(int,float))]; lk=min(kms,key=lambda k:k["km"]) if kms else None
        if sa:
            intro=(f"سعر {N} {y} في السعودية {_ptext(pr,False)} شامل الشحن والجمارك والضريبة والتوصيل للرياض. عندنا {_ns(len(g))} {B} {M} {y} مستوردة من كوريا الجنوبية بصورها والممشى ونتيجة الفحص. "+_stats(g,sa=True,prices=False))
            title=_latin(f"سعر {N} {y} في السعودية"+_from(g,'sa'),f"{B} {M}"); h1=f"سعر {N} {y} في السعودية — {B} {M} {y}"
            faq=[(f"كم سعر {N} {y} في السعودية؟",f"سعر {N} {y} عندنا {_ptext(pr,False)} شامل الجمارك والضريبة والتوصيل للرياض، والمتوفر الحين {_ns(len(g))}.")]
            if len(trims)>1: faq.append((f"وش فئات {N} {y} المتوفرة؟","المتوفر الحين: "+"، ".join(trims[:8])+"."))
            if lk: faq.append((f"كم أقل ممشى في {N} {y} عندكم؟",("عندنا سيارة زيرو." if lk["km"]==0 else f"أقل ممشى متوفر الحين {int(lk['km']):,} كم.")))
            crumbs=[("saudi/","السعودية"),(f"saudi/{b}/",_ar(B)),(base,N),(path,str(y))]
        else:
            intro=(f"سعر {N} {y} في {w}: {_ptext(pr,both)}. {_nav(len(g))} {B} {M} {y} عند أفندينا موتورز، مستوردة من كوريا الجنوبية بصورها والممشى ونتيجة الفحص. "+_stats(g,prices=False)+" كلمنا على واتساب للسعر النهائي.")
            title=_latin(f"سعر {N} {y} في مصر"+_from(g,'eg'),f"{B} {M}"); h1=f"سعر {N} {y} في {w} — {B} {M} {y}"
            faq=[(f"كام سعر {N} {y} في {lbl}؟",f"سعر {N} {y} في {lbl} عند أفندينا موتورز {t}"+("، شامل التوصيل للرياض" if lbl=="السعودية" else "")+". السعر النهائي بيتأكد على واتساب.") for lbl,t in pr]
            if len(trims)>1: faq.append((f"إيه فئات {N} {y} المتاحة؟","المتاح دلوقتي: "+"، ".join(trims[:8])+"."))
            if lk: faq.append((f"أقل ممشى في {N} {y} كام؟",("فيه عربية زيرو." if lk["km"]==0 else f"أقل ممشى متاح دلوقتي {int(lk['km']):,} كم.")))
            crumbs=[(f"cars/{b}/",_ar(B)),(base,N),(path,str(y))]
        rel=[(f"{base}{y2}/",f"سعر {N} {y2}") for y2,_g,_p in rows if y2!=y]+[(base,f"كل {N}")]
        twin=None
        if sa and any('eg' in k["mk"] for k in g): twin=f"cars/{b}/{m}/{y}/"
        if not sa and sum(1 for k in g if 'sa' in k["mk"])>=YEAR_MIN: twin=f"saudi/{b}/{m}/{y}/"; rel.append((twin,f"{N} {y} في السعودية"))
        if twin and not sa: title=title.replace("في مصر والسعودية","في مصر"); h1=h1.replace("في مصر والسعودية","في مصر")
        eg,sar=(twin,path) if sa else (path,twin)
        _landing(path,title,h1,intro,g,crumbs,rel,faq=faq,sa=sa,extra=((f'<h2>أسعار {_h.escape(N)} {y} حسب الفئة</h2>'+tt) if tt else ''),
                 alt=({"ar-EG":SITE+eg,"ar-SA":SITE+sar,"x-default":SITE+eg} if twin else None))
def _yearrows(v,sa=False):
    """[(year, cars, price ranges)] newest first: what people type is "سعر <model> <year>" """
    return [(y,g,_mprices(g,sa)) for y in sorted({k["year"] for k in v if k["year"]},reverse=True) for g in [[k for k in v if k["year"]==y]]]
def _yeartable(v,name,sa=False,count=None,base=''):
    def _yl(y,g):
        t=f"{_h.escape(name)} {y}"; q=f"{base}{y}/"
        if not (base and _hasyear(g,sa)): return t
        return f'<a href="{SITE}{q}" style="color:var(--acc)">{t}</a>'
    rows="".join(f"<tr><th>{_yl(y,g)}</th><td>{(count or _n)(len(g))}</td><td>{'<br>'.join(_h.escape(('' if sa else lbl+': ')+t) for lbl,t in pr) or 'عند التواصل'}</td></tr>" for y,g,pr in _yearrows(v,sa))
    return (f'<h2>أسعار {_h.escape(name)} حسب سنة الموديل</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>الموديل</th><th>المتاح</th><th>السعر</th></tr></thead><tbody>{rows}</tbody></table></div>') if rows else ''
def _n(n): return "عربية واحدة" if n==1 else ("عربيتين" if n==2 else (f"{n} عربيات" if 3<=n<=10 else f"{n} عربية"))
def _ns(n): return "سيارة وحدة" if n==1 else ("سيارتين" if n==2 else (f"{n} سيارات" if 3<=n<=10 else f"{n} سيارة"))
def _nav(n): return _n(n)+(" متاحين" if n==2 else " متاحة")
def _ar(b,m=None): return " ".join(x for x in [AR_BRAND.get(b) or b,(AR_MODEL.get(m) or m) if m else None] if x)

# ---- comparison pages: two rival models side by side, every figure taken from the cars on the site ----
# ("سورينتو ولا سانتافي" is a search people make before they pick a car). A pair gets a page only while both
# models have cars; nothing here is a general claim about the models, only what the cars on show say.
CMP_PAIRS=[("Kia","Sorento","Hyundai","Santa Fe"),("Kia","Sportage","Hyundai","Tucson"),("Hyundai","Palisade","Kia","Carnival"),("Hyundai","Palisade","Hyundai","Santa Fe"),
           ("Kia","Sorento","Hyundai","Palisade"),("Kia","Sorento","Kia","Sportage"),("Kia","K8","Hyundai","Grandeur"),("Kia","K5","Hyundai","Avante"),("Kia","K5","Kia","K8"),
           ("Kia","Carnival","Hyundai","Staria"),("Kia","Seltos","Kia","Sportage"),("KG Mobility SsangYong","Torres","Kia","Sportage"),("KG Mobility SsangYong","Actyon","Hyundai","Tucson"),
           ("KG Mobility SsangYong","Torres","KG Mobility SsangYong","Actyon"),("Mercedes-Benz","E-Class","BMW","5-Series"),("Mercedes-Benz","S-Class","BMW","7-Series"),
           ("Mercedes-Benz","E-Class","Genesis","G80"),("BMW","5-Series","Genesis","G80"),("Mercedes-Benz","S-Class","Genesis","G90"),("Genesis","GV80","BMW","X7"),
           ("Genesis","GV80","BMW","X6"),("Genesis","GV80","Hyundai","Palisade"),("Mercedes-Benz","GLC-Class","Genesis","GV70"),("Mercedes-Benz","C-Class","Mercedes-Benz","CLA-Class"),
           ("Mercedes-Benz","E-Class","Mercedes-Benz","C-Class"),("Mercedes-Benz","E-Class","Mercedes-Benz","S-Class"),("Land Rover","Range Rover Sport","Genesis","GV80"),
           ("Land Rover","Range Rover Sport","BMW","X7"),("Lexus","ES","Mercedes-Benz","E-Class"),("Lexus","ES","Kia","K8"),("Ford","Explorer","Hyundai","Palisade")]
CMP_MIN=3
_cmp_rel={}; _cmp_all=[]
def _cmp_rng(xs,unit='',fmt=lambda x:f"{int(x):,}"):
    xs=[x for x in xs if isinstance(x,(int,float)) and x>0]
    if not xs: return ''
    return (fmt(min(xs)) if min(xs)==max(xs) else f"من {fmt(min(xs))} لـ {fmt(max(xs))}")+unit
def _cmp_top(xs,n=4):
    return "، ".join(str(x) for x,_ in __import__('collections').Counter(x for x in xs if x).most_common(n))
def _cmp_min(v,code):
    """the cheapest price of a set of cars in one market: (price, currency, card) or None"""
    best=None
    for k in v:
        _p=k.get("pr") or {}; a=_p.get("any")
        q=_p.get(code) or (a if a and code in k["mk"] and ((a[1]=="SAR")==(code=='sa')) else None)
        if q and q[1] and (best is None or (q[1]==best[1] and q[0]<best[0])): best=(q[0],q[1],k)
    return best
def _cmp_pages():
    g={}
    for k in _cards:
        if k["b"] and k["m"]: g.setdefault((k["b"],k["m"]),[]).append(k)
    todo=[]
    for b1,m1,b2,m2 in CMP_PAIRS:
        k1=(_slug(b1),_slug(m1)); k2=(_slug(b2),_slug(m2))
        if len(g.get(k1,[]))>=CMP_MIN and len(g.get(k2,[]))>=CMP_MIN: todo.append((k1,k2))
    for k1,k2 in todo:
        A,B=g[k1],g[k2]; path=f"cars/compare/{k1[0]}-{k1[1]}-vs-{k2[0]}-{k2[1]}/"
        na,nb=_ar(A[0]["brand"],A[0]["model"]),_ar(B[0]["brand"],B[0]["model"])
        _n=_ns if all(k["mk"]=={'sa'} for k in A+B) else globals()['_n']
        sa_,sb=(AR_MODEL.get(A[0]["model"]) or A[0]["model"]),(AR_MODEL.get(B[0]["model"]) or B[0]["model"])
        ea,eb=f'{A[0]["brand"]} {A[0]["model"]}',f'{B[0]["brand"]} {B[0]["model"]}'
        _cmp_rel.setdefault(k1,[]).append((path,f"{sa_} ولا {sb}؟")); _cmp_rel.setdefault(k2,[]).append((path,f"{sb} ولا {sa_}؟"))
        _cmp_all.append((path,f"{na} ولا {nb}"))
        mk=set().union(*[k["mk"] for k in A+B]); both_sa=all(k["mk"]=={'sa'} for k in A+B)
        where="السعودية" if both_sa else ("مصر والسعودية" if mk=={'eg','sa'} else "مصر")
        E=_h.escape
        def col(v,fn): return fn(v) or '—'
        def link(k): return f'<a href="{E(k["url"])}" style="color:var(--acc)">{E(str(k["year"] or ""))} {E(k["trim"] or k["model"])}</a>' if k else '—'
        # a spec is shown only when most of the model's cars have it written, so a gap in the data never reads as a fact
        cov=lambda v,f:sum(1 for k in v if k.get(f) not in (None,'',0))>=.7*len(v)
        rows=[("المتاح دلوقتي",lambda v:_n(len(v)))]
        for code,lbl in (('eg','السعر في مصر'),('sa','السعر في السعودية')):
            if any(_cmp_min(v,code) for v in (A,B)):
                rows.append((lbl,lambda v,code=code:next((t for l,t in _mprices(v,sa=(code=='sa')) if l==('السعودية' if code=='sa' else 'مصر')),'')))
        rows+=[("سنوات الموديل",lambda v:_cmp_rng([k["year"] for k in v],fmt=lambda x:str(int(x)))),
               ("الممشى",lambda v:(_cmp_rng([k["km"] for k in v]," كم") or "")+((" (ومنها " if any((k.get("km") or 0)>0 for k in v) else "")+f'{sum(1 for k in v if k.get("km")==0)} زيرو'+(")" if any((k.get("km") or 0)>0 for k in v) else "") if any(k.get("km")==0 for k in v) else "")),
               ("الوقود",lambda v:"، ".join(sorted({FUEL.get(k["fuel"]) for k in v if FUEL.get(k["fuel"])}))),
               ("عدد المقاعد",lambda v:"، ".join(str(int(x)) for x in sorted({k["seats"] for k in v if isinstance(k.get("seats"),(int,float)) and k["seats"]>0})) if cov(v,"seats") else ''),
               ("سعة المحرك",lambda v:("، ".join(sorted({f"{k['cc']/1000:.1f}" for k in v if isinstance(k.get("cc"),(int,float)) and k["cc"]>600}))+" لتر") if cov(v,"cc") else ''),
               ("القوة",lambda v:_cmp_rng([k["hp"] for k in v]," حصان") if cov(v,"hp") else ''),
               ("نظام الدفع",lambda v:"، ".join(sorted({DRIVE.get(str(k["drive"]).lower()) for k in v if DRIVE.get(str(k["drive"]).lower())})) if cov(v,"drive") else ''),
               ("أكتر الفئات المتاحة",lambda v:_cmp_top([k["trim"] for k in v],3)),
               ("أكتر الألوان",lambda v:_cmp_top([k["color"] for k in v],4))]
        body=""
        for lbl,fn in rows:
            a,b=fn(A),fn(B)
            if a or b: body+=f"<tr><th>{E(lbl)}</th><td>{E(a) or '—'}</td><td>{E(b) or '—'}</td></tr>"
        lowkm=lambda v:min([k for k in v if isinstance(k.get("km"),(int,float))],key=lambda k:k["km"],default=None)
        body+=f"<tr><th>أقل ممشى متاح</th><td>{link(lowkm(A))}</td><td>{link(lowkm(B))}</td></tr>"
        code0='sa' if both_sa or not (_cmp_min(A,'eg') and _cmp_min(B,'eg')) else 'eg'
        ca,cb=_cmp_min(A,code0),_cmp_min(B,code0)
        if ca or cb: body+=f"<tr><th>أرخص عربية متاحة</th><td>{link(ca[2]) if ca else '—'}</td><td>{link(cb[2]) if cb else '—'}</td></tr>"
        table=(f'<h2>مقارنة {E(na)} و{E(nb)}</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th></th><th><a href="{SITE}cars/{k1[0]}/{k1[1]}/" style="color:var(--acc)">{E(na)}</a></th>'
               f'<th><a href="{SITE}cars/{k2[0]}/{k2[1]}/" style="color:var(--acc)">{E(nb)}</a></th></tr></thead><tbody>{body}</tbody></table></div>'
               f'<p class="intro">الأرقام دي من العربيات المعروضة عندنا النهارده، وبتتغير مع كل عربية بتنزل أو بتتباع.</p><h2>العربيات المتاحة من الموديلين</h2>')
        wl=" في السعودية" if code0=='sa' else " في مصر"
        faq=[]; sums=[]
        if ca and cb and ca[1]==cb[1]:
            lo,hi=((na,ca),(nb,cb)) if ca[0]<=cb[0] else ((nb,cb),(na,ca)); cu=CUR.get(ca[1],ca[1])
            if lo[1][0]==hi[1][0]: txt=f"الموديلين بيبدأوا من نفس السعر عندنا{wl}: {int(lo[1][0]):,} {cu}."
            else: txt=f"من المعروض عندنا{wl} دلوقتي، {lo[0]} بتبدأ من {int(lo[1][0]):,} {cu} و{hi[0]} بتبدأ من {int(hi[1][0]):,} {cu}، يعني {lo[0]} أرخص كبداية سعر بـ {int(hi[1][0]-lo[1][0]):,} {cu}."
            faq.append((f"أيهما أرخص، {sa_} ولا {sb}؟",txt+" السعر بيختلف حسب السنة والفئة والممشى."))
            sums.append(txt)
        faq.append((f"كام عربية متاحة من {sa_} و{sb}؟",f"المتاح عند أفندينا موتورز دلوقتي: {_n(len(A))} {na} و{_n(len(B))} {nb}، كلها مستوردة من كوريا بالصور والممشى ونتيجة الفحص."))
        za,zb=lowkm(A),lowkm(B)
        if za and zb: faq.append((f"أقل ممشى متاح في {sa_} و{sb} كام؟",f"أقل ممشى في {na} المعروضة {('زيرو' if za['km']==0 else format(int(za['km']),',')+' كم')}، وفي {nb} {('زيرو' if zb['km']==0 else format(int(zb['km']),',')+' كم')}."))
        intro=(f"محتار بين {na} و{nb}؟ دي مقارنة من العربيات المعروضة فعلاً عند أفندينا موتورز: {_n(len(A))} {sa_} و{_n(len(B))} {sb} مستوردة من كوريا للبيع في {where}. "
               +(sums[0]+" " if sums else "")+"قارن السعر والسنة والممشى والفئات، وافتح أي عربية تشوف صورها وتقرير الفحص.")
        mix=[x for pair in zip(A[:6],B[:6]) for x in pair]
        _landing(path,f"{sa_} ولا {sb}؟ مقارنة الأسعار والمواصفات في {where} — {ea} vs {eb}",f"{na} ولا {nb}؟ مقارنة الأسعار والمواصفات",intro,mix,
                 [("cars/compare/","مقارنات"),(path,f"{sa_} و{sb}")],
                 [(f"cars/{k1[0]}/{k1[1]}/",f"كل عربيات {na}"),(f"cars/{k2[0]}/{k2[1]}/",f"كل عربيات {nb}")]+[(u,t) for u,t in _cmp_all if u!=path][-6:],
                 faq=faq,extra=table,sa=both_sa,alert=False)
    if _cmp_all:
        _landings.append(("cars/compare/","مقارنات بين الموديلات"))
        lis="".join(f'<li><a href="{SITE}{u}" style="color:var(--acc)">{_h.escape(t)}؟</a></li>' for u,t in _cmp_all)
        _landing("cars/compare/","مقارنات العربيات الكوري والأوروبي — الأسعار والمواصفات من المعروض فعلاً","مقارنات بين الموديلات",
                 f"{len(_cmp_all)} مقارنة بين موديلات معروضة عند أفندينا موتورز: السعر والسنة والممشى والفئات المتاحة من كل موديل، من العربيات الموجودة فعلاً مش من كتالوج.",
                 [],[("cars/compare/","مقارنات")],[("egypt/","سيارات للبيع في مصر"),("saudi/","سيارات للبيع في السعودية")],extra=f'<ul class="o" style="line-height:2.1">{lis}</ul>',alert=False)
_landings=[]
_byb={}
for k in _cards:
    if k["b"]: _byb.setdefault(k["b"],[]).append(k)
_cmp_pages()
for b,cs in sorted(_byb.items(),key=lambda x:-len(x[1])):
    B=cs[0]["brand"]; mk=set().union(*[k["mk"] for k in cs]); where="مصر والسعودية" if mk=={'eg','sa'} else ("السعودية" if 'sa' in mk else "مصر")
    models={}
    for k in cs:
        if k["m"]: models.setdefault(k["m"],[]).append(k)
    rel=[(f"cars/{b}/{m}/",_ar(B,v[0]["model"])+" للبيع") for m,v in models.items()]
    title=f"عربيات {_ar(B)} مستعملة وزيرو للبيع في {where} — {B} من كوريا"
    intro=(f"عربيات {_ar(B)} ({B}) متاحة دلوقتي عند أفندينا موتورز: {_n(len(cs))} مفحوصة من كوريا الجنوبية، "
           +("سعرها شامل التوصيل للرياض. " if where=="السعودية" else "")+"اختار العربية وكلمنا على واتساب للسعر النهائي والتفاصيل.")
    _bx=''; _bf=None; _bh=f"{_ar(B)} للبيع — {B}"
    if mk=={'eg','sa'}:
        _ev=[k for k in cs if 'eg' in k["mk"]]; _em=sorted(((m,[k for k in v if 'eg' in k["mk"]]) for m,v in models.items()),key=lambda x:-len(x[1])); _em=[x for x in _em if x[1]]
        _ep=next((t for l,t in _mprices(_ev) if l=="مصر"),'')
        title=f"عربيات {_ar(B)} للبيع في مصر{_from(_ev,'eg')} — {B} وارد كوريا"; _bh=f"عربيات {_ar(B)} للبيع في مصر — {B} مستعملة وزيرو"
        _nm="، ".join(_ar(B,v[0]["model"]) for m,v in _em[:6])
        intro=(f"عربيات {_ar(B)} ({B}) مستوردة من كوريا الجنوبية للبيع في مصر: {_nav(len(_ev))} دلوقتي عند أفندينا موتورز"+(f"، منها {_nm}" if _nm else "")+". "+(f"الأسعار في مصر {_ep}. " if _ep else "")
               +"كل عربية بصورها والممشى ونتيجة الفحص، وكلمنا على واتساب للسعر النهائي.")
        _bx=(f'<h2>أسعار موديلات {_h.escape(_ar(B))} في مصر</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>الموديل</th><th>المتاح</th><th>السعر في مصر</th></tr></thead><tbody>'
             +"".join(f'<tr><th><a href="{SITE}cars/{b}/{m}/" style="color:var(--acc)">{_h.escape(_ar(B,v[0]["model"]))}</a></th><td>{_n(len(v))}</td><td>{_h.escape(next((t for l,t in _mprices(v) if l=="مصر"),"") or "عند التواصل")}</td></tr>' for m,v in _em)+'</tbody></table></div>')
        _bf=[(f"إيه موديلات {_ar(B)} المتاحة عندكم؟",f"المتاح دلوقتي في مصر: {_nm}. العدد {_n(len(_ev))}، ويتغير مع كل عربية تنزل أو تتباع.")]+([(f"كام سعر عربيات {_ar(B)} في مصر؟",f"أسعار عربيات {_ar(B)} عند أفندينا موتورز في مصر {_ep} حسب الموديل والسنة والفئة. السعر النهائي بيتأكد على واتساب.")] if _ep else [])
    _landing(f"cars/{b}/",title,_bh,intro,cs,[(f"cars/{b}/",_ar(B))],rel+([(f"saudi/{b}/",f"سيارات {_ar(B)} في السعودية")] if 'sa' in mk else [])+[("saudi/","سيارات للبيع في السعودية"),("egypt/","سيارات للبيع في مصر")],hub=True,extra=_bx,faq=_bf)
    _landings.append((f"cars/{b}/",f"{_ar(B)} للبيع"))
    for m,v in models.items():
        M=v[0]["model"]; mk2=set().union(*[k["mk"] for k in v]); w2="مصر والسعودية" if mk2=={'eg','sa'} else ("السعودية" if 'sa' in mk2 else "مصر")
        yrs=sorted({k["year"] for k in v if k["year"]})
        yt=(f" {yrs[0]}" if len(yrs)==1 else (f" {yrs[0]}–{yrs[-1]}" if yrs else ""))
        _sa2=(w2=="السعودية"); _pt=_mprices(v,sa=_sa2); _both=(w2=="مصر والسعودية")
        _wt="مصر" if ('sa' in mk2 and 'eg' in mk2) else w2
        intro2=((f"سعر {_ar(B,M)}{yt} في {w2}: {_ptext(_pt,_both)}. " if _pt else "")
                +f"{_ar(B,M)} ({B} {M}) مستوردة من كوريا الجنوبية للبيع في {w2}: {_nav(len(v))} عند أفندينا موتورز بالصور والمواصفات والممشى ونتيجة الفحص. "
                +("السعر شامل التوصيل للرياض. " if _sa2 else "")+_stats(v,sa=_sa2,prices=not _pt)+" كلمنا على واتساب للسعر النهائي."+(" "+ALSO[M] if M in ALSO else ""))
        _yy=" و".join(str(y) for y in yrs[::-1][:2]) if len(yrs)>1 or len(v)<YEAR_MIN else ""
        _faq2=[(f"كام سعر {_ar(B,M)} {y} في {w2}؟",f"سعر {_ar(B,M)} {y} عند أفندينا موتورز {_ptext(pr,_both)}"+("، شامل التوصيل للرياض" if _sa2 else "")+f". المتاح دلوقتي {_n(len(g))} مستوردة من كوريا، والسعر النهائي بيتأكد على واتساب.") for y,g,pr in _yearrows(v,_sa2)[:3] if pr]
        _cw=" و".join(x for x in [("مستعملة" if any((k.get("km") or 0)>0 for k in v) else ""),("زيرو" if any(k.get("km")==0 for k in v) else "")] if x)
        _landing(f"cars/{b}/{m}/",(_latin(f"سعر {_ar(B,M)} {_yy} في {_wt}".replace("  "," ")+_from(v,'sa' if _sa2 else 'eg'),f"{B} {M}") if _pt else f"{_ar(B,M)}{yt} {_cw} للبيع في {_wt} — {B} {M}").replace("  "," "),
                 (f"سعر {_ar(B,M)} في {_wt} — {B} {M} {_cw} للبيع".replace("  "," ") if _pt else f"{_ar(B,M)} للبيع — {B} {M}"),intro2,v,
                 [(f"cars/{b}/",_ar(B)),(f"cars/{b}/{m}/",_ar(B,M))],[(u,t) for u,t in rel if u!=f"cars/{b}/{m}/"]+[(f"cars/{b}/",f"كل عربيات {_ar(B)}")]
                 +([(f"saudi/{b}/{m}/",_ar(B,M)+" للبيع في الرياض")] if 'sa' in mk2 else [])+_cmp_rel.get((b,m),[]),
                 canonical=(SITE+f"saudi/{b}/{m}/" if mk2=={'sa'} else None),faq=_faq2 or None,extra=_yeartable(v,_ar(B,M),sa=_sa2,base=f"{'saudi' if _sa2 else 'cars'}/{b}/{m}/"),
                 # the same model has a page in Saudi wording with riyal prices: tell Google which country each one is for
                 alt=({"ar-EG":SITE+f"cars/{b}/{m}/","ar-SA":SITE+f"saudi/{b}/{m}/","x-default":SITE+f"cars/{b}/{m}/"} if 'sa' in mk2 and mk2!={'sa'} else None))
        if not _sa2: _yearpages(v,b,m,B,M,False)
# ---- Saudi: a Riyadh page per model, an import-cost guide and a FAQ, in Saudi wording ----
_sa_cards=[k for k in _cards if 'sa' in k["mk"]]
_sa_brands=sorted({k["brand"] for k in _sa_cards})
SA_FAQ=[("هل السعر المعروض شامل الجمارك والضريبة والتوصيل؟","نعم. السعر اللي تشوفه بالريال شامل سعر السيارة في كوريا والشحن والجمارك وضريبة القيمة المضافة والتخليص والتوصيل لين الرياض."),
        ("وش الماركات اللي عندكم؟","متوفر عندنا حالياً: "+"، ".join(_ar(x) for x in _sa_brands)+"، ونقدر ندوّر لك على أي موديل ثاني في كوريا."),
        ("هل السيارات مفحوصة؟","كل سيارة معروضة بصورها والممشى ونتيجة الفحص، وأغلبها معها تقرير الفحص الكوري."),
        ("هل توصلون خارج الرياض؟","نعم، نوصّل لكل مدن المملكة: جدة، مكة، المدينة، الدمام، الخبر، الطائف، أبها، تبوك، القصيم، حائل وغيرها. والسعر المعروض شامل التوصيل لمدينتك."),
        ("كيف يكون الدفع؟","عرض حالياً: تدفع 50% عند التعاقد و50% الباقية عند وصول السيارة."),
        ("كيف أحجز أو أشوف السيارة؟","كلمنا واتساب على 966569634665+ أو زور معرضنا في الرياض: معارض القادسية، شارع وادي السرح، حي القادسية."),
        ("ما لقيت السيارة اللي أبيها، وش أسوي؟","اطلبها من نموذج الطلب في الموقع (الماركة والموديل والسنة والميزانية) ونبحث لك عنها في كوريا ونرسل لك الخيارات.")]
_sa_models=[]
for b,cs in sorted(_byb.items(),key=lambda x:-len(x[1])):
    for m in sorted({k["m"] for k in cs if k["m"] and 'sa' in k["mk"]}):
        v=[k for k in cs if k["m"]==m and 'sa' in k["mk"]]
        if not v: continue
        B,M=v[0]["brand"],v[0]["model"]
        yrs=sorted({k["year"] for k in v if k["year"]}); yt=(f" {yrs[0]}" if len(yrs)==1 else (f" {yrs[0]}–{yrs[-1]}" if yrs else ""))
        _sa_models.append((f"saudi/{b}/{m}/",f"{_ar(B,M)} للبيع في الرياض",B,M,yt,v,b,m))
for path,label,B,M,yt,v,b,m in _sa_models:
    _pt=_mprices(v,sa=True); yrs=sorted({k["year"] for k in v if k["year"]}); _yy=" و".join(str(y) for y in yrs[::-1][:2]) if len(yrs)>1 or len(v)<YEAR_MIN else ""
    intro=((f"سعر {_ar(B,M)}{yt} في السعودية {_ptext(_pt,False)} شامل الشحن والجمارك والضريبة والتوصيل للرياض. " if _pt else "")
           +f"تبي {_ar(B,M)} وارد كوريا ({B} {M})؟ عندنا {_ns(len(v))} مستوردة من كوريا الجنوبية، كل وحدة بصورها ومواصفاتها والممشى ونتيجة الفحص. "
           +("" if _pt else "السعر بالريال شامل الشحن والجمارك والضريبة والتوصيل للرياض، ")+"وتقدر تشوفها في معرضنا بالرياض أو تكلمنا واتساب. "+_stats(v,sa=True,prices=not _pt)+(" "+ALSO[M] if M in ALSO else ""))
    _faqm=[(f"كم سعر {_ar(B,M)} {y} في السعودية؟",f"سعر {_ar(B,M)} {y} عندنا {_ptext(pr,False)} شامل الجمارك والضريبة والتوصيل للرياض، ومتوفر الحين {_ns(len(g))} مستوردة من كوريا.") for y,g,pr in _yearrows(v,True)[:3] if pr]
    _egalso=any('eg' in k["mk"] for k in _byb.get(b,[]) if k["m"]==m)
    rel=[(u,t) for u,t,*_ in _sa_models if u!=path and _[0]==B][:8]+[("saudi/import-cost/","كم تكلفة استيراد سيارة من كوريا للسعودية؟"),("saudi/","كل السيارات في السعودية")]
    _landing(path,(_latin(f"سعر {_ar(B,M)} {_yy} في السعودية".replace("  "," ")+_from(v,'sa'),f"{B} {M}") if _pt else f"{_ar(B,M)} {B} {M}{yt} للبيع في الرياض — مستوردة من كوريا"),
             (f"سعر {_ar(B,M)} في السعودية — {B} {M} للبيع في الرياض" if _pt else f"{_ar(B,M)} للبيع في الرياض — {B} {M}"),intro,v,
             [("saudi/","السعودية"),(f"saudi/{b}/",_ar(B)),(path,_ar(B,M))],rel+[(f"saudi/{b}/",f"كل سيارات {_ar(B)} في السعودية")],faq=_faqm+SA_FAQ[:2]+SA_FAQ[5:6],sa=True,extra=_yeartable(v,_ar(B,M),sa=True,count=_ns,base=path),
             alt=({"ar-EG":SITE+f"cars/{b}/{m}/","ar-SA":SITE+path,"x-default":SITE+f"cars/{b}/{m}/"} if _egalso else None))
    _yearpages(v,b,m,B,M,True)
# a page per brand for Saudi buyers ("سيارات كيا وارد كوريا"), listing its models with their Riyadh prices
SA_CITIES=[("jeddah","جدة"),("makkah","مكة المكرمة"),("madinah","المدينة المنورة"),("dammam","الدمام"),("khobar","الخبر"),
           ("taif","الطائف"),("abha","أبها"),("tabuk","تبوك"),("buraydah","بريدة والقصيم"),("hail","حائل")]
_sa_bpages=[]
for b in sorted({x[6] for x in _sa_models}):
    ms=[x for x in _sa_models if x[6]==b]; B=ms[0][2]; cs=[k for x in ms for k in x[5]]
    path=f"saudi/{b}/"; _sa_bpages.append((path,f"سيارات {_ar(B)} وارد كوريا"))
    rows="".join(f'<tr><th><a href="{SITE}{u}" style="color:var(--acc)">{_h.escape(_ar(B,M))}</a></th><td>{_ns(len(v))}</td>'
                 f'<td>{_h.escape(next((t for l,t in _mprices(v,sa=True) if l=="السعودية"),"") or "عند التواصل")}</td></tr>' for u,_,_,M,_,v,_,_ in sorted(ms,key=lambda x:-len(x[5])))
    table=f'<h2>موديلات {_h.escape(_ar(B))} المتوفرة وأسعارها في السعودية</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>الموديل</th><th>المتوفر</th><th>السعر شامل التوصيل للرياض</th></tr></thead><tbody>{rows}</tbody></table></div>'
    _pt=_mprices(cs,sa=True); ptxt=next((t for l,t in _pt if l=="السعودية"),'')
    names="، ".join(_ar(B,x[3]) for x in sorted(ms,key=lambda x:-len(x[5]))[:6])
    intro=(f"سيارات {_ar(B)} وارد كوريا ({B}) للبيع في السعودية: {_ns(len(cs))} متوفرة الحين عند أفندينا موتورز في الرياض"+(f"، منها {names}" if names else "")+". "
           +(f"الأسعار {ptxt} شامل الشحن والجمارك والضريبة والتوصيل للرياض. " if ptxt else "السعر بالريال شامل الشحن والجمارك والضريبة والتوصيل للرياض. ")
           +"كل سيارة بصورها والممشى ونتيجة الفحص الكوري، وتقدر تشوفها في معرضنا (معارض القادسية، شارع وادي السرح) أو تكلمنا واتساب.")
    faq=[(f"وش موديلات {_ar(B)} المتوفرة عندكم في الرياض؟",f"المتوفر الحين: {names}. العدد {_ns(len(cs))}، ويتغير مع كل سيارة تنزل أو تنباع.")]+SA_FAQ[:2]
    _eg=any('eg' in k["mk"] for k in _byb.get(b,[]))
    _landing(path,f"سيارات {_ar(B)} للبيع في السعودية{_from(cs,'sa')} — {B} وارد كوريا",f"سيارات {_ar(B)} وارد كوريا للبيع في السعودية",intro,cs,
             [("saudi/","السعودية"),(path,_ar(B))],[(x[0],x[1]) for x in ms]+[(f"saudi/{sl}/",f"سيارات وارد كوريا في {nm}") for sl,nm in SA_CITIES]+[("saudi/import-cost/","استيراد سيارات من كوريا إلى السعودية"),("saudi/","كل السيارات في السعودية")],
             faq=faq,extra=table,sa=True,hub=True,alt=({"ar-EG":SITE+f"cars/{b}/","ar-SA":SITE+path,"x-default":SITE+f"cars/{b}/"} if _eg else None))
# a page per big Saudi city: the showroom is in Riyadh and the company delivers anywhere in the Kingdom (the owner
# confirmed this on 2026-12-28, and that the listed price covers delivery to the buyer's city). Each city shows a different slice of the cars so the pages are not copies of each other.
_sa_city_links=[(f"saudi/{sl}/",f"سيارات وارد كوريا في {nm}") for sl,nm in SA_CITIES]
_sa_pool=[k for k in _cards if 'sa' in k["mk"]]
if len(_sa_pool)>=20:
    _brows="".join(f'<tr><th><a href="{SITE}{u}" style="color:var(--acc)">{_h.escape(t.replace(" وارد كوريا",""))}</a></th><td>{_ns(len(cs_))}</td>'
                   f'<td>{_h.escape(next((x for l,x in _mprices(cs_,sa=True) if l=="السعودية"),"") or "عند التواصل")}</td></tr>'
                   for (u,t),cs_ in ((bt,[k for k in _sa_pool if f"saudi/{k['b']}/"==bt[0]]) for bt in _sa_bpages) if cs_)
    for _ci,(sl,nm) in enumerate(SA_CITIES):
        path=f"saudi/{sl}/"
        show=_hub(_sa_pool[_ci::len(SA_CITIES)],36)
        table=(f'<h2>الماركات المتوفرة للتوصيل إلى {_h.escape(nm)}</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>الماركة</th><th>المتوفر</th><th>السعر شامل التوصيل إلى {_h.escape(nm)}</th></tr></thead><tbody>{_brows}</tbody></table></div>'
               f'<h2>كيف توصلك السيارة في {_h.escape(nm)}؟</h2><ol style="line-height:1.9;padding-inline-start:1.2rem"><li>تختار السيارة من الموقع أو تطلب موديل معيّن ونبحث لك عنه في كوريا.</li>'
               f'<li>نرسل لك صورها وتقرير الفحص الكوري والسعر النهائي بالريال.</li><li>تتشحن من كوريا وتتخلّص جمركياً، وكل هذا داخل السعر.</li>'
               f'<li>نوصّلها لك إلى {_h.escape(nm)} والتوصيل داخل السعر، أو تستلمها من معرضنا في الرياض (معارض القادسية، شارع وادي السرح).</li></ol>')
        intro=(f"تدور سيارة وارد كوريا في {nm}؟ أفندينا موتورز معرضها في الرياض وتوصّل لكل مدن المملكة، ومنها {nm}. المتوفر الحين {_ns(len(_sa_pool))} من "
               +"، ".join(_ar(x) for x in sorted({k['brand'] for k in _sa_pool})[:8])+" وغيرها، كل سيارة بصورها والممشى ونتيجة الفحص الكوري. "
               f"السعر المعروض بالريال شامل الشحن من كوريا والجمارك والضريبة والتوصيل إلى {nm}، بدون أي مبلغ زيادة.")
        faq=[(f"هل توصلون السيارات إلى {nm}؟",f"نعم. معرضنا في الرياض ونوصّل لكل مدن المملكة ومنها {nm}، وتقدر كذلك تستلم السيارة من المعرض بنفسك."),
             (f"هل السعر المعروض شامل التوصيل إلى {nm}؟",f"نعم. السعر المعروض بالريال شامل سعر السيارة والشحن من كوريا والجمارك والضريبة والتوصيل إلى {nm}."),
             (f"هل أقدر أشوف السيارة قبل الشراء وأنا في {nm}؟","كل سيارة معروضة بصورها والممشى ونتيجة الفحص وأغلبها معها تقرير الفحص الكوري، ونرسل لك أي تفاصيل إضافية على الواتساب. ولو السيارة موجودة في معرض الرياض تقدر تزورها.")]+SA_FAQ[4:5]
        _landing(path,f"سيارات وارد كوريا للبيع في {nm} — السعر شامل التوصيل لمدينتك",f"سيارات وارد كوريا للبيع في {nm}",intro,show,
                 [("saudi/","السعودية"),(path,nm)],[x for x in _sa_city_links if x[0]!=path]+_sa_bpages[:8]+[("saudi/import-cost/","استيراد سيارات من كوريا إلى السعودية"),("saudi/","كل السيارات في السعودية")],
                 faq=faq,extra=table,sa=True,allcards=_sa_pool,morehref=SITE+"?mk=sa#cars")
else: _sa_city_links=[]
# guide page
_ex,_seen=[],set()
for k in _sa_cards:
    if k["psa"] and k["psa"]!="السعر عند التواصل" and (k["b"],k["m"]) not in _seen: _seen.add((k["b"],k["m"])); _ex.append(k)
_ex=_ex[:10]
_rows="".join(f'<tr><td><a href="{_h.escape(k["url"])}">{_h.escape(k["t"])}</a></td><td>{_h.escape(k["psa"].replace("السعودية: ",""))}</td></tr>' for k in _ex)
_guide=('<section class="guide">'
  '<p>لما تستورد سيارة من كوريا الجنوبية للسعودية، السعر النهائي ما هو سعر السيارة بس. هذي البنود اللي تدخل في الحساب:</p><ol>'
  '<li><b>سعر السيارة في كوريا</b>: يكون بالوون الكوري ويتحول للدولار حسب سعر الصرف يوم الشراء.</li>'
  '<li><b>الشحن البحري</b>: من ميناء في كوريا لين ميناء العقبة.</li>'
  '<li><b>الجمارك السعودية</b>: 5% على السيارات.</li>'
  '<li><b>ضريبة القيمة المضافة</b>: 15%.</li>'
  '<li><b>النقل البري والتخليص</b>: من العقبة لين السعودية وتخليص الأوراق.</li>'
  '<li><b>التوصيل</b>: لين الرياض.</li></ol>'
  '<p>في أفندينا موتورز نحسب لك كل هذا مقدماً: <b>السعر المعروض بالريال على كل سيارة شامل كل البنود اللي فوق لين الرياض</b>، فما تتفاجأ بأي مبلغ زيادة.</p>'
  +(('<h2>أمثلة من سياراتنا المتوفرة الحين</h2><table><thead><tr><th>السيارة</th><th>السعر شامل كل شي لين الرياض</th></tr></thead><tbody>'+_rows+'</tbody></table>') if _rows else '')+
  '<h2>ليش كوريا؟</h2><p>السيارات الكورية المستعملة (الفئات الكورية الداخلية) تكون غالباً ممشاها قليل ومواصفاتها عالية، وأغلب السيارات عندنا معها تقرير الفحص الكوري، فتعرف حالة السيارة قبل ما تشتريها.</p>'
  '</section>')
_landing("saudi/import-cost/","استيراد سيارات من كوريا إلى السعودية: كم التكلفة؟ الجمارك والشحن والتوصيل للرياض",
         "استيراد سيارات من كوريا إلى السعودية: كم التكلفة؟",
         "دليل مختصر: وش البنود اللي تدخل في سعر السيارة المستوردة من كوريا للسعودية (الشحن، الجمارك 5%، الضريبة 15%، التخليص، التوصيل للرياض)، مع أسعار حقيقية من سياراتنا المتوفرة.",
         [],[("saudi/","السعودية"),("saudi/import-cost/","تكلفة الاستيراد")],[(u,t) for u,t,*_ in _sa_models][:12]+[("saudi/","كل السيارات في السعودية")],faq=SA_FAQ,extra=_guide,sa=True)
if _byb:
    _bl=[(f"cars/{b}/",f"{_ar(cs[0]['brand'])} ({_n(len(cs))})") for b,cs in sorted(_byb.items(),key=lambda x:-len(x[1]))]
    _landing("cars/","كل ماركات العربيات المتاحة للبيع — مستوردة من كوريا لمصر والسعودية","كل الماركات المتاحة",
             f"كل العربيات المتاحة دلوقتي عند أفندينا موتورز مرتبة بالماركة: {len(_byb)} ماركة و{_n(len(_cards))} مستوردة من كوريا الجنوبية بالصور والمواصفات. اختار الماركة وبعدها الموديل، وكلمنا على واتساب للسعر النهائي.",
             _cards,[("cars/","كل الماركات")],_bl+[("cars/compare/","مقارنات بين الموديلات"),("saudi/","سيارات للبيع في السعودية"),("egypt/","سيارات للبيع في مصر")],hub=True)
    _landings.append(("cars/","كل الماركات المتاحة"))
_landings.append(("saudi/import-cost/","تكلفة استيراد سيارة من كوريا للسعودية"))
# ---- pages by kind and by budget: what people search before they know which model they want ----
# ("سيارات 7 ركاب", "سيارات هايبرد", "سيارات تحت 150 ألف ريال"). One page per kind and country, built only from the
# cars on show; a kind with fewer than TYPE_MIN cars in a country gets no page there.
TYPE_MIN=4; TYPE_CAP=60
def _pm(k,code):
    """a card's price in one market: (price, currency) or None"""
    _p=k.get("pr") or {}; a=_p.get(code) or _p.get("any")
    if not a or code not in k["mk"] or a[0] is None: return None
    return a if _p.get(code) or ((a[1]=="SAR")==(code=='sa')) else None
_iszero=lambda k:k.get("km")==0 or " زيرو " in k["t"].split(" — ")[0]+" "
TYPES=[("suv","SUV","عربيات SUV","سيارات جيب (SUV)","bd=suv",lambda k:k.get("body")=="suv"),
       ("sedan","سيدان","عربيات سيدان","سيارات سيدان","bd=sedan",lambda k:k.get("body")=="sedan"),
       ("7-seats","7 راكب","عربيات 7 راكب","سيارات عائلية 7 ركاب","s=7,8,9,11,15",lambda k:isinstance(k.get("seats"),(int,float)) and k["seats"]>=7),
       ("hybrid","هايبرد","عربيات هايبرد","سيارات هايبرد","f=hybrid",lambda k:k.get("fuel")=="hybrid"),
       ("zero","زيرو","عربيات زيرو","سيارات زيرو (جديدة)","ck=zero",_iszero),
       ("low-km","ممشى قليل","عربيات ممشى قليل (أقل من 20 ألف كم)","سيارات قليلة الممشى (أقل من 20 ألف كم)","k2=20000",lambda k:isinstance(k.get("km"),(int,float)) and 0<k["km"]<=20000)]
BUDGETS={"SAR":[100000,150000,200000,300000],"EGP":[1500000,2000000,3000000,4000000],"USD":[20000,25000,30000,40000,50000]}
def _short(n): return (f"{n/1000000:g} مليون" if n>=1000000 else f"{n//1000} ألف")
def _offers_page():
    """/offers/: every car whose price dropped (the same cars the showroom's "▼ السعر نزل" filter shows), newest drop first.
    The owner's "Afandina offers" section (2027-01-02): a price lower than before IS the offer, so no extra field."""
    v=[k for k in _cards if k.get("drop")]
    if not v: return None
    v.sort(key=lambda k:-(k.get("year") or 0))
    n=len(v); eg=sum(1 for k in v if 'eg' in k["mk"]); sa=sum(1 for k in v if 'sa' in k["mk"])
    title=f"عروض أفندينا: {_n(n)} نزل سعرها"; h1="عروض أفندينا — عربيات نزل سعرها"
    intro=(f"{_nav(n)} نزل سعرها عن أول ما اتعرضت، والسعر القديم والجديد مكتوبين على كل واحدة. "+(f"{_n(eg)} منهم لمصر و{_n(sa)} للسعودية. " if eg and sa else "")
           +"العرض على العربية نفسها: أول ما تتحجز بيختفي. ولو عملت حساب وطلبت تنبيه على عربية، بنبعتلك إيميل أول ما سعرها ينزل.")
    faq=[("العروض دي لحد إمتى؟","كل عربية واحدة بس، فالعرض بيفضل لحد ما تتحجز. مفيش تاريخ انتهاء."),("إزاي أعرف لو سعر عربية نزل؟","اعمل حساب على الموقع، وافتح العربية ودوس «بلّغني لو السعر نزل بالإيميل»."),("السعر القديم ده كان سعركم فعلاً؟","أيوه، ده السعر اللي كانت معروضة بيه عندنا قبل آخر تغيير، محسوب بنفس طريقة السعر الحالي.")]
    _landing("offers/",title,h1,intro,v,[("offers/","عروض أفندينا")],[("egypt/","سيارات للبيع في مصر"),("saudi/","سيارات للبيع في السعودية"),("advisor/","رشّحلي عربية")],faq=faq,alert=False,morehref=SITE+"?drop=1#cars",extra='<p class="intro" style="margin:.4rem 0 0"><a href="'+SITE+'?drop=1#cars" style="color:var(--acc)">شوف العروض جوه المعرض بالفلاتر والأسعار بعملتك ←</a></p>')
    return "offers/"
def _type_pages():
    made={}
    for code,base,where in (('eg','egypt/',"مصر"),('sa','saudi/',"السعودية")):
        sa=(code=='sa'); pool=[k for k in _cards if code in k["mk"]]
        if not pool: continue
        N=_ns if sa else _n; car="سيارة" if sa else "عربية"
        defs=[(slug,short,(t_sa if sa else t_eg),q,[k for k in pool if fn(k)],None) for slug,short,t_eg,t_sa,q,fn in TYPES]
        curs=__import__('collections').Counter(p[1] for p in (_pm(k,code) for k in pool) if p)
        cur=curs.most_common(1)[0][0] if curs else None
        for lim in BUDGETS.get(cur,[]):
            v=sorted([k for k in pool if (_pm(k,code) or (0,''))[1]==cur and _pm(k,code)[0]<=lim],key=lambda k:-_pm(k,code)[0])
            name=("سيارات" if sa else "عربيات")+f" تحت {_short(lim)} "+{"SAR":"ريال","EGP":"جنيه","USD":"دولار"}.get(cur,cur)
            defs.append((f"under-{lim}",f"تحت {_short(lim)}",name,f"p2={lim}",v,lim))
        defs=[d for d in defs if len(d[4])>=TYPE_MIN]
        for slug,short,name,q,v,lim in defs:
            path=f"{base}{slug}/"; made.setdefault(slug,{})[code]=path
        for slug,short,name,q,v,lim in defs:
            path=f"{base}{slug}/"
            pt=_mprices(v,sa=sa); ptxt=next((t for l,t in pt if l==where),'')
            byM={}
            for k in v:
                if k["m"]: byM.setdefault((k["b"],k["m"]),[]).append(k)
            top=sorted(byM.items(),key=lambda x:-len(x[1]))
            names="، ".join(_ar(g[0]["brand"],g[0]["model"]) for _,g in top[:6])
            mbase='saudi' if sa else 'cars'
            rows="".join(f'<tr><th><a href="{SITE}{mbase}/{b}/{m}/" style="color:var(--acc)">{_h.escape(_ar(g[0]["brand"],g[0]["model"]))}</a></th><td>{N(len(g))}</td>'
                         f'<td>{_h.escape(next((t for l,t in _mprices(g,sa=sa) if l==where),"") or "عند التواصل")}</td></tr>' for (b,m),g in top[:14])
            table=(f'<h2>{_h.escape(name)}: الموديلات المتاحة وأسعارها</h2><div style="overflow-x:auto"><table class="yp"><thead><tr><th>الموديل</th><th>المتاح</th><th>السعر في {where}</th></tr></thead><tbody>{rows}</tbody></table></div>') if rows else ''
            if sa:
                title=f"{name} وارد كوريا للبيع في الرياض والسعودية"
                h1=f"{name} للبيع في السعودية"
                intro=(f"{name} مستوردة من كوريا الجنوبية: {N(len(v))} متوفرة الحين عند أفندينا موتورز"+(f"، منها {names}" if names else "")+". "
                       +(f"الأسعار {ptxt} شامل الشحن والجمارك والضريبة والتوصيل للرياض. " if ptxt else "")+"كل سيارة بصورها والممشى ونتيجة الفحص، وتقدر تشوفها في معرضنا بالرياض أو تكلمنا واتساب.")
            else:
                title=f"{name} للبيع في مصر"+(_from(v,'eg') if lim is None else '')+" — مستوردة من كوريا"
                h1=f"{name} للبيع في مصر"
                intro=(f"{name} مستوردة من كوريا الجنوبية: {N(len(v))} متاحة دلوقتي عند أفندينا موتورز"+(f"، منها {names}" if names else "")+". "
                       +(f"الأسعار {ptxt}. " if ptxt else "")+"كل عربية بصورها والممشى ونتيجة الفحص، وكلمنا على واتساب للسعر النهائي.")
            faq=[]
            lo=min((k for k in v if _pm(k,code) and _pm(k,code)[1]==cur),key=lambda k:_pm(k,code)[0],default=None)
            if lo and lim is None:
                faq.append((("كم سعر أرخص " if sa else "كام سعر أرخص ")+f"{car} {short} "+("عندكم؟" if sa else "عندكم؟"),
                            f"أرخص {car} {short} "+("متوفرة الحين" if sa else "متاحة دلوقتي")+f" {_ar(lo['brand'],lo['model'])} {lo['year'] or ''} بسعر {int(_pm(lo,code)[0]):,} {CUR.get(cur,cur)}"+("، شامل التوصيل للرياض." if sa else ".")))
            if names: faq.append(((f"وش الموديلات المتوفرة من {name}؟" if sa else f"إيه الموديلات المتاحة من {name}؟"),f"{'المتوفر الحين' if sa else 'المتاح دلوقتي'}: {names}. العدد {N(len(v))}، ويتغير مع كل {car} تنزل أو تنباع."))
            others=[(f"{base}{s2}/",n2) for s2,_,n2,_,_,_ in defs if s2!=slug]
            show=v[:TYPE_CAP] if lim is not None else _hub(v,TYPE_CAP)
            _landing(path,title,h1,intro,show,[(base,"السعودية" if sa else "مصر"),(path,short)],others+[(base,f"كل السيارات في {where}" if sa else f"كل العربيات في {where}")],
                     faq=(faq+(SA_FAQ[:1] if sa else [])) or None,extra=table,sa=sa,allcards=v,morehref=SITE+"?mk="+code+"&"+q+"#cars",
                     alt=({"ar-EG":SITE+made[slug]['eg'],"ar-SA":SITE+made[slug]['sa'],"x-default":SITE+made[slug]['eg']} if len(made.get(slug,{}))==2 else None))
            _landings.append((path,f"{name} في {where}"))
_type_pages()
_cc={"ar-SA":SITE+"saudi/","ar-EG":SITE+"egypt/"} if all(any(x in k["mk"] for k in _cards) for x in ('sa','eg')) else None
for code,path,where,extra in (('sa','saudi/',"السعودية","الأسعار شامل الشحن من كوريا والجمارك والتوصيل للرياض، ومعرضنا في الرياض (معارض القادسية، شارع وادي السرح). "),
                              ('eg','egypt/',"مصر","معارضنا في العاشر من رمضان (سكاي دجلة مول) ومدينة نصر. ")):
    cs=[k for k in _cards if code in k["mk"]]
    if not cs: continue
    brands=sorted({k["brand"] for k in cs})
    intro=(f"سيارات مستوردة من كوريا الجنوبية للبيع في {where}: {_n(len(cs))} متاحة دلوقتي من "+"، ".join(_ar(x) for x in brands)+". "
           +extra+"كل عربية بصورها ومواصفاتها والممشى ونتيجة الفحص، وتقدر تطلب أي عربية مش موجودة ونجيبها لك.")
    if code=='sa':
        intro=(f"سيارات وارد كوريا (مستوردة من كوريا الجنوبية) للبيع في السعودية: {_ns(len(cs))} متوفرة الحين من "+"، ".join(_ar(x) for x in brands)+". "
               "الأسعار بالريال شامل الشحن والجمارك والضريبة والتوصيل للرياض، ومعرضنا في الرياض (معارض القادسية، شارع وادي السرح). كل سيارة بصورها ومواصفاتها والممشى ونتيجة الفحص، وتقدر تطلب أي سيارة مو موجودة ونجيبها لك.")
        _landing(path,"سيارات وارد كوريا للبيع في الرياض والسعودية — السعر شامل الجمارك والتوصيل","سيارات وارد كوريا للبيع في السعودية",intro,cs,[(path,"سيارات للبيع في السعودية")],
                 _sa_bpages+_sa_city_links+[(u,t) for u,t,*_ in _sa_models]+[("saudi/import-cost/","استيراد سيارات من كوريا إلى السعودية: كم التكلفة؟")]+[(u,t) for u,t in _landings if not u.startswith('saudi/') or u.count('/')==2 and u!="saudi/import-cost/"],faq=SA_FAQ,sa=True,hub=True,alt=_cc)
    else:
        _landing(path,f"سيارات للبيع في {where} — مستوردة من كوريا",f"سيارات مستوردة من كوريا للبيع في {where}",intro,cs,[(path,f"سيارات للبيع في {where}")],
             [(u,t) for u,t in _landings],hub=True,alt=_cc)
    _landings.append((path,f"سيارات للبيع في {where}"))
# ---- English pages for Saudi Arabia, the ads catalogue and the page of sold cars (tools/more.py) ----
for _d in ('en','sold','feed'):
    if os.path.isdir(os.path.join(repo,_d)): _sh.rmtree(os.path.join(repo,_d))
def _own(q):
    """a list page that stands for itself (some pages under cars/ only point at their Saudi twin)"""
    try: _m=re.search(r'<link rel="canonical" href="([^"]+)"',open(os.path.join(repo,q,'index.html'),encoding='utf-8').read(4000))
    except OSError: return False
    return bool(_m) and _m.group(1)==SITE+q
try:
    for _u,_d0 in _more.en_site(repo,SITE,_cards,_own): urls.append(_u); _lastmod[_u]=_d0
except Exception as _e: print('WARN: English pages skipped:',_e,file=sys.stderr)
try: print('ads catalogue lines:',_more.feeds(repo,SITE,_feed),file=sys.stderr)
except Exception as _e: print('WARN: ads catalogue skipped:',_e,file=sys.stderr)
# the car adviser: a page where a visitor writes what he needs, and the list of cars it chooses from
try:
    _anames=sorted({('b',b,AR_BRAND.get(b) or '') for b in {r[1] for r in _adv if r} if b}|{('m',m,AR_MODEL.get(m) or '') for m in {r[2] for r in _adv if r} if m})
    _pu=_advisor.write(repo,SITE,_adv,[list(x) for x in _anames],bool(_soldcards)); urls.append(_pu); _lastmod[_pu]=__import__('datetime').date.today().isoformat()
except Exception as _e: print('WARN: adviser page skipped:',_e,file=sys.stderr)
# the equipment section: its own list in the dashboard (state.equip), its own pages, never among the cars
_EQUIP=[]
try:
    import equip as _equip
    _EQUIP=json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>',open(src,encoding='utf-8').read(),re.S).group(1).replace('\\u003c','<')).get('equip') or []
    for _pu,_pd in _equip.write(repo,SITE,_EQUIP,bool(_soldcards),{'small':_small,'lighter':_lighter,'dims':_dims}): urls.append(_pu); _lastmod[_pu]=_pd
except Exception as _e: print('WARN: equipment pages skipped:',_e,file=sys.stderr)
try:
    import parts as _parts
    _pu=_parts.write(repo,SITE,bool(_soldcards)); urls.append(_pu); _lastmod[_pu]="2026-12-31"
except Exception as _e: print('WARN: parts page skipped:',_e,file=sys.stderr)
# a page per trim family ("مرسيدس E200", "بي ام 520i", "كيا سورينتو X-Line") where 4 or more are on show: searched by that name
# (Search Console, 2 Jan 2027: "glc 300", "e200", "sportage xline", "520i"), and no page answered
import re as _re2
def _trimkey(tr):
    """the family of a trim name: 'E200 Avantgarde' -> 'E200', 'GLC 300 4MATIC' and 'GLC300 Coupe' -> 'GLC 300', '520i M Sport' -> '520i',
    'xDrive40i M Sport' -> 'xDrive40i', 'AMG GLC43' -> 'AMG GLC 43', 'S450L 4MATIC' -> 'S450', '1.6T Gravity' -> 'Gravity'"""
    s=_re2.sub(r'\s+',' ',str(tr or '')).strip()
    if not s: return ''
    NAMES=r'X-?\s?Line|GT-?\s?Line|Signature|Gravity|Prestige|Inspiration|Noblesse|Calligraphy|Platinum|Limited|Avantgarde|Exclusive|Premium|Trendy|Modern|Luxury|Ultimate|Royal|Supreme'
    m=_re2.match(r'^(AMG\s+|Maybach\s+)?(?:M\s+)?(?:(xDrive|sDrive)\s?)?([A-Z]{1,3})?\s?(\d{2,3})(?:L(?![a-z]))?([a-z]{1,2})?\b',s,_re2.I)
    if m and (m.group(3) or m.group(2) or m.group(5)) and len(m.group(4))==(2 if m.group(1) and m.group(1).strip().upper()=='AMG' else 3) or (m and m.group(2)):
        pre=(m.group(1) or '').strip(); dr=m.group(2) or ''; let=(m.group(3) or '').upper(); num=m.group(4); suf=(m.group(5) or '').lower()
        if dr: k=dr[0].lower()+dr[1:]+num+suf
        else: k=(let+(' ' if let and len(let)>=2 else '')+num+suf).strip()
        return (pre.title() if pre.lower()=='maybach' else pre.upper())+' '+k if pre else k
    m=_re2.search(r'(?<![A-Za-z])('+NAMES+r')(?![a-z])',s,_re2.I)
    if not m: return ''
    k=m.group(1); k=_re2.sub(r'^x-?\s?line$','X-Line',k,flags=_re2.I); k=_re2.sub(r'^gt-?\s?line$','GT-Line',k,flags=_re2.I)
    return k[0].upper()+k[1:].lower() if '-' not in k else k
_trimpages=[]
for sa in (False,True):
    code='sa' if sa else 'eg'; base='saudi' if sa else 'cars'; N=_ns if sa else _n; where="السعودية" if sa else "مصر"
    fam={}
    for k in _cards:
        if code not in k["mk"] or not k["m"]: continue
        tk=_trimkey(k.get("trim"))
        if tk: fam.setdefault((k["b"],k["m"],tk),[]).append(k)
    for (b,m,tk),v in sorted(fam.items(),key=lambda x:-len(x[1])):
        if len(v)<4 or (not sa and not any(_pm(k,'eg') for k in v)): continue
        B,M=v[0]["brand"],v[0]["model"]; slug=_re2.sub(r'[^a-z0-9]+','-',tk.lower()).strip('-'); path=f"{base}/{b}/{m}/{slug}/"
        if not slug or path in {x[0] for x in _trimpages} or _re2.fullmatch(r'\d{4}',slug): continue
        yrs=sorted({k["year"] for k in v if k["year"]}); _yy=(f"{yrs[0]}–{yrs[-1]}" if len(yrs)>1 else (str(yrs[0]) if yrs else ""))
        nm=f"{_ar(B,M)} {tk}"; pt=_mprices(v,sa=sa); ptxt=next((x for l,x in pt if l==where),'')
        title=_latin(f"سعر {nm} في {where}"+_from(v,code),f"{B} {M} {tk}")
        h1=f"سعر {nm} في {where} — {B} {M} {tk} للبيع"
        intro=((f"تبي {nm} وارد كوريا؟ عندنا {N(len(v))} فئة {tk} من {_ar(B,M)}" if sa else f"عايز {nm}؟ عندنا {N(len(v))} فئة {tk} من {_ar(B,M)}")+(f" موديل {_yy}" if _yy else "")+" مستوردة من كوريا الجنوبية، كل وحدة بصورها ومواصفاتها والممشى ونتيجة الفحص. "
               +(f"السعر {ptxt}"+(" شامل الشحن والجمارك والضريبة والتوصيل للرياض. " if sa else ". ") if ptxt else "")+_stats(v,sa=sa,prices=not pt)+(" "+ALSO[M] if M in ALSO else ""))
        faq=[(f"{'وش الفرق' if sa else 'إيه الفرق'} بين {tk} وباقي فئات {_ar(B,M)}؟",f"{tk} فئة من {_ar(B,M)} ({B} {M}) بتجهيزات ومحرك مختلفين عن الفئات التانية. كل سيارة في الصفحة دي مكتوب فيها الفئة كاملة والمواصفات، وتقدر تقارن مع صفحة {_ar(B,M)} الرئيسية.")]
        rel=[(f"{base}/{b}/{m}/",f"كل {_ar(B,M)} في {where}"),(f"{base}/{b}/",f"كل سيارات {_ar(B)} في {where}"),(("saudi/" if sa else "egypt/"),f"كل السيارات في {where}")]
        _landing(path,title,h1,intro,v,[(("saudi/" if sa else "cars/"),where if sa else "الماركات"),(f"{base}/{b}/{m}/",_ar(B,M)),(path,tk)],rel,sa=sa,faq=faq,extra='')
        _trimpages.append((path,nm,b,m,sa))
print(f"trim pages: {len(_trimpages)}",file=sys.stderr)
try:
    _op=_offers_page()
    if _op: urls.append(SITE+_op); _lastmod[SITE+_op]=str(_dt0.date.today())
except Exception as _e: print('WARN: offers page skipped:',_e,file=sys.stderr)
try:
    os.makedirs(os.path.join(repo,'store'),exist_ok=True)
    json.dump({'day':str(_dt0.date.today()),'drops':[d for d in _DROPS if d.get('eg') or d.get('sa')]},open(os.path.join(repo,'store','drops.json'),'w',encoding='utf-8'),ensure_ascii=False)
except Exception as _e: print('WARN: drops file skipped:',_e,file=sys.stderr)
try:
    import acct_pages as _acct
    for _pu in _acct.write(repo,SITE,bool(_soldcards)): urls.append(_pu); _lastmod[_pu]="2026-12-31"
except Exception as _e: print('WARN: account pages skipped:',_e,file=sys.stderr)
try: print('language links made mutual on',_more.fix_hreflang(repo,SITE),'pages',file=sys.stderr)
except Exception as _e: print('WARN: language links not checked:',_e,file=sys.stderr)
_soldcards.sort(key=lambda x:x['d'],reverse=True)
_sold7=sum(1 for x in _soldcards if x['d']>=(_dt.date.today()-_dt.timedelta(days=7)).isoformat())
if _soldcards:
    _more.sold_page(repo,SITE,_soldcards,_sold7,':root{--bg:#F3F5F7;--card:#fff;--fg:#0B1E28;--mut:#4F6370;--line:#DDE3E8;--acc:#D2241F;--navy:#002838;--gold:#F0C56A}@media (prefers-color-scheme:dark){:root{--bg:#0B1419;--card:#13212A;--fg:#E8EEF2;--mut:#9DB0BC;--line:#22343F;color-scheme:dark}}')
    urls.append(SITE+'sold/'); _lastmod[SITE+'sold/']=_soldcards[0]['d']
today=_dt.date.today().isoformat()
# the day the pages' own layout and wording last changed for every car and list page at once: a page is at least
# this new, even if its car was added earlier (search engines use the date to decide what to read again)
_TPL="2026-12-31"
_lastmod[SITE]=max([v for v in _lastmod.values() if v]+[today])
open(os.path.join(repo,'sitemap.xml'),'w',encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'+"".join(f"  <url><loc>{_h.escape(u)}</loc><lastmod>{max(_lastmod.get(u) or today,_TPL)}</lastmod>{''.join('<image:image><image:loc>'+SITE+'assets/cars/'+_i+'.webp</image:loc></image:image>' for _i in _simg.get(u,[]))}</url>\n" for u in dict.fromkeys(urls))+'</urlset>\n')
def _write_redirects():
    """A sold car's page, or a list page that emptied, sends its visitors (and Google) to the nearest page that is
    still there instead of a "not found". store/gone.txt remembers them: "<old page> <page to go to>", newest last.
    store/redirects is the rule file Cloudflare reads (tools/cf_publish.sh puts it in place; at most 2,000 rules).
    302, not 301: a reserved car can come back to its old address."""
    gf=os.path.join(repo,'store','gone.txt'); gone={}
    if os.path.exists(gf):
        for l in open(gf,encoding='utf-8'):
            a=l.split()
            if a: gone[a[0]]=a[1] if len(a)>1 else ''
    there=lambda q: os.path.exists(os.path.join(repo,q,'index.html'))
    for q,t in sorted(_before.items()):
        if not there(q): gone.pop(q,None); gone[q]=t
    gone={q:t for q,t in gone.items() if re.fullmatch(r'[A-Za-z0-9/_-]+/',q) and not there(q)}
    keep=list(gone.items())[-1900:]; out=[]
    for q,t in keep:
        while t and not there(t): t=t.rstrip('/').rpartition('/')[0]; t=t+'/' if t else ''
        if t in ('cars/',''): t='saudi/' if q.startswith('saudi/') else ''
        out.append('/'+q+' /'+t+('#sold' if t and q.startswith('car/') else ('#cars' if not t else ''))+' 302\n')
    os.makedirs(os.path.join(repo,'store'),exist_ok=True)
    open(gf,'w',encoding='utf-8').write(''.join((q+' '+t).strip()+'\n' for q,t in keep))
    open(os.path.join(repo,'store','redirects'),'w',encoding='utf-8').write(''.join(out))
_write_redirects()
open(os.path.join(repo,'robots.txt'),'w').write("User-agent: *\nAllow: /\nSitemap: "+SITE+"sitemap.xml\n")
ld={"@context":"https://schema.org","@graph":[{"@type":"AutoDealer","name":"أفندينا موتورز — AFANDINA MOTORS","url":SITE,"logo":SITE+"assets/logo.png","image":SITE+"assets/og-cover.jpg",
  "telephone":["+201113298457","+966569634665"],
  "address":[{"@type":"PostalAddress","streetAddress":"سكاي دجلة مول","addressLocality":"العاشر من رمضان","addressCountry":"EG"},
             {"@type":"PostalAddress","streetAddress":"عمارة اللؤلؤة رقم 4، شارع المهندسين العسكريين، متفرع من شارع الطيران","addressLocality":"مدينة نصر، القاهرة","addressCountry":"EG"},
             {"@type":"PostalAddress","streetAddress":"معارض القادسية، شارع وادي السرح","addressLocality":"الرياض","addressCountry":"SA"}],
  "sameAs":["https://www.facebook.com/share/1DxkQSqzT5/","https://www.instagram.com/afandina.motors","https://www.tiktok.com/@afandinamotors2024","https://youtube.com/@afandinamotors"]},
  {"@type":"ItemList","name":"السيارات المتاحة","itemListElement":[{"@type":"ListItem","position":i+1,"url":it["url"],"name":it["name"]} for i,it in enumerate(items[:40])]}]}
ldjs=json.dumps(ld,ensure_ascii=False).replace('<','\\u003c')
idx=open(os.path.join(repo,'index.html'),encoding='utf-8').read()
idx=idx.replace('</head>','<script type="application/ld+json">'+ldjs+'</script></head>',1)
# home title/description with the words people search ("عربيات/سيارات كورية مستعملة وزيرو للبيع")
idx=re.sub(r'<title>[^<]*</title>','<title>أفندينا موتورز | سيارات كورية مستعملة وزيرو للبيع في مصر والسعودية</title>',idx,count=1)
idx=re.sub(r'(<meta name="description" content=")[^"]*"',lambda m:m.group(1)+_h.escape(f"معرض أفندينا موتورز: {len(items)} سيارة كورية مستعملة وزيرو مفحوصة للبيع في مصر (مدينة نصر والعاشر من رمضان) والسعودية (الرياض) — كيا، هيونداي، جينيسيس، مرسيدس وغيرها، بالصور والممشى ونتيجة الفحص. تواصل على واتساب.")+'"',idx,count=1)
_soldline=('<a class="hstrip sd" href="sold/"><span>'+_h.escape(("عربية واحدة اتباعت" if _sold7==1 else ("عربيتين اتباعوا" if _sold7==2 else f"{_n(_sold7)} اتباعت"))+" في آخر 7 أيام")+'</span><span style="font-weight:600;text-decoration:underline">شوف اللي اتباع</span></a>') if _sold7 else ''
# plain links to every car page, so search engines find them without running the app
_links="".join(f'<li><a href="car/{_h.escape(u.rsplit("/",2)[1])}/">{_h.escape(t)}</a></li>' for u,t in _seo_links)
# the country, brand and budget pages, folded at the foot of the page. (Until 2027-01-01 this was put before the first
# "</body>" of the file, which sits inside a dashboard function that is emptied later: the home page linked to none of them.)
_hg=[("سيارات للبيع في مصر",[x for x in _landings if x[0].startswith('egypt/')]),
     ("ماركات وارد كوريا",[x for x in _landings if x[0].startswith('cars/')]),
     ("سيارات للبيع في السعودية",[x for x in _landings if x[0].startswith('saudi/')]+_sa_bpages+_sa_city_links)]
_hl="".join(f'<h3>{_h.escape(g)}</h3><p>'+"".join(f'<a href="{_h.escape(u)}">{_h.escape(x)}</a>' for u,x in dict(ls).items())+'</p>' for g,ls in _hg if ls)
# two strips at the top of the showroom (owner, 2027-01-02): the offers (cars whose price dropped) and, on phones, where the
# header shows the adviser as a star only, a line that says what it is
_ndrop=sum(1 for k in _cards if k.get("drop"))
# On a phone the three lines (offers, adviser, sold this week) share one slot and take turns every 4 s, so the
# showroom starts one screen sooner (2 Jan 2027, the owner found the phone page crowded); on a wider screen they stack.
_strips=('<style>.hstrip{display:flex;align-items:center;justify-content:center;gap:.5em;flex-wrap:wrap;margin:0 0 12px;padding:.6rem .9rem;border-radius:12px;font-weight:700;text-decoration:none;text-align:center;min-height:44px}'
         '.hstrip.of{background:#FDECEA;border:1px solid #E7A39B;color:#5B1410}.hstrip.of s{opacity:.6;font-weight:500}.hstrip.ai{background:var(--hero-bg,#00202E);color:#F1CB72;border:1px solid #2B4A5A}.hstrip.ai small{color:#CFE0E8;font-weight:500}.hstrip.sd{background:#FFF6E0;border:1px solid #E9C46A;color:#2A1E04}'
         '@media (min-width:601px){.hstrip.ai{display:none}}'
         '@media (max-width:600px){.hrot{display:grid;margin:0 0 10px}.hrot>.hstrip{grid-area:1/1;margin:0;font-size:.92rem;padding:.5rem .8rem;min-height:40px;gap:.4em}.hrot>.hstrip>span:last-child,.hrot>.hstrip small{display:none}.hrot>.hstrip>span:first-child::after{content:" ←";opacity:.7}'
         '.hrot[data-n="2"]>.hstrip,.hrot[data-n="3"]>.hstrip{animation:hrot var(--hrot-t,12s) infinite;opacity:0;visibility:hidden}'
         '.hrot[data-n="2"]>.hstrip{--hrot-t:8s}.hrot>.hstrip:nth-child(2){animation-delay:-8s}.hrot[data-n="2"]>.hstrip:nth-child(2){animation-delay:-4s}.hrot>.hstrip:nth-child(3){animation-delay:-4s}'
         '@keyframes hrot{0%,30%{opacity:1;visibility:visible}34%,100%{opacity:0;visibility:hidden}}'
         '@media (prefers-reduced-motion:reduce){.hrot>.hstrip{animation:none!important;visibility:visible;opacity:1}.hrot>.hstrip:not(:first-child){display:none}}'
         '.hero h1{font-size:1.2rem}.stat b{font-size:1.35rem}.stat span{font-size:.78rem}'
         '#fBar .fpill:not(.fpill-all){display:none}.mk-row{background:none;border:0;padding:2px 0 0;border-radius:0}.mk-row .mk-switch{font-size:.85rem}.mk-row .mk-switch button{padding:.28rem .7rem}'
         '.res-count{font-size:.95rem}}</style>')
_slots=([f'<a class="hstrip of" href="{SITE}?drop=1#cars"><span>▼ عروض أفندينا: {E(_nav(_ndrop))} نزل سعرها</span><span style="font-weight:600;text-decoration:underline">شوف العروض</span></a>'] if _ndrop else [])\
       +[f'<a class="hstrip ai" href="{SITE}advisor/"><span>✦ مش عارف تختار؟ رشّحلي عربية</span><small>اكتب طلبك وميزانيتك ونرشّحلك الأنسب</small></a>']+([_soldline] if _soldline else [])
_strips+=f'<div class="hrot" data-n="{len(_slots)}">'+"".join(_slots)+'</div>'
_sm='<main class="wrap" id="cars">'
if idx.count(_sm)==1: idx=idx.replace(_sm,_sm+_strips,1)
else: print('WARN: no place for the strips at the top of the showroom',file=sys.stderr)
_fa='<div class="wrap foot-bottom">'
if _hl and idx.count(_fa)==1:
    idx=idx.replace(_fa,'<div class="wrap"><style>.fmap{margin:0 0 14px;font-size:.88rem}.fmap summary{cursor:pointer;min-height:44px;display:flex;align-items:center;gap:.5em;font-weight:700;opacity:.85}.fmap h3{margin:.6rem 0 .1rem;font-size:.95rem}.fmap p{display:flex;flex-wrap:wrap;gap:0 18px;margin:0}.fmap p a{color:inherit;opacity:.8;text-decoration:none;padding:.35rem 0}</style>'
                     '<details class="fmap"><summary>▾ تصفّح حسب البلد والماركة والميزانية</summary>'+_hl+'</details></div>'+_fa,1)
elif _hl: print('WARN: no place for the browse list at the foot of the home page',file=sys.stderr)
if _links and os.environ.get('HOME_ALL_LINKS'):  # off: 800 links cost ~0.2 s of parse+layout on phones; the sitemap and brand pages list every car
    idx=idx.replace('</body>','<nav aria-label="كل العربيات المتاحة" style="max-width:1100px;margin:0 auto;padding:18px max(16px,env(safe-area-inset-left,0px)) 28px;font-size:.85rem;opacity:.8"><b>كل العربيات المتاحة:</b><ul style="display:flex;flex-wrap:wrap;gap:4px 18px;padding:0;margin:.4rem 0 0;list-style:none">'+_links+'</ul></nav></body>',1)
open(os.path.join(repo,'index.html'),'w',encoding='utf-8').write(idx)
# speed fixes (small favicon, inventory/JSON-LD moved below the markup, no per-card forced layout,
# animations paused until load and while off screen) — see tools/speedup.py
from speedup import run as _speedup
_speedup(repo)
inv=json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>',s,re.S).group(1).replace('\\u003c','<'))
_imgs=[p for c in inv['cars'] if not c.get('draft') for p in (c.get('photos') or [])+(c.get('report') or [])]+[r['cover'] for r in (inv.get('reviews') or []) if isinstance(r.get('cover'),dict)]
# ...and the photos of the equipment that is on show (a hidden item's photos are not brought over until it is shown)
try: _imgs+=[p for it in _equip.clean(_EQUIP) for p in it['photos']]
except Exception as _e: print('WARN: equipment photos not listed:',_e,file=sys.stderr)
# photos of cars deleted from the admin leave the site folder (see tools/prune_photos.py)
try:
    from prune_photos import prune as _prune
    # the FULL admin inventory (drafts, sold and reserved included), read again from the source file
    _full=json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>',open(src,encoding='utf-8').read(),re.S).group(1).replace('\\u003c','<'))
    _prune(repo,_full,STAFF_PHOTOS,int(os.environ.get('PRUNE_MAX','3000')))
    from prune_photos import webp_only as _webp_only
    _webp_only(repo,_full)
except Exception as _e:
    print('WARN: prune_photos skipped:',_e,file=sys.stderr)
# photo ids to copy from the admin artifact (staff photos come from the staff dashboard instead)
# (a photo the site already holds as .webp is not copied again: the admin may have archived its own copy)
_cd=os.path.join(repo,'assets','cars')
print(json.dumps(sorted({x for p in _imgs for x in (p.get('id'),p.get('t')) if x and not os.path.exists(os.path.join(_cd,x+'.webp'))}-STAFF_PHOTOS)))
if STAFF_DIR: print('STAFF_PHOTOS '+json.dumps(sorted(STAFF_PHOTOS)),file=sys.stderr)
