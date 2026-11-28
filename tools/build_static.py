"""Build the public GitHub Pages copy of the Afandina showroom from the artifact HTML.
usage: python3 build_static.py <artifact_html> <repo_dir>
Maps /_blob/<id> -> assets/<file>; car photos -> assets/cars/<id>.jpg (must be copied separately)."""
import sys,re,os,json
src,repo=sys.argv[1],sys.argv[2]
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
def _public_inventory(html):
    pat=r'(<script type="application/json" id="inventory">)(.*?)(</script>)'
    m=re.search(pat,html,re.S); inv=json.loads(m.group(2).replace('\\u003c','<'))
    P=inv.get('pricing') or {}; E=P.get('eg') or {}
    for c in inv.get('cars',[]):
        mode='both' if c.get('auto')=='both' else ('eg' if c.get('auto')=='eg' else ('sa' if c.get('auto') else ''))
        krw=_num(c.get('krw')); rate=_num(P.get('krwPerUsd'))
        if mode=='both':
            # customer picks Egypt or Saudi on the page: publish both final prices, never the inputs
            c['prices']=None
            if krw and rate:
                car=krw/rate
                usd=car+_num(P.get('shipKorea'))+car*_num(P.get('customsPct'))/100+car*_num(P.get('vatPct'))/100+_num(P.get('shipSaudi'))+_num(P.get('clearance'))+_num(P.get('marginUsd'))
                r=_num(P.get('roundSar'),1) or 1
                sa={'price':_int(_r(usd*_num(P.get('sarPerUsd'),3.75)/r)*r),'currency':'SAR','note':'شامل التوصيل للرياض'}
                usd=car+_num(E.get('shipping'))+_num(E.get('clearance'))+_num(E.get('commission'))
                r=_num(E.get('roundTo'),1) or 1; egp=_num(E.get('egpPerUsd'))
                eg={'price':_int(_r(usd*egp/r)*r),'currency':'EGP'} if egp>0 else {'price':_int(_r(usd/r)*r),'currency':'USD'}
                eg['note']=E.get('note') or ''
                c['prices']={'eg':eg,'sa':sa}; c['price']=eg['price']; c['currency']=eg['currency']
            else:
                c.pop('prices',None); c['price']=None
        elif mode and krw and rate:
            car=krw/rate
            if mode=='sa':
                usd=car+_num(P.get('shipKorea'))+car*_num(P.get('customsPct'))/100+car*_num(P.get('vatPct'))/100+_num(P.get('shipSaudi'))+_num(P.get('clearance'))+_num(P.get('marginUsd'))
                r=_num(P.get('roundSar'),1) or 1
                c['price']=_int(_r(usd*_num(P.get('sarPerUsd'),3.75)/r)*r); c['currency']='SAR'; c['priceNote']='شامل التوصيل للرياض'
            else:
                usd=car+_num(E.get('shipping'))+_num(E.get('clearance'))+_num(E.get('commission'))
                r=_num(E.get('roundTo'),1) or 1; egp=_num(E.get('egpPerUsd'))
                if egp>0: c['price']=_int(_r(usd*egp/r)*r); c['currency']='EGP'
                else: c['price']=_int(_r(usd/r)*r); c['currency']='USD'
                if E.get('note'): c['priceNote']=E['note']
        elif mode:
            c['price']=None
        for k in ('krw','auto'): c.pop(k,None)
    inv['pricing']={}
    # order tracking: publish only a SHA-256 of each order code (never the code or the customer's name)
    import hashlib
    _o=[]
    for o in inv.get('orders') or []:
        code=re.sub(r'[^A-Z0-9]','',str(o.get('code') or '').upper())
        if len(code)<6: continue
        _o.append({'h':hashlib.sha256(code.encode()).hexdigest(),'car':o.get('car') or '','country':o.get('country') or 'eg','stage':o.get('stage') or 0,'dates':o.get('dates') or {},'eta':o.get('eta') or '','note':o.get('note') or ''})
    inv['orders']=_o
    js=json.dumps(inv,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    return re.sub(pat,lambda mm:mm.group(1)+js+mm.group(3),html,count=1,flags=re.S)
s=_public_inventory(s)
KNOWN={"f12fd7cb2e7041627339683dc8e6eb93":"assets/logo.png","c609bd84c88433314a1323d4fdd3fff5":"assets/logo-t.webp","cdb8170f55023d47599e147bc23f4ff5":"assets/hero-bmw.webp",
"0e99f9110f08e3ba07e3c220ecff476e":"assets/hero-kia.webp","4da07f430d881867717866663b27b1dd":"assets/hero-hyundai.webp","6dc41e5ecf90127c52759db6d298104d":"assets/hero-amg.webp"}
for k,v in KNOWN.items(): s=s.replace('/_blob/'+k,v)

# --- speed: load the first hero photo first, open font connections early, move the font CSS into <head>
_FONT=re.search(r'<link rel="stylesheet" href="https://fonts\.googleapis\.com/[^"]+">',s)
_fontlink=_FONT.group(0) if _FONT else ''
if _FONT: s=s.replace(_fontlink,'',1)
s=s.replace('<img src="assets/hero-bmw.webp" alt=""','<img src="assets/hero-bmw.webp" alt="" fetchpriority="high"',1)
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
 '<link rel="preload" as="image" href="assets/hero-bmw.webp" fetchpriority="high"><link rel="preload" as="image" href="assets/logo-t.webp">'
 +_fontlink+
 '<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px/1.5 system-ui,-apple-system,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style>'
 '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}\'></script>'
 '</head><body>')
# --- count WhatsApp taps per car: each tap is recorded by Cloudflare Web Analytics as a visit to
# /go/wa/<car-id>/<eg|sa>/ (or /go/wa/general/...), then the address goes back to what it was.
_WA_TRACK=r"""<script>
addEventListener("load",function(){setTimeout(function(){document.querySelectorAll(".hero-slides img[data-src]").forEach(function(i){i.src=i.getAttribute("data-src")})},300)});
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[href^="https://wa.me/"]');if(!a)return;
try{var href=decodeURIComponent(a.getAttribute("href")),m=href.match(/\u0643\u0648\u062f: ([A-Za-z0-9-]+)/),cc=/wa\.me\/966/.test(href)?"sa":"eg";
var back=location.pathname+location.search+location.hash,st=history.state;
history.pushState(st,"","/go/wa/"+(m?m[1]:"general")+"/"+cc+"/");
setTimeout(function(){if(location.pathname.indexOf("/go/wa/")===0)history.replaceState(st,"",back)},1500)}catch(_){}},true);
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
         "var m=p.match(/^\\/car\\/([A-Za-z0-9-]+)\\//);if(m&&m[1]!==last){last=m[1];fbq('track','ViewContent',{content_ids:[m[1]],content_type:'product'})}"
         "var w=p.match(/^\\/go\\/wa\\/([A-Za-z0-9-]+)\\/(eg|sa)\\//);if(w)fbq('track','Contact',{content_name:w[1],country:w[2]})}catch(_){}return r}})();</script>"
         '<noscript><img height="1" width="1" style="display:none" alt="" src="https://www.facebook.com/tr?id='+_pid+'&ev=PageView&noscript=1"></noscript>')
    head=head.replace('</head>',_px+'</head>',1)
out=head+s+_WA_TRACK+'</body></html>'
os.makedirs(os.path.join(repo,'assets','cars'),exist_ok=True)
open(os.path.join(repo,'index.html'),'w',encoding='utf-8').write(out)
open(os.path.join(repo,'.nojekyll'),'w').write('')
# ---- per-car share pages, sitemap, structured data ----
import html as _h, shutil as _sh, datetime as _dt
SITE="https://afandinacars.com/"
_inv=json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>',out,re.S).group(1).replace('\\u003c','<'))
FUEL={"petrol":"بنزين","diesel":"ديزل","hybrid":"هايبرد","ev":"كهرباء","lpg":"غاز"}
BR={"eg-10r":"العاشر من رمضان — مصر","eg-nasr":"مدينة نصر — مصر","sa-ryd":"الرياض — السعودية","kr":"في كوريا — جاهزة للشحن"}
CUR={"EGP":"ج.م","SAR":"ر.س","USD":"$","KRW":"₩"}
cdir=os.path.join(repo,'car')
if os.path.isdir(cdir): _sh.rmtree(cdir)
urls=[SITE]; items=[]
for c in _inv.get('cars',[]):
    if c.get('status')=='sold': continue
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
    page=f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(name)} | أفندينا موتورز</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="{E(url)}">
<meta property="og:type" content="product"><meta property="og:site_name" content="أفندينا موتورز">
<meta property="og:title" content="{E(name)} — أفندينا موتورز"><meta property="og:description" content="{E(desc)}">
<meta property="og:image" content="{E(img)}"><meta property="og:url" content="{E(url)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{E(img)}">
<link rel="icon" href="../../assets/logo.png">
<style>body{{margin:0;font:16px/1.6 system-ui,sans-serif;background:#F3F5F7;color:#0B1E28;display:grid;place-items:center;min-height:100vh;padding:16px;box-sizing:border-box}}a{{color:#C42320}}img{{max-width:100%;border-radius:14px;display:block;margin:0 auto 12px;max-height:60vh}}main{{max-width:520px;text-align:center}}</style>
<script>location.replace({json.dumps(target)});</script></head>
<body><main><img src="{E(img)}" alt="{E(name)}"><h1 style="font-size:1.3rem;margin:0">{E(name)}</h1><p>{E(desc)}</p><p><a href="{E(target)}">افتح العربية في معرض أفندينا موتورز</a></p></main></body></html>"""
    os.makedirs(os.path.join(cdir,cid),exist_ok=True)
    open(os.path.join(cdir,cid,'index.html'),'w',encoding='utf-8').write(page)
    urls.append(url)
    offer={"@type":"Offer","availability":"https://schema.org/InStock","url":url}
    if isinstance(price,(int,float)) and cur in ("EGP","SAR","USD"): offer.update(price=int(price),priceCurrency=cur)
    item={"@type":"Car","name":name,"brand":{"@type":"Brand","name":c.get('brand')},"model":c.get('model'),"image":img,"url":url,"offers":offer}
    if c.get('year'): item["vehicleModelDate"]=str(c['year'])
    if c.get('color'): item["color"]=c['color']
    if isinstance(c.get('km'),(int,float)): item["mileageFromOdometer"]={"@type":"QuantitativeValue","value":c['km'],"unitCode":"KMT"}
    items.append(item)
today=_dt.date.today().isoformat()
open(os.path.join(repo,'sitemap.xml'),'w',encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+"".join(f"  <url><loc>{_h.escape(u)}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)+'</urlset>\n')
open(os.path.join(repo,'robots.txt'),'w').write("User-agent: *\nAllow: /\nSitemap: "+SITE+"sitemap.xml\n")
ld={"@context":"https://schema.org","@graph":[{"@type":"AutoDealer","name":"أفندينا موتورز — AFANDINA MOTORS","url":SITE,"logo":SITE+"assets/logo.png","image":SITE+"assets/og-cover.jpg",
  "telephone":["+201113298457","+966569634665"],
  "address":[{"@type":"PostalAddress","streetAddress":"سكاي دجلة مول","addressLocality":"العاشر من رمضان","addressCountry":"EG"},
             {"@type":"PostalAddress","streetAddress":"عمارة اللؤلؤة رقم 4، شارع المهندسين العسكريين، متفرع من شارع الطيران","addressLocality":"مدينة نصر، القاهرة","addressCountry":"EG"},
             {"@type":"PostalAddress","streetAddress":"معارض القادسية، شارع وادي السرح","addressLocality":"الرياض","addressCountry":"SA"}],
  "sameAs":["https://www.facebook.com/share/1DxkQSqzT5/","https://www.instagram.com/afandina.motors","https://www.tiktok.com/@afandinamotors2024","https://youtube.com/@afandinamotors"]},
  {"@type":"ItemList","name":"السيارات المتاحة","itemListElement":[{"@type":"ListItem","position":i+1,"item":it} for i,it in enumerate(items)]}]}
ldjs=json.dumps(ld,ensure_ascii=False).replace('<','\\u003c')
idx=open(os.path.join(repo,'index.html'),encoding='utf-8').read()
idx=idx.replace('</head>','<script type="application/ld+json">'+ldjs+'</script></head>',1)
open(os.path.join(repo,'index.html'),'w',encoding='utf-8').write(idx)
inv=json.loads(re.search(r'<script type="application/json" id="inventory">(.*?)</script>',s,re.S).group(1).replace('\\u003c','<'))
_imgs=[p for c in inv['cars'] for p in (c.get('photos') or [])+(c.get('report') or [])]+[r['cover'] for r in (inv.get('reviews') or []) if isinstance(r.get('cover'),dict)]
print(json.dumps(sorted({x for p in _imgs for x in (p.get('id'),p.get('t')) if x})))
