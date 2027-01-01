"""The car adviser (owner asked for it on 2027-01-01): /advisor/, with a button in the header.

A visitor writes what he needs in his own words ("a family car, 7 seats, hybrid, about 2.5 million pounds"). The
sentence goes to the site's own service (tools/cf-admin/advisor.js), which only turns it into a short, checked list
of wishes. Everything after that happens in the visitor's browser, against advisor/cars.json, the list this file
writes from the cars that are on the site right now: which cars fit, in what order, and why. So a car, a price or a
feature can only ever come from the showroom's own data, and the page still works (by key words) when the model is
not available.

cars.json holds public facts only, the same ones the car pages show: no purchase price, no listing id, no customer."""
import html, json, os, re
E = lambda t: html.escape(str(t), quote=True)

# feature -> the wording the import tool writes in a car's description; the order is the bit order in cars.json
OPTS = (('sunroof', ('فتحة سقف', 'فتحتين سقف', 'فتحة سقف بانوراما')), ('pano', ('فتحة سقف بانوراما',)), ('cam360', ('كاميرا 360',)), ('hud', ('شاشة على الزجاج HUD',)),
        ('acc', ('مثبت سرعة تكيفي',)), ('leather', ('فرش جلد',)), ('cool_seats', ('تبريد كرسي السواق', 'تبريد كرسي الراكب')), ('heat_seats', ('تدفئة الكراسي الأمامية',)),
        ('power_trunk', ('شنطة كهربا',)), ('massage', ('كراسي مساج',)), ('rear_screens', ('شاشات خلفية',)), ('premium_audio', ('نظام صوت بريميوم',)),
        ('wireless_charger', ('شاحن موبايل لاسلكي',)), ('park_assist', ('مساعد ركن أوتوماتيك',)), ('blind_spot', ('مراقبة النقاط العمياء',)),
        ('air_suspension', ('تعليق إلكتروني',)), ('soft_close', ('أبواب شفط',)))
COLORS = (('white', r'أبيض|white'), ('black', r'أسود|black'), ('gray', r'رمادي|أسمنتي|gray|grey'), ('silver', r'فضي|silver'), ('blue', r'أزرق|كحلي|blue|turquoise'),
          ('red', r'أحمر|نبيتي|red'), ('green', r'أخضر|green'), ('brown', r'بني|عسلي|brown'), ('beige', r'بيج|beige'), ('gold', r'ذهبي|gold'), ('orange', r'برتقالي|orange'), ('yellow', r'أصفر|yellow'))
AWD = re.compile(r'4wd|awd|4matic|xdrive|htrac|quattro|4x4', re.I)


def row(c, cid, title, eg, sa, deal, photo, added):
    """one car as a short list (see F in the page's script for the order); None when it has no price to show"""
    egp, egc = (eg if eg else (None, None))
    if not isinstance(egp, (int, float)) and not isinstance(sa, (int, float)):
        return None
    note = str(c.get('note') or '')
    i = note.find('الكماليات')
    lines = {x.strip(' -•\t') for x in note[i:].split('\n')[1:]} if i >= 0 else set()
    bits = sum(1 << n for n, (_, words) in enumerate(OPTS) if any(w in lines for w in words))
    col = str(c.get('color') or '')
    ck = next((k for k, pat in COLORS if re.search(pat, col, re.I)), '')
    num = lambda v: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    return [cid, c.get('brand') or '', c.get('model') or '', title, str(c.get('trim') or '').strip()[:60], num(c.get('year')), num(c.get('km')), c.get('fuel') or '',
            c.get('body') or '', num(c.get('seats')), num(c.get('cc')), 1 if (c.get('drive') in ('awd', '4wd') or AWD.search(str(c.get('trim') or ''))) else 0, ck,
            num(egp), egc if num(egp) is not None else None, num(sa), deal or 0, bits, len(lines), photo, added or 0]


CSS = ('.ah{margin:0 0 16px}.ah h1{margin:0 0 4px}.ah p{margin:0;color:var(--mut)}main{max-width:860px}'
       '.sw2{display:flex;align-items:center;gap:6px;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px;width:max-content;max-width:100%;margin:0 0 16px}'
       '.sw2 span{color:var(--mut);font-size:.9rem;padding:0 .7rem}.sw2 button{font:inherit;font-weight:700;border:0;background:none;color:inherit;min-height:40px;padding:0 1.1rem;border-radius:999px;cursor:pointer}'
       '.sw2 button[aria-pressed=true]{background:var(--navy);color:#fff}@media (prefers-color-scheme:dark){.sw2 button[aria-pressed=true]{background:#F0C56A;color:#2A1E04}}'
       '.log{display:flex;flex-direction:column;gap:14px;margin:0 0 14px}.me,.bot,.sep{scroll-margin-top:calc(88px + env(safe-area-inset-top,0px))}.me{align-self:flex-start;max-width:88%;background:var(--navy);color:#fff;border-radius:18px 18px 18px 4px;padding:.55rem 1rem;white-space:pre-wrap;overflow-wrap:anywhere}'
       '@media (prefers-color-scheme:dark){.me{background:#1E3A4A}}'
       '.bot{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px;display:flex;flex-direction:column;gap:12px}.bot>p{margin:0}.bot .t{font-weight:800}'
       '.cx{display:flex;flex-wrap:wrap;gap:6px;margin:0;padding:0;list-style:none}.cx li{display:inline-flex;align-items:center;gap:2px;background:var(--bg);border:1px solid var(--line);border-radius:999px;padding:0 .3rem 0 .75rem;font-size:.88rem;font-weight:700;min-height:34px}'
       '.cx li.fix{padding:0 .75rem}.cx button{font:inherit;border:0;background:none;color:var(--mut);width:30px;height:30px;border-radius:50%;cursor:pointer;font-size:1.1rem;line-height:1}.cx button:hover{background:var(--line)}'
       '.warn{background:#FFF4DB;color:#5C4300;border-radius:12px;padding:.5rem .8rem;font-size:.92rem}@media (prefers-color-scheme:dark){.warn{background:#3A2E10;color:#F6D488}}'
       '.rl{display:grid;gap:12px;list-style:none;margin:0;padding:0}.rc{display:grid;grid-template-columns:minmax(0,248px) 1fr;align-items:start;gap:14px;padding:10px;background:var(--bg);border-radius:14px;overflow:hidden;position:relative}'
       '.rc img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;object-position:50% 60%;border-radius:10px;background:var(--line)}.rc .in{padding:2px 0 0;display:flex;flex-direction:column;gap:4px;min-width:0}'
       '.rc h3{margin:0;font-size:1.02rem;font-weight:800;line-height:1.5}.rc h3 span{font-weight:500;color:var(--mut);font-size:.9rem}.rc .fx{color:var(--mut);font-size:.88rem}.rc .pr{font-weight:800;font-size:1.1rem}.rc .pr small{font-weight:500;color:var(--mut);font-size:.8rem}'
       '.rc ul{margin:2px 0 0;padding:0;list-style:none;font-size:.9rem}.rc ul li{padding-inline-start:1.3em;position:relative}.rc ul li::before{content:"✓";position:absolute;inset-inline-start:0;color:var(--ok);font-weight:800}.rc ul li.no::before{content:"!";color:#B26A00}'
       '.rc .ac{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}.rc .ac a{flex:1 1 110px;display:inline-flex;align-items:center;justify-content:center;white-space:nowrap;text-decoration:none;font-weight:700;border-radius:10px;padding:.45rem .6rem;min-height:44px;border:1.5px solid var(--line);color:inherit;background:var(--card)}'
       '.rc .ac a .xs{margin-inline-start:.3em}.rc .ac a.wa{background:#117A43;border-color:#117A43;color:#fff}.rc .rk{position:absolute;top:18px;inset-inline-start:18px;background:#F0C56A;color:#2A1E04;border-radius:999px;font-size:.78rem;font-weight:800;padding:0 .6rem}'
       '@media (max-width:700px){.rc{grid-template-columns:minmax(0,190px) 1fr}}@media (max-width:560px){.rc{grid-template-columns:1fr;padding:0;gap:10px}.rc img{aspect-ratio:3/2;border-radius:0}.rc .in{padding:0 12px 12px}.rc .rk{top:8px;inset-inline-start:8px}.rc .ac a .xs{display:none}}'
       '.ex{display:flex;flex-direction:column;gap:8px;margin:0 0 14px}.ex b{font-size:.92rem;color:var(--mut);font-weight:500}.ex button{font:inherit;text-align:start;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:.6rem .9rem;color:inherit;cursor:pointer;min-height:44px}.ex button:hover{border-color:#F0C56A}'
       '.ask{position:sticky;bottom:0;background:var(--bg);padding:10px 0 calc(10px + env(safe-area-inset-bottom,0px));display:flex;gap:8px;align-items:flex-end}.ask textarea{margin:0;min-height:52px;max-height:160px;resize:none;flex:1}'
       '.ask button{flex:none;font:inherit;font-weight:800;border:0;border-radius:14px;background:#F0C56A;color:#2A1E04;min-height:52px;padding:0 1.2rem;cursor:pointer}.ask button[disabled]{opacity:.6;cursor:wait}'
       '.fine{color:var(--mut);font-size:.82rem;margin:4px 0 0}.fine a{color:inherit}.dots{display:inline-flex;gap:5px;padding:6px 2px}.dots i{width:8px;height:8px;border-radius:50%;background:var(--mut);animation:bl 1s infinite}.dots i:nth-child(2){animation-delay:.2s}.dots i:nth-child(3){animation-delay:.4s}'
       '@keyframes bl{0%,80%,100%{opacity:.25}40%{opacity:1}}@media (prefers-reduced-motion:reduce){.dots i{animation:none}}'
       '.ld{display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end;border-top:1px solid var(--line);padding-top:12px}.ld label{flex:1 1 150px;margin:0;font-size:.9rem}.ld input{min-height:46px}.ld button{font:inherit;font-weight:700;border:0;border-radius:12px;background:var(--navy);color:#fff;min-height:46px;padding:0 1rem;cursor:pointer}'
       '@media (prefers-color-scheme:dark){.ld button{background:#F0C56A;color:#2A1E04}}.ld p{flex:1 1 100%;margin:0;font-size:.92rem}.sep{align-self:center;color:var(--mut);font-size:.85rem;border-top:1px solid var(--line);width:100%;text-align:center;padding-top:10px}.nq{font:inherit;font-weight:700;background:none;border:1.5px solid var(--line);color:inherit;border-radius:12px;min-height:44px;padding:0 1rem;cursor:pointer;margin:0 0 6px}.hint{color:var(--mut);font-size:.9rem;margin:0}[hidden]{display:none!important}')

JS = r'''<script>(function(){
var D=document,$=function(i){return D.getElementById(i)},SITE=location.origin+"/",DATA=null,loading=null,crit=null,mk="eg",fx=null,busy=false,lastQ="",allQ=[],picks=[],leadSent=false;
var F={ID:0,BR:1,MO:2,TI:3,TR:4,YR:5,KM:6,FU:7,BO:8,SE:9,CC:10,AWD:11,CO:12,EP:13,EC:14,SP:15,DL:16,OB:17,ON:18,IM:19,AD:20};
var OPT=__OPT__,WA={eg:"201113298457",sa:"966569634665"},SAR=3.75;
var L={body:{suv:"SUV",sedan:"سيدان",van:"فان",pickup:"بيك أب"},fuel:{petrol:"بنزين",hybrid:"هايبرد",ev:"كهربا",diesel:"ديزل"},
use:{family:"عائلية",economy:"موفّرة",luxury:"فخمة",performance:"قوية",offroad:"طرق وعرة",city:"للمدينة",business:"للشغل",comfort:"مريحة"},
want:{sunroof:"فتحة سقف",pano:"بانوراما",cam360:"كاميرا 360",hud:"شاشة على الزجاج",acc:"مثبت سرعة تكيفي",leather:"فرش جلد",cool_seats:"تبريد كراسي",heat_seats:"تدفئة كراسي",power_trunk:"شنطة كهربا",massage:"كراسي مساج",rear_screens:"شاشات خلفية",premium_audio:"صوت بريميوم",wireless_charger:"شاحن لاسلكي",awd:"دفع رباعي",park_assist:"مساعد ركن",blind_spot:"مراقبة النقاط العمياء",air_suspension:"تعليق إلكتروني",soft_close:"أبواب شفط"},
color:{white:"أبيض",black:"أسود",gray:"رمادي",silver:"فضي",blue:"أزرق",red:"أحمر",green:"أخضر",brown:"بني",beige:"بيج",gold:"ذهبي",orange:"برتقالي",yellow:"أصفر"},
sort:{cheapest:"الأرخص أولاً",newest:"الأحدث أولاً",lowest_km:"الأقل ممشى أولاً",best_value:"أفضل سعر أولاً"},cur:{EGP:"ج.م",USD:"$",SAR:"ر.س"},mk:{eg:"مصر",sa:"السعودية"}};
var LUX=["genesis","mercedesbenz","bmw","lexus","landrover","rollsroyce","lamborghini","cadillac"];
function n(v){return Number(v).toLocaleString("en-US")}
function nz(s){return String(s||"").toLowerCase().replace(/[^a-z0-9\u0600-\u06ff]/g,"")}
function el(t,c,x){var e=D.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function empty(){return{mk:null,budget_max:null,budget_min:null,cur:null,body:[],seats:null,fuel:[],brands:[],models:[],avoid:[],year_min:null,year_max:null,km_max:null,use:[],want:[],color:[],sort:null}}
function load(){return loading||(loading=fetch("/advisor/cars.json?v=__V__").then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){if(!j||j.v!==1||!Array.isArray(j.cars))throw 0;/* a list in a later layout is not read by an older copy of this page */DATA=j;return j}).catch(function(e){loading=null;throw e}))}
/* ---- the wish, in the money the prices of this country are written in ---- */
function money(c){var cur=c.cur,mx=c.budget_max,mn=c.budget_min,o={max:null,min:null,say:"",approx:false,lost:false};if(mx==null&&mn==null)return o;
 if(mk==="sa"){var k=cur==="USD"?SAR:cur==="EGP"?(fx&&fx.egp?SAR/fx.egp:null):1;if(k==null){o.lost=true;return o}o.max=mx!=null?mx*k:null;o.min=mn!=null?mn*k:null;o.approx=k!==1;o.unit="ر.س"}
 else{if(!cur)cur=(mx||mn)>=150000?"EGP":"USD";var k2=cur==="USD"?1:cur==="SAR"?1/SAR:(fx&&fx.egp?1/fx.egp:null);if(k2==null){o.lost=true;return o}o.max=mx!=null?mx*k2:null;o.min=mn!=null?mn*k2:null;o.approx=k2!==1;o.unit="$"}
 o.cur=cur||(mk==="sa"?"SAR":"USD");return o}
function price(r){if(mk==="sa")return r[F.SP];var p=r[F.EP];if(p==null)return null;return r[F.EC]==="EGP"?(fx&&fx.egp?p/fx.egp:null):p}
function priceText(r){return mk==="sa"?n(r[F.SP])+" ر.س":n(r[F.EP])+" "+(L.cur[r[F.EC]]||r[F.EC]||"")}
function has(r,k){if(k==="awd")return !!r[F.AWD];var i=OPT.indexOf(k);return i>=0&&!!(r[F.OB]&(1<<i))}
function sameBrand(a,b){a=nz(a);b=nz(b);if(!a||!b)return false;var al={mercedes:"mercedesbenz",benz:"mercedesbenz",merc:"mercedesbenz",ssangyong:"kgmobilityssangyong",kgm:"kgmobilityssangyong",kgmobility:"kgmobilityssangyong",kg:"kgmobilityssangyong",
 renault:"renaultkoreasamsung",renaultkorea:"renaultkoreasamsung",samsung:"renaultkoreasamsung",rangerover:"landrover",rollsroyce:"rollsroyce"};a=al[a]||a;b=al[b]||b;return a===b||(a.length>3&&b.indexOf(a)===0)||(b.length>3&&a.indexOf(b)===0)}
function sameModel(car,w){var a=nz(car),b=nz(w);if(!a||!b)return false;a=a.replace(/class$/,"");b=b.replace(/class$/,"");return a===b||a.indexOf(b)===0&&b.length>1||b.indexOf(a)===0&&a.length>2||(b.length>=4&&a.indexOf(b)>=0)||(a.length>=3&&b.indexOf(a)>=0)}
/* ---- which cars fit: strict first, then loosened one step at a time (and the page says which step) ---- */
function fits(r,c,m,lax){var p=price(r);if(p==null)return false;
 if(m.max!=null&&p>m.max*(lax.budget?1.12:1.02))return false;if(m.min!=null&&p<m.min*0.85)return false;
 if(c.body.length&&!lax.body&&c.body.indexOf(r[F.BO])<0)return false;
 if(c.seats!=null&&(r[F.SE]||0)<c.seats)return false;
 if(c.fuel.length&&c.fuel.indexOf(r[F.FU])<0)return false;
 if(c.avoid.length&&c.avoid.some(function(b){return sameBrand(r[F.BR],b)}))return false;
 if(c.models.length){if(!c.models.some(function(x){return sameModel(r[F.MO],x)}))return false}
 else if(c.brands.length&&!c.brands.some(function(b){return sameBrand(r[F.BR],b)}))return false;
 if(c.year_min!=null&&(r[F.YR]||0)<c.year_min-(lax.year?1:0))return false;if(c.year_max!=null&&(r[F.YR]||9999)>c.year_max)return false;
 if(c.km_max!=null){var lim=c.km_max===0?200:c.km_max*(lax.km?1.35:1);if(r[F.KM]==null||r[F.KM]>lim)return false}
 if(c.color.length&&!lax.color&&c.color.indexOf(r[F.CO])<0)return false;
 if(c.want.length&&!lax.want&&!c.want.every(function(k){return has(r,k)}))return false;
 return true}
function score(r,c,m){var s=0,p=price(r),y=r[F.YR]||2015,km=r[F.KM]==null?80000:r[F.KM],u=c.use;
 s+=r[F.DL]===2?9:r[F.DL]===1?5:0;s+=Math.max(0,Math.min(12,(y-2018)*1.5));s+=Math.max(0,10-km/9000);s+=Math.min(5,(r[F.ON]||0)/10);
 if(m.max!=null){var f=p/m.max;if(u.indexOf("economy")>=0)s+=Math.max(0,(1-f)*14);else s+=f>1?-(f-1)*60:f>=0.72?8:f*8}
 if(u.indexOf("family")>=0)s+=((r[F.SE]||0)>=7?9:0)+(r[F.BO]==="suv"||r[F.BO]==="van"?4:0);
 if(u.indexOf("economy")>=0)s+=(r[F.FU]==="hybrid"?9:r[F.FU]==="ev"?7:0)+((r[F.CC]||9999)<=1700?4:0);
 if(u.indexOf("luxury")>=0||u.indexOf("business")>=0)s+=(LUX.indexOf(nz(r[F.BR]))>=0?9:0)+Math.min(5,(r[F.ON]||0)/12)+(has(r,"massage")?2:0)+(has(r,"air_suspension")?2:0)+(m.max!=null?Math.min(1,p/m.max)*9:0)+Math.max(0,Math.min(6,((r[F.CC]||1600)-1500)/300));
 if(u.indexOf("performance")>=0)s+=Math.min(9,((r[F.CC]||1600)-1600)/250)+(r[F.AWD]?2:0);
 if(u.indexOf("offroad")>=0)s+=(r[F.AWD]?9:0)+(r[F.BO]==="suv"?4:0);
 if(u.indexOf("city")>=0)s+=(r[F.FU]==="hybrid"||r[F.FU]==="ev"?5:0)+((r[F.CC]||9999)<=2000?3:0);
 if(u.indexOf("comfort")>=0)s+=(has(r,"cool_seats")?3:0)+(has(r,"acc")?3:0)+(has(r,"air_suspension")?2:0);
 c.want.forEach(function(k){if(has(r,k))s+=3});if(c.color.length&&c.color.indexOf(r[F.CO])>=0)s+=3;
 if(c.body.length&&c.body.indexOf(r[F.BO])>=0)s+=4;return s}
function choose(c){var m=money(c),steps=[{},{color:1},{color:1,want:1},{color:1,want:1,budget:1},{color:1,want:1,budget:1,year:1,km:1},{color:1,want:1,budget:1,year:1,km:1,body:1}],out=[],used=null;
 for(var i=0;i<steps.length;i++){var lax=steps[i];out=DATA.cars.filter(function(r){return fits(r,c,m,lax)});if(out.length>=(i?1:3)||i===steps.length-1&&out.length){used=lax;break}}
 if(!out.length)return{list:[],m:m,lax:null,total:0};used=used||{};
 var strict=DATA.cars.filter(function(r){return fits(r,c,m,{})}).length;
 out=out.map(function(r){return[r,score(r,c,m)]});
 if(c.sort==="cheapest")out.sort(function(a,b){return price(a[0])-price(b[0])||b[1]-a[1]});
 else if(c.sort==="newest")out.sort(function(a,b){return(b[0][F.YR]||0)-(a[0][F.YR]||0)||(a[0][F.KM]||0)-(b[0][F.KM]||0)||b[1]-a[1]});
 else if(c.sort==="lowest_km")out.sort(function(a,b){return(a[0][F.KM]==null?9e9:a[0][F.KM])-(b[0][F.KM]==null?9e9:b[0][F.KM])||b[1]-a[1]});
 else if(c.sort==="best_value")out.sort(function(a,b){return b[0][F.DL]-a[0][F.DL]||b[1]-a[1]});
 else out.sort(function(a,b){return b[1]-a[1]||(b[0][F.AD]||0)-(a[0][F.AD]||0)});
 /* at most two of one model, so the five are a real choice */
 var seen={},top=[];for(var j=0;j<out.length&&top.length<5;j++){var k=out[j][0][F.BR]+"|"+out[j][0][F.MO];seen[k]=(seen[k]||0)+1;if(seen[k]<=(c.models.length===1?5:2))top.push(out[j][0])}
 return{list:top,m:m,lax:used,total:out.length,strict:strict}}
function why(r,c,m,lax){var a=[],p=price(r);
 if(m.max!=null){var d=m.max-p,u=m.unit;if(d<-m.max*0.02)a.push(["أعلى من ميزانيتك بحوالي "+n(Math.round(-d/100)*100)+" "+u,1]);else if(d>m.max*0.08)a.push(["أقل من ميزانيتك بحوالي "+n(Math.round(d/100)*100)+" "+u]);else a.push(["في حدود ميزانيتك"])}
 if(r[F.DL]===2)a.push(["سعرها ممتاز مقارنة بمثيلاتها عندنا"]);else if(r[F.DL]===1)a.push(["سعرها كويس مقارنة بمثيلاتها عندنا"]);
 if(c.seats!=null||c.use.indexOf("family")>=0){if((r[F.SE]||0)>=6)a.push([r[F.SE]+" مقاعد"])}
 if((c.fuel.length||c.use.indexOf("economy")>=0||c.use.indexOf("city")>=0)&&(r[F.FU]==="hybrid"||r[F.FU]==="ev"))a.push([r[F.FU]==="hybrid"?"هايبرد: استهلاك بنزين أقل":"كهربا بالكامل"]);
 if(r[F.KM]===0)a.push(["زيرو"]);else if(r[F.KM]!=null&&r[F.KM]<=30000)a.push(["ممشى قليل: "+n(r[F.KM])+" كم"]);
 var got=c.want.filter(function(k){return has(r,k)}),miss=c.want.filter(function(k){return !has(r,k)});
 if(got.length)a.push(["فيها: "+got.map(function(k){return L.want[k]}).join("، ")]);if(miss.length)a.push(["مش مكتوب فيها: "+miss.map(function(k){return L.want[k]}).join("، "),1]);
 if(c.color.length&&c.color.indexOf(r[F.CO])<0&&lax&&lax.color)a.push(["اللون مختلف عن اللي طلبته",1]);
 if(c.body.length&&c.body.indexOf(r[F.BO])<0)a.push(["نوعها "+(L.body[r[F.BO]]||"مختلف")+" مش اللي طلبته",1]);
 if((c.use.indexOf("luxury")>=0||c.use.indexOf("business")>=0)&&LUX.indexOf(nz(r[F.BR]))>=0)a.push(["ماركة فاخرة"]);
 if(c.use.indexOf("offroad")>=0&&r[F.AWD])a.push(["دفع رباعي"]);
 if(a.length<2&&r[F.YR])a.push(["موديل "+r[F.YR]]);if(a.length<2&&(r[F.ON]||0)>=30)a.push([r[F.ON]+" من الكماليات"]);
 return a.slice(0,5)}
/* ---- the page ---- */
var LOG=$("log"),Q=$("q"),FORM=$("af"),BTN=FORM.querySelector("button");
function setMk(k,quiet){mk=k==="sa"?"sa":"eg";[].forEach.call(D.querySelectorAll(".sw2 button"),function(b){b.setAttribute("aria-pressed",String(b.dataset.c===mk))});try{localStorage.setItem("af-c",mk)}catch(e){}if(!quiet&&crit){crit.mk=mk;answer(null,"")}}
(function(){var c="";try{c=localStorage.getItem("af-c")||""}catch(e){}if(c!=="eg"&&c!=="sa"){c="eg";try{if(Intl.DateTimeFormat().resolvedOptions().timeZone==="Asia/Riyadh")c="sa"}catch(e){}}setMk(c,true)})();
[].forEach.call(D.querySelectorAll(".sw2 button"),function(b){b.addEventListener("click",function(){if(b.dataset.c!==mk)setMk(b.dataset.c)})});
function down(e){var p=e.previousElementSibling;if(p&&p.className==="me")e=p;requestAnimationFrame(function(){e.scrollIntoView({block:"start",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"})})}
function chips(c,m){var ul=el("ul","cx"),add=function(t,drop){var li=el("li",drop?"":"fix",t);if(drop){var b=el("button",null,"×");b.type="button";b.setAttribute("aria-label","شيل: "+t);b.addEventListener("click",function(){drop();answer(null,"")});li.appendChild(b)}ul.appendChild(li)};
 add(L.mk[mk]);
 if(c.budget_max!=null||c.budget_min!=null){var cu=L.cur[m.cur]||"",t=c.budget_max!=null&&c.budget_min!=null?"من "+n(c.budget_min)+" لـ "+n(c.budget_max)+" "+cu:c.budget_max!=null?"لحد "+n(c.budget_max)+" "+cu:"من "+n(c.budget_min)+" "+cu;
  if(m.approx&&m.max!=null)t+=" ≈ "+n(Math.round(m.max/100)*100)+" "+m.unit;add(t,function(){c.budget_max=c.budget_min=c.cur=null})}
 c.body.forEach(function(k){add(L.body[k],function(){c.body=c.body.filter(function(x){return x!==k})})});
 if(c.seats!=null)add(c.seats+" مقاعد أو أكتر",function(){c.seats=null});
 c.fuel.forEach(function(k){add(L.fuel[k],function(){c.fuel=c.fuel.filter(function(x){return x!==k})})});
 c.models.forEach(function(k){add(k,function(){c.models=c.models.filter(function(x){return x!==k})})});
 if(!c.models.length)c.brands.forEach(function(k){add(k,function(){c.brands=c.brands.filter(function(x){return x!==k})})});
 c.avoid.forEach(function(k){add("من غير "+k,function(){c.avoid=c.avoid.filter(function(x){return x!==k})})});
 if(c.year_min!=null&&c.year_min===c.year_max)add("موديل "+c.year_min,function(){c.year_min=c.year_max=null});else{if(c.year_min!=null)add("موديل "+c.year_min+" أو أحدث",function(){c.year_min=null});if(c.year_max!=null)add("لحد موديل "+c.year_max,function(){c.year_max=null})}
 if(c.km_max!=null)add(c.km_max===0?"زيرو":"ممشى لحد "+n(c.km_max)+" كم",function(){c.km_max=null});
 c.use.forEach(function(k){add(L.use[k],function(){c.use=c.use.filter(function(x){return x!==k})})});
 c.want.forEach(function(k){add(L.want[k],function(){c.want=c.want.filter(function(x){return x!==k})})});
 c.color.forEach(function(k){add(L.color[k],function(){c.color=c.color.filter(function(x){return x!==k})})});
 if(c.sort)add(L.sort[c.sort],function(){c.sort=null});return ul}
function card(r,i,c,m,lax){var li=el("li","rc"),im=new Image(),box=el("div","in"),url=SITE+"car/"+r[F.ID]+"/",h=el("h3",null,r[F.TI]+(r[F.YR]?" "+r[F.YR]:"")+" ");
 im.alt=r[F.TI];im.loading="lazy";im.decoding="async";im.width=640;im.height=480;im.src=SITE+r[F.IM];li.appendChild(im);if(i===0)li.appendChild(el("span","rk","الترشيح الأول"));
 if(r[F.TR])h.appendChild(el("span",null,r[F.TR]));box.appendChild(h);
 box.appendChild(el("div","fx",[r[F.KM]===0?"زيرو":r[F.KM]!=null?n(r[F.KM])+" كم":"",L.fuel[r[F.FU]]||"",r[F.SE]?r[F.SE]+" مقاعد":"",L.color[r[F.CO]]||""].filter(Boolean).join(" · ")));
 var pr=el("div","pr",priceText(r)+" ");pr.appendChild(el("small",null,"في "+L.mk[mk]));box.appendChild(pr);
 var ul=el("ul");why(r,c,m,lax).forEach(function(x){ul.appendChild(el("li",x[1]?"no":"",x[0]))});box.appendChild(ul);
 var ac=el("div","ac"),a=el("a",null,"التفاصيل"),w=el("a","wa","واتساب");a.appendChild(el("span","xs","والصور"));a.href=url;
 w.href="https://wa.me/"+WA[mk]+"?text="+encodeURIComponent(("مرحباً أفندينا موتورز، أستفسر عن "+r[F.TI]+" "+(r[F.TR]||"")+" موديل "+(r[F.YR]||"")).replace(/\s+/g," ").trim()+"\nكود: "+r[F.ID]+"\n"+url);w.rel="noopener";
 ac.appendChild(a);ac.appendChild(w);box.appendChild(ac);li.appendChild(box);return li}
function lead(box){if(leadSent)return;var f=el("form","ld"),p=el("p",null,"لو ملقتش اللي في دماغك: سيب رقم واتساب ونكلمك أول ما تنزل عربية أنسب."),a=el("label",null,"الاسم (اختياري)"),b=el("label",null,"رقم الواتساب"),i1=el("input"),i2=el("input"),s=el("button",null,"ابعت"),msg=el("p");
 i1.maxLength=60;i1.autocomplete="name";i2.type="tel";i2.inputMode="tel";i2.maxLength=24;i2.autocomplete="tel";i2.dir="ltr";i2.placeholder=mk==="sa"?"+966 5x xxx xxxx":"+20 1xx xxx xxxx";s.type="submit";msg.setAttribute("role","status");
 a.appendChild(i1);b.appendChild(i2);f.appendChild(p);f.appendChild(a);f.appendChild(b);f.appendChild(s);f.appendChild(msg);
 f.addEventListener("submit",function(e){e.preventDefault();var d=i2.value.replace(/\D/g,"");if(d.length<8||d.length>15){msg.textContent="اكتب رقم الواتساب صح، بكود الدولة.";i2.focus();return}s.disabled=true;
  fetch("/api/ai/lead",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({phone:i2.value,name:i1.value,mk:mk,q:allQ.join(" ← ").slice(-600),crit:crit,picks:picks})})
  .then(function(r){return r.json().then(function(j){return{ok:r.ok&&j.ok,j:j}})}).then(function(x){if(x.ok){leadSent=true;var done=el("p","hint","تمام، رقمك وصلنا. هنكلمك على واتساب.");done.setAttribute("role","status");f.replaceWith(done)}else{s.disabled=false;msg.textContent=x.j&&x.j.error==="slow"?"بعتّ أكتر من مرة النهارده. كلمنا على واتساب مباشرة.":"ما اتبعتش. جرّب تاني أو كلمنا على واتساب."}})
  .catch(function(){s.disabled=false;msg.textContent="مفيش اتصال. جرّب تاني."})});box.appendChild(f)}
/* draws the adviser's turn for the wishes as they stand */
function answer(note,q){var c=crit;c.mk=mk;[].forEach.call(LOG.querySelectorAll("form.ld"),function(f){f.remove()});var box=el("div","bot");box.setAttribute("role","group");LOG.appendChild(box);
 var res=choose(c),m=res.m;box.appendChild(el("p","t","فهمت طلبك كده (دوس × على أي حاجة عشان تشيلها):"));box.appendChild(chips(c,m));
 if(note)box.appendChild(el("p","warn",note));
 if(m.lost)box.appendChild(el("p","warn","مقدرتش أحوّل ميزانيتك لعملة الأسعار دلوقتي. اكتبها "+(mk==="sa"?"بالريال":"بالدولار")+" وأنا أرشّح على أساسها."));
 if(m.approx&&!m.lost)box.appendChild(el("p","hint",mk==="eg"?"أسعار مصر عندنا بالدولار، فحوّلت ميزانيتك بسعر صرف تقريبي للمقارنة بس. سعر كل عربية هو المكتوب عليها.":"حوّلت ميزانيتك للريال بسعر صرف تقريبي للمقارنة بس."));
 picks=res.list.map(function(r){return r[F.ID]});
 if(!res.list.length){box.appendChild(el("p",null,"مفيش عربية عندنا دلوقتي بالمواصفات دي في "+L.mk[mk]+". جرّب تشيل شرط من اللي فوق، أو زوّد الميزانية."));var al=el("p"),x=el("a",null,"اطلبها من «اطلب عربية» ونجيبهالك من كوريا");x.href=SITE+"#request";al.appendChild(x);box.appendChild(al)}
 else{var lx=res.lax,ch=[];if(lx.budget&&res.list.some(function(r){return m.max!=null&&price(r)>m.max*1.02}))ch.push("عدّيت الميزانية بشوية");if(lx.want&&c.want.length)ch.push("مش كل الكماليات المطلوبة موجودة");if(lx.color&&c.color.length)ch.push("اللون مختلف");if((lx.year||lx.km)&&(c.year_min!=null||c.km_max!=null))ch.push("السنة أو الممشى أبعد شوية");if(lx.body&&c.body.length)ch.push("النوع مختلف");
  if(res.strict===0&&ch.length)box.appendChild(el("p","warn","مفيش عربية مطابقة لكل طلباتك بالظبط، فدي أقرب حاجة ("+ch.join("، ")+")."));
  box.appendChild(el("p","t",res.strict>res.list.length?"أنسب "+res.list.length+" من "+n(res.strict)+" عربية مطابقة:":res.list.length===1?"العربية الأنسب:":"أنسب "+res.list.length+" عربيات:"));
  var ul=el("ul","rl");res.list.forEach(function(r,i){ul.appendChild(card(r,i,c,m,lx))});box.appendChild(ul);
  if(c.budget_max==null)box.appendChild(el("p","hint","ما قلتش ميزانيتك، فرتّبتهم على أفضل قيمة. اكتب الميزانية وأنا أظبّط الترشيح."));
  box.appendChild(el("p","hint","عايز تعدّل؟ اكتب مثلاً: «خليها هايبرد»، «لون أبيض»، «ممشى أقل من 50 ألف»، «أرخص حاجة». ولو عايز عربية تانية خالص دوس «طلب جديد»."))}
 $("nq").hidden=false;Q.rows=1;Q.placeholder="اكتب تعديلك هنا…";
 lead(box);down(box)}
/* ---- reading the sentence without the model: key words only (used when the service says "off" or cannot be reached) ---- */
var NW={"واحد":1,"اتنين":2,"اثنين":2,"تلاته":3,"ثلاثه":3,"تلات":3,"ثلاث":3,"اربعه":4,"اربع":4,"خمسه":5,"خمس":5,"سته":6,"ست":6,"سبعه":7,"سبع":7,"تمانيه":8,"ثمانيه":8,"تمن":8,"ثمان":8,"تسعه":9,"تسع":9,"عشره":10,"عشر":10,"عشرين":20,"تلاتين":30,"ثلاثين":30,"اربعين":40,"خمسين":50,"ستين":60,"سبعين":70,"تمانين":80,"ثمانين":80,"تسعين":90,
 "ميه":100,"مئه":100,"مايه":100,"مائه":100,"ميت":100,"ميتين":200,"متين":200,"مئتين":200,"مائتين":200,"تلتميه":300,"تلتميت":300,"ثلاثمائه":300,"ثلاثميه":300,"ربعميه":400,"ربعميت":400,"اربعمائه":400,"اربعميه":400,"خمسميه":500,"خمسميت":500,"خمسمائه":500,"ستميه":600,"ستميت":600,"ستمائه":600,"سبعميه":700,"سبعميت":700,"سبعمائه":700,"تمنميه":800,"تمنميت":800,"ثمانمائه":800,"ثمانميه":800,"تسعميه":900,"تسعميت":900,"تسعمائه":900};
function guess(text,prev){var c=prev?JSON.parse(JSON.stringify(prev)):empty(),t=" "+String(text).replace(/[٠-٩]/g,function(d){return"٠١٢٣٤٥٦٧٨٩".indexOf(d)}).replace(/[إأآ]/g,"ا").replace(/ى/g,"ي").replace(/ة/g,"ه").toLowerCase()+" ",m;
 if(/ريال|ر\.س|sar|السعوديه|الرياض|جده/.test(t)){c.mk="sa"}else if(/جنيه|ج\.م|egp|مصر|القاهره/.test(t)){c.mk="eg"}
 /* numbers as people write them: 1,800,000 / 1.800.000 / 2,5 مليون / ميه وخمسين الف / مليون و٨٠٠ الف / من ٣٠ ل ٤٠ الف */
 t=t.replace(/٬/g,"").replace(/٫/g,".").replace(/(\d),(?=\d{3}(?!\d))/g,"$1").replace(/(\d{1,3})((?:\.\d{3}){2,})(?!\d)/g,function(a,x,y){return x+y.replace(/\./g,"")}).replace(/(\d),(\d{1,2})(?!\d)/g,"$1.$2");
 t=(function(s){var a=s.split(" "),o=[],i=0,pre="",num=function(x,first){pre="";if(NW[x]!=null)return NW[x];var k=x.charAt(0);if((k==="و"||(first&&(k==="ب"||k==="ل")))&&NW[x.slice(1)]!=null){pre=k+" ";return NW[x.slice(1)]}return null};
   while(i<a.length){var n=num(a[i],true),lead=pre;if(n!=null){var j=i+1,sum=n,y;while(j<a.length&&(y=num(a[j],false))!=null){sum+=y;j++}
     if(j<a.length&&/^(الف|الاف|مليون|ملايين|راكب|ركاب|مقاعد|مقعد|كراسي|افراد)[،,.]?$/.test(a[j])){o.push(lead+sum);i=j;continue}}
    o.push(a[i]);i++}return o.join(" ")})(t);
 t=t.replace(/مليونين/g,"2 مليون").replace(/الفين(?![\u0621-\u064A])/g,"2 الف").replace(/(نص|نصف)\s+مليون/g,"0.5 مليون").replace(/ربع\s+مليون/g,"0.25 مليون").replace(/(\d\s*)?(?:ال)?مليون/g,function(a,n){return n?a:" 1 مليون"});
 var UN="(مليون|ملايين|الف|الاف|million|thousand|k|m)",END="(?![a-z\\u0621-\\u064A])",NUM="(\\d+(?:\\.\\d+)?)";
 t=t.replace(new RegExp("(من|بين|from|between)\\s*"+NUM+"\\s*(ل|الي|لحد|لغايه|و|-|–|to|and)\\s*"+NUM+"\\s*"+UN+END,"g"),"$1 $2 $5 $3 $4 $5").replace(new RegExp(NUM+"\\s*[-–]\\s*"+NUM+"\\s*"+UN+END,"g"),"$1 $3 - $2 $3");
 var cur=/ريال|ر\.س|sar/.test(t)?"SAR":/دولار|\$|usd/.test(t)?"USD":/جنيه|ج\.م|egp/.test(t)?"EGP":null;
 var big=[],re=new RegExp(NUM+"(?:\\s*"+UN+END+")?","g"),lastY=null,
  KMB=/(ممشي|ممشاها|ماشيه|ماشي|عداد|عدادها|قاطعه|كيلومتر|mileage|km)\s*(من|اقل من|لحد|تحت|اقصي|حوالي|بحدود|في حدود|ما يزيد عن|مايزيد عن|لا يزيد عن|under|below|less than)?\s*(\d+(?:\.\d+)?\s*(الف|الاف|k)?\s*(ل|الي|-|–|و|to)\s*)?$/,
  KMA=/^\s*((ل|الي|-|–|و|to)\s*\d+(?:\.\d+)?\s*(الف|الاف|k)?\s*)?(كم|كيلو|km|كلم|mile)/;
 while((m=re.exec(t))){var v=parseFloat(m[1]),u=m[2]||"",mil=/^(مليون|ملايين|million|m)$/.test(u),end=re.lastIndex,before=t.slice(Math.max(0,m.index-34),m.index),tail,val=mil?v*1e6:u?v*1e3:v;
  if(u&&(tail=/^\s*و\s*(نص|نصف|ربع)(?![\u0621-\u064A])/.exec(t.slice(end)))){val+=(mil?1e6:1e3)*(tail[1]==="ربع"?0.25:0.5);end+=tail[0].length}
  else if(mil&&(tail=new RegExp("^\\s*و\\s*"+NUM+"\\s*(الف|الاف|thousand|k)"+END).exec(t.slice(end)))){val+=parseFloat(tail[1])*1e3;end+=tail[0].length}
  re.lastIndex=end;var after=t.slice(end,end+28);
  if(/[a-z]-?$/.test(before)&&!/\d\s*(k|m|thousand|million)\s*-$/.test(before))continue; /* k5, gv80, s500, e-300: a model's name, not a number he wants */
  if(!u&&/^\s*(راكب|ركاب|مقاعد|مقعد|كراسي|كرسي|افراد|seats?|seater|passengers?)/.test(after)){if(v>=2&&v<=9)c.seats=v;continue}
  if(/^\s*(سي سي|cc|حصان|hp|سلندر|سليندر|cyl|لتر|تيربو|turbo|بوصه|inch)/.test(after)||/(محرك|موتور|ماتور|سعه|engine)\s*$/.test(before))continue;
  if(!u&&v%1===0&&v>=1990&&v<=2035){
   if(lastY&&/^\s*(ل|الي|لحد|لغايه|-|–|to|:)\s*$/.test(t.slice(lastY[1],m.index))){c.year_min=lastY[0];c.year_max=v}
   else if(/^\s*(وفوق|او احدث|فاحدث|واحدث|\+|فما فوق|فيما فوق|وطالع|وانت طالع|واعلي|او اعلي|or newer|and newer|or later|and up)/.test(after)||/(من|بعد|since|from)\s*$/.test(before))c.year_min=v;
   else if(/(موديل|سنه|model)\s*$/.test(before)){c.year_min=v;c.year_max=v}else c.year_min=c.year_min||v;
   lastY=[v,end];continue}
  if(!u&&(/^\s*درجه/.test(after)||m[1].length>=9))continue; /* a camera's angle, a phone number */
  if(/(مقدم|قسط|اقساط|دفعه|شهريا|شهري|عربون|down payment|deposit|monthly)\s*(ب|حوالي|من)?\s*$/.test(before))continue;
  if(KMB.test(before)||KMA.test(after)){c.km_max=Math.round(val);continue}
  if(val>=3000){var cm=/^\s*(ريال|ر\.س|sar|دولار|\$|usd|جنيه|ج\.م|egp)/.exec(after);big.push([Math.round(val),cm?(/ريال|ر\.س|sar/.test(cm[1])?"SAR":/دولار|\$|usd/.test(cm[1])?"USD":"EGP"):null])}}
 if(big.length){var cs={},nc=0,one=null;big.forEach(function(b){if(b[1]){if(!cs[b[1]]){cs[b[1]]=1;nc++}if(!one)one=b}});
  if(nc>1){c.budget_max=one[0];c.budget_min=null;c.cur=one[1]} /* the same money said in two currencies: the first is his */
  else{var vs=big.map(function(b){return b[0]}),hi=Math.max.apply(null,vs),lo=Math.min.apply(null,vs);c.budget_max=hi;c.budget_min=lo<hi?lo:null;c.cur=cur}}
 else if(cur&&c.budget_max!=null)c.cur=cur;
 var set=function(k,pairs){var got=[];pairs.forEach(function(p){if(p[1].test(t))got.push(p[0])});if(got.length)c[k]=got};
 set("body",[["suv",/suv|جيب|كروس|اس يو في/],["sedan",/سيدان|صالون|sedan/],["van",/\sفان\s|ميني فان|\svan\s/],["pickup",/بيك ?اب|pickup/]]);
 set("fuel",[["hybrid",/هايبرد|هجين|hybrid/],["ev",/كهربا|electric|\sev\s/],["diesel",/ديزل|سولار|diesel/],["petrol",/بنزين|petrol|gasoline/]]);
 var use=[];[["family",/عائل|عيل|اولاد|اطفال|family/],["economy",/موفر|اقتصاد|استهلاك|economy/],["luxury",/فخم|فاخر|luxury|فل كامل/],["performance",/قوي|سريع|رياضي|sport/],["offroad",/وعر|صحرا|بر\s|offroad/],["city",/زحمه|المدينه|مشاوير/],["comfort",/مريح|سفر/]].forEach(function(p){if(p[1].test(t))use.push(p[0])});if(use.length)c.use=use;
 var want=[];[["pano",/بانوراما/],["sunroof",/فتحه سقف|فتحه\s/],["cam360",/360/],["cool_seats",/تبريد (ال)?(كراسي|مقاعد)|مقاعد مبرده|كراسي مبرده/],["awd",/رباعي|4x4|awd|4wd/],["leather",/جلد/],["massage",/مساج/],["hud",/hud|هيد اب/],["power_trunk",/شنطه كهربا/],["acc",/مثبت سرعه تكيفي|رادار/]].forEach(function(p){if(p[1].test(t))want.push(p[0])});if(want.length)c.want=want;
 set("color",[["white",/ابيض|بيضا/],["black",/اسود|سودا/],["gray",/رمادي|رصاصي/],["silver",/فضي/],["blue",/ازرق|زرقا|كحلي/],["red",/احمر|حمرا/]]);
 if(/ارخص/.test(t))c.sort="cheapest";else if(/احدث حاجه|الاحدث/.test(t))c.sort="newest";else if(/اقل ممشي/.test(t))c.sort="lowest_km";
 if(/زيرو|zero/.test(t))c.km_max=0;
 if(DATA&&DATA.names){var br=[],mo=[];DATA.names.forEach(function(x){var e=nz(x[1]),a=nz(String(x[2]||"").replace(/[إأآ]/g,"ا").replace(/ة/g,"ه").replace(/ى/g,"ي")),tt=nz(t);
   if(x[0]==="b"){if(a==="جيب")a="";/* "جيب" is also the everyday word for an SUV */if((e.length>2&&tt.indexOf(e)>=0)||(a.length>2&&tt.indexOf(a)>=0))br.push(x[1])}else if((e.length>3&&tt.indexOf(e)>=0)||(a.length>3&&tt.indexOf(a)>=0))mo.push(x[1])});
  [[/بي ?ام|بى ?ام|بي ام دبليو/,"bmw"],[/مرسيدس|مرسيدس|بنز/,"mercedes"],[/رينو/,"renault"],[/سانج ?يونج|سانغ ?يونغ/,"ssangyong"],[/لاند ?روفر|رنج ?روفر|رينج ?روفر|رانج ?روفر/,"landrover"],[/لكزس|لكسز|ليكزس/,"lexus"],[/جينيسيس|جنسس|جينسيس/,"genesis"],[/هيونداي|هونداي|هيونداى/,"hyundai"]]
   .forEach(function(p){if(p[0].test(t))DATA.names.forEach(function(x){if(x[0]==="b"&&sameBrand(x[1],p[1])&&br.indexOf(x[1])<0)br.push(x[1])})});
  if(br.length)c.brands=br.slice(0,6);if(mo.length)c.models=mo.slice(0,6)}
 return c}
function typing(){var b=el("div","bot"),d=el("span","dots");d.appendChild(el("i"));d.appendChild(el("i"));d.appendChild(el("i"));b.appendChild(d);b.setAttribute("aria-label","بفكّر");LOG.appendChild(b);down(b);return b}
function ask(q){q=String(q||"").trim();if(q.length<2||busy)return;busy=true;BTN.disabled=true;lastQ=q;allQ.push(q);var ex=$("ex");if(ex)ex.hidden=true;
 LOG.appendChild(el("div","me",q));var wait=typing(),t0=Date.now();
 var got=load().then(function(){return fetch("/api/ai/ask",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({q:q,mk:mk,prev:crit})}).then(function(r){return r.ok?r.json():null}).catch(function(){return null})});
 got.then(function(j){var by="off";if(j&&j.fx)fx=j.fx;var c=j&&j.by==="ai"&&j.crit?j.crit:null;
   if(c&&!(c.budget_max!=null||c.budget_min!=null||c.body.length||c.seats!=null||c.fuel.length||c.brands.length||c.models.length||c.avoid.length||c.year_min!=null||c.year_max!=null||c.km_max!=null||c.use.length||c.want.length||c.color.length||c.sort||c.mk))c=null;
   if(c){by="ai";var g1=guess(q,null);if(g1.budget_max!=null&&c.budget_max!=null&&(c.budget_max/g1.budget_max>=4||g1.budget_max/c.budget_max>=4)){c.budget_max=g1.budget_max;c.budget_min=g1.budget_min;if(g1.cur)c.cur=g1.cur}}else{var g0=guess(q,null),own=(g0.budget_max!=null?1:0)+(g0.body.length?1:0)+(g0.brands.length||g0.models.length?1:0)+(g0.seats!=null?1:0)+(g0.use.length?1:0);c=own>=2||!crit?g0:guess(q,crit)}
   if(c.mk&&c.mk!==mk)setMk(c.mk,true);crit=c;
   var known=c.budget_max!=null||c.budget_min!=null||c.body.length||c.seats!=null||c.fuel.length||c.brands.length||c.models.length||c.year_min!=null||c.km_max!=null||c.use.length||c.want.length||c.color.length||c.sort;
   setTimeout(function(){wait.remove();answer(known?null:"مفهمتش طلب محدد من كلامك، فدي أفضل العربيات قيمة عندنا. اكتب مثلاً نوع العربية وعدد الركاب والميزانية.",q);busy=false;BTN.disabled=false;Q.focus({preventScroll:true})},Math.max(0,500-(Date.now()-t0)))})
 .catch(function(){wait.remove();var b=el("div","bot");b.appendChild(el("p","warn","ما قدرتش أحمّل قايمة العربيات. اتأكد من النت وجرّب تاني."));LOG.appendChild(b);busy=false;BTN.disabled=false})}
$("nq").addEventListener("click",function(){if(busy)return;crit=null;allQ=[];picks=[];LOG.appendChild(el("div","sep","طلب جديد"));$("nq").hidden=true;Q.placeholder="اكتب طلبك الجديد…";Q.focus()});
FORM.addEventListener("submit",function(e){e.preventDefault();var q=Q.value;if(q.trim().length<2){Q.focus();return}Q.value="";Q.style.height="";ask(q)});
Q.addEventListener("keydown",function(e){if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing&&matchMedia("(hover:hover)").matches){e.preventDefault();FORM.requestSubmit()}});
Q.addEventListener("input",function(){Q.style.height="auto";Q.style.height=Math.min(160,Q.scrollHeight)+"px"});
[].forEach.call(D.querySelectorAll("#ex button"),function(b){b.addEventListener("click",function(){ask(b.textContent)})});
addEventListener("load",function(){setTimeout(function(){load().catch(function(){})},1200)});
window.__adv={guess:guess,choose:function(c){return choose(c)},set:function(c,m,f){crit=c;if(m)setMk(m,true);if(f!==undefined)fx=f},load:load,price:price,F:F};
})();</script>'''


def page(site, sold, version):
    import extras, parts
    nav = extras.nav_html(' hidden=""', sold, True, site, True, True).replace(f'<a class="hn-ai" href="{site}advisor/">', f'<a class="hn-ai" href="{site}advisor/" aria-current="page">')
    desc = "اكتب اللي محتاجه بكلامك: الاستخدام، عدد الأفراد والميزانية، ومساعد أفندينا يرشّحلك أنسب العربيات من المعروض فعلاً، بالأسعار وأسباب الترشيح."
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": "رشّحلي عربية — أفندينا موتورز", "url": site + "advisor/", "inLanguage": "ar",
          "isPartOf": {"@type": "WebSite", "name": "أفندينا موتورز", "url": site}}
    js = JS.replace('__OPT__', json.dumps([k for k, _ in OPTS])).replace('__V__', version)
    body = f'''<div class="ah"><h1>رشّحلي عربية</h1><p>اكتب اللي محتاجه بكلامك، وأنا أرشّحلك أنسب العربيات من المعروض عندنا دلوقتي.</p></div>
<div class="sw2" role="group" aria-label="بلد الاستلام"><span>هتستلم في:</span><button type="button" data-c="eg" aria-pressed="true">مصر</button><button type="button" data-c="sa" aria-pressed="false">السعودية</button></div>
<div class="ex" id="ex"><b>جرّب مثلاً:</b>
<button type="button">عربية عائلية 7 راكب هايبرد وميزانيتي 2 مليون ونص جنيه</button>
<button type="button">أبي جيب فخم فيه بانوراما وتبريد مقاعد بحدود 180 ألف ريال</button>
<button type="button">أرخص سيدان موديل 2023 أو أحدث وممشى أقل من 50 ألف</button></div>
<div class="log" id="log" aria-live="polite"></div>
<button class="nq" id="nq" type="button" hidden>↺ طلب جديد</button>
<form class="ask" id="af"><textarea id="q" rows="2" maxlength="600" aria-label="اكتب طلبك" placeholder="مثلاً: SUV للعيلة في حدود 40 ألف دولار"></textarea><button type="submit">رشّحلي</button></form>
<p class="fine">الترشيح من العربيات المعروضة فعلاً على الموقع، وسعر كل عربية هو المكتوب في صفحتها. كلامك بيتبعت لخدمة ذكاء اصطناعي عشان تتفهم طلباتك بس (<a href="{site}privacy/">الخصوصية</a>). تحويل العملة، لو احتجناه، تقريبي: <a href="https://www.exchangerate-api.com" rel="noopener nofollow">Rates By Exchange Rate API</a>.</p>'''
    return f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>رشّحلي عربية — مساعد اختيار السيارة | أفندينا موتورز</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="{site}advisor/"><meta name="theme-color" content="#002838">
<meta property="og:type" content="website"><meta property="og:site_name" content="أفندينا موتورز"><meta property="og:title" content="رشّحلي عربية — أفندينا موتورز"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{site}advisor/"><meta property="og:image" content="{site}assets/og-cover.jpg">
<link rel="icon" type="image/png" sizes="64x64" href="{site}assets/favicon-64.png"><link rel="apple-touch-icon" href="{site}assets/apple-touch-icon.png">
<link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/kufi-arabic-500.woff2">
<style>{parts.FONT}{parts.CSS}{CSS}</style>{extras.nav_css()}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False, separators=(",", ":"))}</script></head>
<body>{nav}
<main>{body}</main>
{parts.footer(site)}
{extras.HEAD_JS}{js}
</body></html>'''


def write(repo, site, rows, names, sold):
    """writes advisor/cars.json and the page; returns the page's address.
    names: [("b"|"m", English, Arabic)] for every make and model on show (for reading a sentence without the model)"""
    import hashlib
    rows = [r for r in rows if r]
    d = os.path.join(repo, 'advisor')
    os.makedirs(d, exist_ok=True)
    data = json.dumps({'v': 1, 'n': len(rows), 'names': names, 'cars': rows}, ensure_ascii=False, separators=(',', ':'))
    open(os.path.join(d, 'cars.json'), 'w', encoding='utf-8').write(data)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(page(site, sold, hashlib.sha256(data.encode()).hexdigest()[:10]))
    return site + 'advisor/'
