/* Pulls cars from the listing page the user has open, in the user's own browser, into one file for the dashboard.
   Reads one car at a time, stops at the first sign the site wants it to stop. */
(()=>{
if(window.__afPull){window.__afPull.open();return}
const host=location.hostname;
if(!/(^|\.)encar\.com$/.test(host)){alert("افتح الأول صفحة عربية أو صفحة بحث على إنكار، وبعدين دوس الزرار.");return}
const API="https://api.encar.com",IMG="https://ci.encar.com",sleep=ms=>new Promise(r=>setTimeout(r,ms)),nf=n=>Number(n||0).toLocaleString("en-US");
const COLOR={"흰색":"White","진주색":"Pearl white","검정색":"Black","쥐색":"Dark gray","은색":"Silver","은회색":"Silver gray","회색":"Gray","명은색":"Bright silver","은하색":"Galaxy silver","청색":"Blue","하늘색":"Sky blue","빨간색":"Red","갈색":"Brown","녹색":"Green","담녹색":"Dark green","연두색":"Light green","청옥색":"Turquoise","갈대색":"Beige","연금색":"Champagne gold","금색":"Gold","주황색":"Orange","노란색":"Yellow","보라색":"Purple","자주색":"Purple","분홍색":"Pink","흰색투톤":"White two-tone","진주투톤":"White two-tone","검정투톤":"Black two-tone","은색투톤":"Silver two-tone","금색투톤":"Gold two-tone","갈색투톤":"Brown two-tone"};
const OPT={"010":"Sunroof","075":"LED headlamps","059":"Power tailgate","024":"Power-folding mirrors","017":"Alloy wheels","062":"Roof rack","082":"Heated steering wheel","084":"Paddle shifters","030":"Auto-dimming mirror","020":"Side airbags","056":"Curtain airbags","055":"Stability control (ESC)","033":"Tire pressure monitoring","088":"Lane departure warning","085":"Front parking sensors","032":"Rear parking sensors","086":"Blind-spot warning","058":"Rear camera","087":"360-degree camera","068":"Cruise control","079":"Adaptive cruise control","095":"Head-up display","094":"Electronic parking brake","023":"Automatic climate control","057":"Smart key","015":"Keyless entry","081":"Rain sensor","097":"Automatic headlights","005":"Navigation","004":"Front AV screen","096":"Bluetooth","014":"Leather seats","021":"Power driver seat","035":"Power passenger seat","022":"Heated front seats","063":"Heated rear seats","051":"Driver seat memory","078":"Passenger seat memory","034":"Ventilated driver seat","077":"Ventilated passenger seat","090":"Ventilated rear seats"};
const PART={"후드":"الكبوت","프론트 휀더":"رفرف أمامي","도어":"باب","트렁크 리드":"باب الشنطة","라디에이터 서포트":"شاسيه الردياتير","쿼터 패널":"رفرف خلفي","루프 패널":"السقف","사이드실 패널":"عتبة جانبية"};
const partAr=t=>{for(const k in PART)if(String(t).includes(k))return PART[k];return String(t)};
const fuel=(f,g)=>/HEV|hybrid|하이브리드/i.test(g)||/\+\s*전기/.test(f)?(/플러그/.test(f)?"Plug-in hybrid":"Hybrid"):/전기|수소/.test(f)?"Electric":/디젤/.test(f)?"Diesel":/LPG/i.test(f)?"LPG":"Gasoline";
const bodyOf=b=>/SUV/.test(b)?"SUV":/RV|승합/.test(b)?"MPV":/경차/.test(b)?"Light car":/화물/.test(b)?"Truck":"Sedan";
class Stop extends Error{}
async function get(u,opt404){
  for(let k=0;;k++){
    let r;try{r=await fetch(u,{credentials:"omit"})}catch(e){if(k<2){await sleep(1500*(k+1));continue}throw new Stop("النت وقع أو الموقع مش بيرد. استنى شوية وجرب تاني.")}
    if(r.ok)return r;
    if(r.status===404&&opt404)return null;
    if(r.status===403||r.status===429)throw new Stop("إنكار طلب نهدّي شوية (كود "+r.status+"). استنى ساعة وكمّل، واسحب عدد أقل في المرة.");
    if(r.status>=500&&k<2){await sleep(2500*(k+1));continue}
    throw new Error("كود "+r.status);
  }
}
const js=async(u,o)=>{const r=await get(u,o);if(!r)return null;try{return await r.json()}catch(e){return null}};
/* ---- where are we: one car, or a search ---- */
function where(){
  const m=(location.pathname+location.search).match(/(?:detail\/|carid=)(\d{6,10})/i);if(m)return {id:m[1]};
  let a="",s="ModifiedDate";
  try{const j=JSON.parse(decodeURIComponent(location.hash.replace(/^#!?/,"")));a=j.action||"";s=j.sort||s}catch(e){}
  if(!a){try{const j=JSON.parse(new URLSearchParams(location.search).get("search")||"{}");a=j.action||"";s=j.sort||s}catch(e){}}
  /* the order comes from the panel, lowest mileage first unless the owner picks newest */
  return a?{q:a,sort:"Mileage"}:{};
}
const listPage=(w,off,n)=>js(API+"/search/car/list/general?count=true&q="+encodeURIComponent(w.q)+"&sr="+encodeURIComponent("|"+w.sort+"|"+off+"|"+n));
/* ---- one car: listing + inspection report + insurance record ---- */
async function readCar(id){
  const v=await js(API+"/v1/readside/vehicle/"+id,true);if(!v||!v.category)return {skip:"مش موجودة (ممكن اتباعت)"};
  const c=v.category,s=v.spec||{},ad=v.advertisement||{},real=String(v.vehicleId||id);
  const [ins,rec]=await Promise.all([js(API+"/v1/readside/inspection/vehicle/"+real,true).catch(e=>{if(e instanceof Stop)throw e;return null}),
    v.vehicleNo?js(API+"/v1/readside/record/vehicle/"+real+"/open?vehicleNo="+encodeURIComponent(v.vehicleNo),true).catch(e=>{if(e instanceof Stop)throw e;return null}):null]);
  const m=ins&&ins.master,det=m&&m.detail||{};
  const outs=(ins&&ins.outers)||[],inn=(ins&&ins.inners)||[];
  const parts=outs.filter(o=>(o.statusTypes||[]).some(t=>t.code==="X"||/교환/.test(t.title||""))).map(o=>partAr(o.type&&o.type.title));
  const ro=rec&&rec.openData?rec:null;
  const grade=[c.gradeEnglishName||c.gradeName||""].join("").replace(/\b(\d),(\d)\b/g,"$1.$2").replace(/\s+/g," ").trim();
  const ym=String(c.yearMonth||"");
  const x={id:real,aliasIds:[...new Set([String(id),real,String(v.manage&&v.manage.dummyVehicleId||"")].filter(Boolean))],
    makeEnglish:c.manufacturerEnglishName||c.manufacturerName||"",modelGroupEnglish:c.modelGroupEnglishName||c.modelGroupName||"",gradeEnglish:grade,gradeDetailEnglish:c.gradeDetailEnglishName||"",
    year:c.formYear||ym.slice(0,4),firstRegistration:ym.length>=6?ym.slice(0,4)+"-"+ym.slice(4,6):"",mileage:s.mileage,displacement:s.displacement||null,seats:s.seatCount||null,
    fuelType:fuel(s.fuelName||"",grade),bodyType:bodyOf(s.bodyName||""),transmission:/수동/.test(s.transmissionName||"")?"Manual":"Automatic",color:COLOR[s.colorName]||s.colorName||"",
    price:ad.price>0&&ad.price<9000000&&!/^9+$/.test(String(ad.price))?ad.price*1e4:null,
    options:[...new Set(((v.options&&v.options.standard)||[]).map(o=>OPT[o]).filter(Boolean))],
    inspectionAccident:m?!!(m.accdient||m.accident):null,inspectionSimpleRepair:m?!!m.simpleRepair:null,inspectionFlooded:m?!!det.waterlog:null,replacedParts:parts,
    recordOpen:!!ro,accidentCount:ro?(ro.myAccidentCnt||0)+(ro.otherAccidentCnt||0):0,ownDamageCount:ro?ro.myAccidentCnt||0:0,otherDamageCount:ro?ro.otherAccidentCnt||0:0,totalLossCount:ro?ro.totalLossCnt||0:0,
    floodDamageCount:ro?(ro.floodTotalLossCnt||0)+(ro.floodPartLossCnt||0):0,wasRentalCar:!!(ro&&(ro.loan||ro.business))||/렌트|영업/.test(JSON.stringify(det.usageChangeTypes||"")),
    isLeaseTakeover:!!ad.leaseRentInfo||/RENT|LEASE/.test(ad.advertisementType||""),sellType:"sale",status:ad.status||"",
    description:String(v.contents&&v.contents.text||"").slice(0,3000)};
  const ph=(v.photos||[]).filter(p=>p.path).sort((a,b)=>String(a.code).localeCompare(String(b.code)));
  x.photosCount=ph.length;x.images=ph.map(p=>IMG+p.path);
  return {x};
}
/* the same strict rule the dashboard uses, plus: the insurance record must be open to read */
function why(x){
  if(x.isLeaseTakeover)return "معروضة إيجار أو تنازل عن إيجار، مش بيع";
  if(!x.price)return "من غير سعر واضح";
  if(x.inspectionAccident===null)return "مفيش تقرير فحص";
  if(x.inspectionAccident)return "حادثة في الفحص";
  if(x.replacedParts.length)return "قطع متغيّرة: "+x.replacedParts.join("، ");
  if(x.inspectionSimpleRepair)return "سمكرة بسيطة";
  if(x.inspectionFlooded||x.floodDamageCount)return "غرق";
  if(x.totalLossCount)return "خسارة كلية";
  if(!x.recordOpen)return "سجل التأمين مقفول";
  if(x.accidentCount)return x.accidentCount+" مطالبات تأمين";
  return "";
}
async function photos(x,n,say){
  const u=x.images.slice(0,n),out=new Array(u.length).fill(null);let i=0,d=0;
  const one=async()=>{while(i<u.length){const k=i++;try{const r=await get(u[k]+"?impolicy=heightRate&rh=696&cw=1160&ch=696&cg=Center");const b=await r.blob();if(/^image\//.test(b.type)&&b.size>2000)out[k]=b}catch(e){if(e instanceof Stop)throw e}say(++d,u.length)}};
  await Promise.all([one(),one(),one()]);return out.filter(Boolean);
}
/* file = "AFPACK1\n" + length of the list (10 digits) + "\n" + list as JSON + the photos one after the other */
function pack(cars){
  const blobs=[];let off=0;
  const list=cars.map(c=>{const o=Object.assign({},c.x);delete o.images;o.photos=c.blobs.map(b=>{const r={o:off,n:b.size,t:b.type};off+=b.size;blobs.push(b);return r});return o});
  const head=new TextEncoder().encode(JSON.stringify({v:1,at:new Date().toISOString(),cars:list}));
  return new Blob(["AFPACK1\n",String(head.length).padStart(10,"0")+"\n",head,...blobs],{type:"application/octet-stream"});
}
/* what this browser already pulled, and what it already turned down for a reason that does not change (accident, claims, replaced parts, an ad that offers the car for rent) */
const KEY="afPulled",KEY2="afRejected2",load=k=>{try{const a=JSON.parse(localStorage.getItem(k)||"[]");return Array.isArray(a)?a:[]}catch(e){return []}};
const remember=(k,ids,max)=>{if(!ids.length)return;try{localStorage.setItem(k,JSON.stringify([...new Set([...load(k),...ids])].slice(-max)))}catch(e){}};
try{localStorage.removeItem("afRejected")}catch(e){}
const TEMP=/مفيش تقرير فحص|سجل التأمين مقفول|من غير سعر/;
/* ---- panel ---- */
const box=document.createElement("div");box.setAttribute("translate","no");box.className="notranslate";box.style.cssText="all:initial;position:fixed;z-index:2147483647;top:12px;right:12px";const R=box.attachShadow({mode:"open"});
R.innerHTML=`<style>*{box-sizing:border-box}section{direction:rtl;width:min(390px,calc(100vw - 24px));max-height:calc(100vh - 24px);display:flex;flex-direction:column;background:#fff;color:#0b1e28;border-radius:16px;box-shadow:0 24px 70px #0007;font:15px/1.6 "Segoe UI",Tahoma,Arial,sans-serif;overflow:hidden}
header{display:flex;align-items:center;justify-content:space-between;background:#002838;color:#fff;padding:11px 16px;font-weight:700}header button{all:unset;cursor:pointer;font-size:22px;line-height:1;padding:4px 8px}
.b{padding:14px 16px;display:grid;gap:11px;overflow:auto}p{margin:0}.m{color:#586873;font-size:13.5px}label{display:flex;justify-content:space-between;align-items:center;gap:10px}label.k{justify-content:flex-start;cursor:pointer}
select{font:inherit;padding:6px 10px;border:1px solid #cfd8de;border-radius:9px;background:#fff;color:inherit}input{width:19px;height:19px;accent-color:#d2241f;margin:0}
.go{font:inherit;font-weight:700;border:0;border-radius:99px;padding:11px;background:#d2241f;color:#fff;cursor:pointer}.go.s{background:#fff;color:#0b1e28;border:1px solid #cfd8de}.go:disabled{opacity:.45;cursor:default}
.bar{height:7px;border-radius:9px;background:#e7ecf0;overflow:hidden}.bar i{display:block;height:100%;width:0;background:#1e7a55;transition:width .3s}
ol{list-style:none;margin:0;padding:0;font-size:13.5px;display:grid;gap:3px;max-height:210px;overflow:auto}li{display:flex;gap:7px;justify-content:space-between;border-bottom:1px solid #eef2f4;padding:3px 0}li.ok b{color:#1e7a55}li.no{color:#7b878e}li span{text-align:left;font-size:12.5px}[hidden]{display:none!important}button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #d2241f;outline-offset:2px}</style>
<section role="dialog" aria-label="سحب العربيات"><header><span>سحب العربيات ببلاش</span><button aria-label="إغلاق">×</button></header><div class="b">
<p id="w"></p><label id="ln">عايز كام عربية؟<select id="n"><option>5</option><option selected>10</option><option>20</option><option>30</option><option>50</option><option>100</option></select></label>
<label id="lo">يبدأ بـ<select id="o"><option value="Mileage" selected>الأقل ممشى</option><option value="ModifiedDate">الأحدث إعلاناً</option></select></label>
<label>صور لكل عربية<select id="ph"><option>5</option><option selected>10</option></select></label>
<label class="k" id="lc"><input type="checkbox" id="c" checked>السليم بس (بدون حوادث أو تأمين أو قطع متغيّرة)</label>
<p class="m">الإعلان المعروض للإيجار أو تنازل عن إيجار مش بيتسحب. العربية اللي كانت إيجار قبل كده وسليمة بتتسحب عادي.</p>
<label class="k" id="ls"><input type="checkbox" id="s" checked>تخطّى اللي اتسحبت أو اترفضت قبل كده</label>
<button class="go" id="g">ابدأ السحب</button><div class="bar" id="br" hidden><i></i></div><p class="m" id="t" role="status" style="white-space:pre-line"></p><button class="go s" id="x" hidden>وقّف ونزّل اللي اتسحب</button><ol id="l"></ol></div></section>`;
const $=i=>R.getElementById(i);let W=where(),busy=false,halt=false,total=0;
const say=t=>{$("t").textContent=t};
function line(ok,name,note){const li=document.createElement("li");li.className=ok?"ok":"no";const b=document.createElement("b");b.textContent=(ok?"✓ ":"– ")+name;const s=document.createElement("span");s.textContent=note;li.append(b,s);$("l").prepend(li)}
async function look(){
  W=where();if(W.q)W.sort=$("o").value;$("ln").hidden=$("ls").hidden=$("lo").hidden=!W.q;$("g").disabled=!(W.id||W.q);
  if(W.id){$("w").textContent="هيسحب العربية المفتوحة دي.";$("lc").hidden=true;return}
  $("lc").hidden=false;
  if(!W.q){$("w").textContent="اعمل بحث الأول (اختار الماركة والموديل والسنة…) وبعدين دوس الزرار تاني.";return}
  $("w").textContent="بيعد نتايج البحث…";
  try{const j=await listPage(W,0,1);total=j&&j.Count||0;$("w").textContent="البحث المفتوح فيه "+nf(total)+" عربية. هيبدأ "+(W.sort==="Mileage"?"بالأقل ممشى":"بالأحدث")+"."+(total>2000?" ضيّق البحث بالموديل والسنة عشان يجيب اللي محتاجه.":"");$("g").disabled=!total}catch(e){$("w").textContent=e.message}
}
const nameOf=x=>[x.makeEnglish,x.modelGroupEnglish,x.year].join(" ");
/* the new search pages change the address without reloading: notice it, so the panel never works on an older search */
const moved=()=>{const w=where();return (w.id||"")!==(W.id||"")||(w.q||"")!==(W.q||"")};
setInterval(()=>{if(!busy&&box.isConnected&&moved())look()},1500);
async function run(){
  const want=W.id?1:+$("n").value,np=+$("ph").value,clean=!W.id&&$("c").checked,skip=new Set(!W.id&&$("s").checked?[...load(KEY),...(clean?load(KEY2):[])]:[]),got=[],did=new Set(),no=[],whys={};let read=0,off=0,err="",jumped=0,rent="",out=false,twin=0;
  if(moved()){await look();if(!(W.id||(W.q&&total)))return}
  if(W.q)W.sort=$("o").value;busy=true;halt=false;$("g").hidden=true;$("x").hidden=!W.q;$("br").hidden=false;$("l").textContent="";
  const bar=k=>{$("br").firstChild.style.width=Math.min(100,k*100)+"%"};bar(0);
  try{
    let ids=W.id?[W.id]:[];const cap=Math.max(60,want*8);
    /* lowest-mileage order stays put, so its pages are read as they are needed. The newest-first list
       reshuffles every few seconds: there the ids are taken in one quick pass first */
    const lazy=!!W.q&&W.sort==="Mileage";let at=0;
    if(W.q&&!lazy){const lim=Math.min(total,1500),all=new Set();
      for(let o=0;o<lim&&!halt;o+=50){say("بيجمع قايمة العربيات… "+nf(ids.length)+" من "+nf(lim));const j=await listPage(W,o,50);const pg=((j&&j.SearchResults)||[]).map(r=>String(r.Id));if(!pg.length)break;for(const i of pg)if(!all.has(i)){all.add(i);ids.push(i)}await sleep(150)}}
    while(got.length<want&&!halt){
      if(!ids.length&&lazy&&at<total&&read<cap){const j=await listPage(W,at,50);at+=50;ids=((j&&j.SearchResults)||[]).map(r=>String(r.Id))}
      if(!ids.length){out=true;break}
      if(read>=cap)break;
      const id=ids.shift();if(did.has(id)){twin++;continue}if(skip.has(id)){jumped++;continue}did.add(id);read++;
      say("بيفحص عربية رقم "+read+" · "+(clean?"سليمة":"اتسحبت")+" لحد دلوقتي "+got.length+" من "+want+(jumped?" · اتخطّى "+jumped+" من قبل كده":""));
      let r;try{r=await readCar(id)}catch(e){if(e instanceof Stop)throw e;r={skip:e.message}}
      if(!r.x){line(false,"عربية "+id,r.skip);await sleep(400);continue}
      const x=r.x;if(x.id!==id&&(did.has(x.id)||skip.has(x.id))){twin++;read--;line(false,nameOf(x),"نفس العربية بإعلان تاني");continue}x.aliasIds.forEach(a=>did.add(a));
      const w=why(x),never=x.isLeaseTakeover?"معروضة إيجار أو تنازل عن إيجار، مش بيع":"";
      if(never||(clean&&w)){const t=never||w;if(never)rent=never;const k=t.replace(/^\d+ /,"").replace(/:.*$/,"").replace("، مش بيع","");whys[k]=(whys[k]||0)+1;line(false,nameOf(x),t);if(!TEMP.test(t))no.push(...x.aliasIds);await sleep(400);continue}
      const bl=await photos(x,np,(a,b)=>{say("بينزّل صور "+nameOf(x)+": "+a+" من "+b);bar((got.length+a/b)/want)});
      if(!bl.length){line(false,nameOf(x),"الصور ما نزلتش");continue}
      got.push({x,blobs:bl});line(true,nameOf(x),nf(x.mileage)+" كم · "+(x.price?nf(x.price/1e4)+" مان وون":"—")+(x.wasRentalCar?" · كانت إيجار":"")+(w?" · ⚠ "+w:""));bar(got.length/want);await sleep(500);
    }
  }catch(e){err=e.message||String(e)}
  busy=false;$("g").hidden=false;$("g").textContent="اسحب تاني";$("x").hidden=true;remember(KEY2,no,30000);
  if(!err&&!halt)bar(1);
  const nno=Object.values(whys).reduce((a,b)=>a+b,0),tally=W.q&&read?"\nاتفحص "+nf(read)+" عربية: "+got.length+" اتسحبت"+(nno?" · "+nno+" اترفضت ("+Object.entries(whys).sort((a,b)=>b[1]-a[1]).map(e=>e[0]+" "+e[1]).join(" · ")+")":"")+(twin?" · "+twin+" إعلان متكرر لنفس العربيات":"")+"."+(out&&got.length<want?" دي كل اللي ينفع في البحث ده، مفيش عربيات تانية.":""):"";
  window.__afPull.last=got;
  if(!got.length){say(err||(W.id?(rent?"العربية دي ما اتسحبتش: "+rent+". الأداة مش بتسحب الإعلانات المعروضة للإيجار.":"العربية دي ما اتسحبتش."):!read&&jumped?"كل عربيات البحث ده ("+jumped+") اتسحبت أو اترفضت قبل كده. غيّر البحث.":"ملقيتش عربيات جديدة بالشروط دي في "+read+" عربية اتفحصت"+(jumped?" (واتخطّى "+jumped+" من قبل كده)":"")+". وسّع البحث أو شيل علامة «السليم بس»."+tally));return}
  const f=pack(got),name="afandina-"+new Date().toISOString().slice(0,10)+"-"+got.length+"-"+Date.now().toString(36).slice(-4)+".afpack";
  window.__afPull.file=f;if(!window.__afPull.dry){const a=document.createElement("a");a.href=URL.createObjectURL(f);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),6e4)}
  remember(KEY,got.flatMap(c=>c.x.aliasIds),8000);
  say((err?err+" — ":"")+"خلص ✓ "+got.length+" عربية في ملف "+name+" ("+(f.size/1048576).toFixed(1)+" ميجا)"+(jumped?" · اتخطّى "+jumped+" من قبل كده":"")+". ارفعه من الداشبورد."+(got.length>=want&&W.q&&!out?" دوس «اسحب تاني» يكمّل على اللي بعدهم.":"")+tally);
}
$("g").onclick=()=>{if(!busy)run()};$("o").onchange=()=>{if(!busy)look()};$("x").onclick=()=>{halt=true;say("بيوقّف بعد العربية دي…")};
R.querySelector("header button").onclick=()=>{halt=true;box.remove()};
addEventListener("hashchange",()=>{if(!busy&&box.isConnected)look()});
window.__afPull={open(){if(!box.isConnected)document.documentElement.append(box);if(!busy)look()},run,root:R,where,readCar,why};
window.__afPull.open();
})();
