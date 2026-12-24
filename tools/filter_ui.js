/* ---- filter sheet: one main list, each row opens its own page (maker → model → trim, year, colour, options…) ---- */
const FS_GROUPS={"ماركات كورية":new Set(BRAND_GROUPS[0][1].map(b=>b[0]))};
const FS_TITLE={b:"اختار الماركة",m:"اختار الموديل",t:"اختار الفئة",y:"سنة الموديل",l:"مكان العربية",f:"الوقود",bd:"نوع العربية",tr:"ناقل الحركة",c:"اللون الخارجي",s:"عدد الكراسي",op:"الكماليات"};
const OPT_GROUPS=[["الشكل الخارجي",["فتحة سقف","فتحة سقف بانوراما","فتحتين سقف","عارضة سقف","جنوط سبور","فوانيس LED","فوانيس متكيفة","فوانيس أوتوماتيك","شنطة كهربا","أبواب سلايد كهربا","أبواب شفط","مرايات بتتطوي كهربا"]],
["الأمان",["كاميرا 360","كاميرا خلفية","كاميرا أمامية","كاميرا داش مدمجة","مساعد ركن أوتوماتيك","حساسات ركن أمامية","حساسات ركن خلفية","مراقبة النقاط العمياء","تحذير الخروج من الحارة","المحافظة على الحارة","تحذير التصادم الأمامي","فرامل طوارئ أوتوماتيك","وسائد جانبية","وسائد ستارية","نظام الثبات ESC","مراقبة ضغط الكاوتش"]],
["الراحة والشاشات",["شاشة على الزجاج HUD","شاشة ونظام ملاحة","نظام صوت بريميوم","شاحن موبايل لاسلكي","شاشات خلفية","تكييف خلفي","مثبت سرعة تكيفي","مثبت سرعة","بلوتوث","تكييف أوتوماتيك","مفتاح ذكي","دخول بدون مفتاح","حساس مطر","فرامل يد كهربا","Auto Hold","تعليق إلكتروني","ستاير أبواب خلفية","ناقل حركة على الدركسيون","تدفئة الدركسيون","مراية ذاتية التعتيم","شاشة أمامية"]],
["الكراسي",["فرش جلد","تبريد كرسي السواق","تبريد كرسي الراكب","تبريد الكراسي الخلفية","تدفئة الكراسي الأمامية","تدفئة الكراسي الخلفية","كرسي سواق كهربا","كرسي راكب كهربا","كراسي خلفية كهربا","كراسي مساج","ذاكرة كرسي السواق","ذاكرة كرسي الراكب"]]];
let fsOptTab=0,fsKeyIn=false,fsView=null;
const fsN=()=>state.cars.filter(c=>passes(c)).length;
const fsAll=()=>state.cars.filter(c=>!c.draft&&(F.sold||c.status!=="sold"));
const fsGo=v=>{fsView=v;if(v==="op")loadOpts();renderSheet()};
const ICON_BACK=["0 0 24 24",'<path d="M9 5l7 7-7 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'];
function fsRow(label,val,view,clear,off){
  const b=h("button",{type:"button",class:"fsr"+(val?" on":""),disabled:off||null},h("span",{class:"l"},label),h("span",{class:"v"},val||""),h("i",{"aria-hidden":"true"}));
  b.dataset.f="row-"+view;b.addEventListener("click",()=>fsGo(view));
  if(!val||!clear)return b;
  const x=h("button",{type:"button",class:"fsx","aria-label":"شيل "+label+" "+val},"×");x.addEventListener("click",()=>{clear();apply()});
  return h("div",{class:"fsrw"},b,x);
}
function fsCheck(label,on,n,set){
  const inp=h("input",{type:"checkbox",checked:on||null,disabled:!n&&!on||null});inp.dataset.f="ck-"+label;inp.addEventListener("change",()=>{set(inp.checked);apply()});
  return h("label",{class:"fck"+(!n&&!on?" zero":"")},inp,h("span",null,label),h("small",null,fmt(n)));
}
/* two handles on one line; the list updates when the finger lifts */
function fsSlider(key,steps,v1,v2,say,set,full){
  const N=steps.length-1,near=(v,d)=>{if(v==null)return d;let i=0;steps.forEach((s,j)=>{if(Math.abs(s-v)<Math.abs(steps[i]-v))i=j});return i};
  let a=near(v1,0),b=near(v2,N);
  const lbl=h("output",{class:"fsl-v"}),fill=h("span",{class:"fsl-f"});
  const mk=(v,name,s)=>{const i=h("input",{type:"range",min:0,max:N,step:1,"aria-label":name});i.value=v;i.dataset.f=key+s;return i};
  const A=mk(a,full+": من","a"),B=mk(b,full+": إلى","b");
  const paint=()=>{const lo=v1!=null&&a===near(v1,0)?v1:steps[a],hi=v2!=null&&b===near(v2,N)?v2:steps[b];
    lbl.textContent=a===0&&b===N?"الكل":a===0?"لحد "+say(hi):b===N?"من "+say(lo):say(lo)+" – "+say(hi);
    A.setAttribute("aria-valuetext",say(steps[a]));B.setAttribute("aria-valuetext",say(steps[b]));
    fill.style.insetInlineStart=a/N*100+"%";fill.style.insetInlineEnd=(100-b/N*100)+"%";A.style.zIndex=a>N/2?3:2};
  A.addEventListener("input",()=>{a=Math.min(+A.value,b);A.value=a;paint()});
  B.addEventListener("input",()=>{b=Math.max(+B.value,a);B.value=b;paint()});
  const done=()=>{set(a===0?null:steps[a],b===N?null:steps[b]);apply()};
  A.addEventListener("change",done);B.addEventListener("change",done);paint();
  return h("div",{class:"fsl"},lbl,h("div",{class:"fsl-t"},h("span",{class:"fsl-l"}),fill,A,B));
}
function fsPriceSteps(){
  const cur=priceCur(),v=state.cars.filter(c=>passes(c,"price")).map(c=>{const e=effPrice(c);return e.currency===cur&&e.price?Number(e.price):0}).filter(x=>x>0);
  if(!v.length)return [];const lo=Math.min(...v),hi=Math.max(...v),out=[];
  for(let d=1e3;d<=1e9;d*=10)for(const m of [1,1.25,1.5,1.75,2,2.25,2.5,2.75,3,3.5,4,4.5,5,6,7,8,9])out.push(m*d);
  const i=out.findIndex(x=>x>lo),j=out.findIndex(x=>x>=hi);return out.slice(Math.max(0,i-1),j+1);
}
function fsMain(){
  const one=F.b.size===1?[...F.b][0]:null,mods=[...F.m],c0=mods.length&&state.cars.find(c=>mKey(c)===mods[0]);
  const sumF=k=>{const fc=FACETS.find(x=>x.k===k);return [...F[k]].map(fc.name).join("، ")};
  const fr=k=>fsRow(FS_TITLE[k],k==="op"?[...F.op].join("، "):sumF(k),k,()=>F[k].clear());
  const kms=[0,1000,5000,10000,15000,20000,25000,30000,40000,50000,60000,70000,80000,90000,100000,120000,150000,200000,300000];
  const maxKm=Math.max(0,...fsAll().map(c=>Number(c.km)||0));const ke=kms.findIndex(x=>x>=maxKm);const ks=kms.slice(0,ke<0?kms.length:ke+1);
  const inKm=()=>{const mk=(v,ph)=>h("input",{type:"number",inputmode:"numeric",min:0,placeholder:ph,"aria-label":"الممشى "+ph,value:v==null?"":v});const a=mk(F.k1,"من كم"),b=mk(F.k2,"إلى كم");
    const go=()=>{let x=a.value===""?null:Math.max(0,+a.value),y=b.value===""?null:Math.max(0,+b.value);if(x!=null&&y!=null&&x>y)[x,y]=[y,x];F.k1=x;F.k2=y;apply()};a.dataset.f="kia";b.dataset.f="kib";a.addEventListener("change",go);b.addEventListener("change",go);return h("div",{class:"fsn"},a,h("span",null,"–"),b)};
  const kb=h("button",{type:"button",class:"f-reset"},fsKeyIn?"الشريط":"إدخال مباشر");kb.addEventListener("click",()=>{fsKeyIn=!fsKeyIn;renderSheet()});
  const seg=h("div",{class:"fseg"},["eg","sa"].map(k=>{const b=h("button",{type:"button","aria-pressed":String(market===k)},MARKETS[k].label);b.dataset.f="mk-"+k;b.addEventListener("click",()=>{market=market===k?null:k;F.p1=F.p2=null;apply()});return b}));
  const cur=priceCur(),ps=cur?fsPriceSteps():[];
  const ck=(k,l)=>fsCheck(l,F.ck.has(k),state.cars.filter(c=>passes(c,"ck")&&[...F.ck].every(x=>x===k||CK[x](c))&&CK[k](c)).length,v=>{v?F.ck.add(k):F.ck.delete(k)});
  const q=h("input",{type:"search",placeholder:"بتدور على عربية إيه؟","aria-label":"بحث",autocomplete:"off",value:$("q").value});q.dataset.f="q";
  q.addEventListener("input",()=>{$("q").value=q.value;clearTimeout(fsMain.t);fsMain.t=setTimeout(apply,250)});
  const nSold=state.cars.filter(c=>!c.draft&&c.status==="sold").length;
  return [h("label",{class:"fsq"},q,svg(["0 0 24 24",'<circle cx="11" cy="11" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 16l4.5 4.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'])),
    h("section",null,
      fsRow("الماركة",[...F.b].map(brandAr).join("، "),"b",()=>{F.b.clear();F.m.clear();F.t.clear()}),
      fsRow("الموديل",mods.map(m=>{const c=state.cars.find(x=>mKey(x)===m);return c?modelName(c):m.split("|")[1]}).join("، "),"m",()=>{F.m.clear();F.t.clear()},!one),
      fsRow("الفئة",[...F.t].map(t=>{const c=state.cars.find(x=>tKey(x)===t);return c?trimOf(c):t.split("|")[2]}).join("، "),"t",()=>F.t.clear(),!(one&&c0&&mods.length===1))),
    h("section",null,
      fsRow("سنة الموديل",F.y1||F.y2?(F.y1&&F.y2?(F.y1===F.y2?F.y1:F.y1+" – "+F.y2):F.y1?F.y1+" وأحدث":"لحد "+F.y2):"","y",()=>{F.y1=F.y2=0}),
      h("div",{class:"fsb"},h("div",{class:"fsh"},h("b",null,"الممشى"),kb),fsKeyIn?inKm():fsSlider("km",ks,F.k1,F.k2,v=>v===0?"زيرو":fmt(v)+" كم",(a,b)=>{F.k1=a;F.k2=b},"الممشى")),
      h("div",{class:"fsb",id:"fsPrice"},h("div",{class:"fsh"},h("b",null,"السعر"),h("small",null,cur?(cur==="SAR"?"شامل التوصيل للرياض":"للاستلام في مصر"):"اختار بلد الاستلام الأول")),seg,
        ps.length>1?fsSlider("pr",ps,F.p1,F.p2,v=>shortN(v,cur)+" "+(CUR[cur]||cur),(a,b)=>{F.p1=a;F.p2=b},"السعر"):null)),
    h("section",null,["l","f","tr","bd","c","s","op"].map(fr)),
    h("section",{class:"fsc"},h("b",null,"حالة العربية"),h("div",{class:"fcg"},ck("zero","زيرو"),fsCheck("وصل حديثاً",F.nw,state.cars.filter(c=>passes(c,"st")&&isNew(c)).length,v=>{F.nw=v}),nSold?fsCheck("اعرض المباعة كمان",F.sold,nSold,v=>{F.sold=v}):null))];
}
function fsPick(label,en,n,on,go){const b=h("button",{type:"button",class:"fsp"+(on?" on":"")+(n?"":" zero"),disabled:!n&&!on||null},h("span",null,label,en?h("small",null,en):null),h("em",null,fmt(n)));b.addEventListener("click",go);return b}
function fsSub(v){
  if(v==="b"){
    const pool=state.cars.filter(c=>passes(c,"car")),n=b=>pool.filter(c=>c.brand===b).length,bs=[...new Set(fsAll().map(c=>c.brand).filter(Boolean))].sort((a,b)=>n(b)-n(a)),ko=FS_GROUPS["ماركات كورية"];
    const row=b=>fsPick(brandAr(b),brandAr(b)===b?null:b,n(b),F.b.has(b),()=>{if(!(F.b.size===1&&F.b.has(b))){F.b.clear();F.m.clear();F.t.clear();F.b.add(b)}fsView="m";apply()});
    return [h("h4",null,"ماركات كورية"),bs.filter(b=>ko.has(b)).map(row),h("h4",null,"ماركات مستوردة"),bs.filter(b=>!ko.has(b)).map(row)].flat();
  }
  if(v==="m"){
    const b=[...F.b][0],pool=state.cars.filter(c=>c.brand===b&&passes(c,"car")),ms=new Map();for(const c of fsAll())if(c.brand===b&&!ms.has(mKey(c)))ms.set(mKey(c),c);
    const n=k=>pool.filter(c=>mKey(c)===k).length,l=[...ms.keys()].sort((x,y)=>n(y)-n(x));
    const row=k=>fsPick(modelName(ms.get(k)),null,n(k),F.m.has(k),()=>{if(!(F.m.size===1&&F.m.has(k))){F.m.clear();F.t.clear();F.m.add(k)}fsView=null;apply()});
    const all=fsPick("كل موديلات "+brandAr(b),null,pool.length,!F.m.size,()=>{F.m.clear();F.t.clear();fsView=null;apply()});
    return l.length>8?[all,h("h4",null,"الأكتر في المعرض"),l.slice(0,6).map(row),h("h4",null,"باقي الموديلات"),l.slice(6).map(row)].flat():[all,...l.map(row)];
  }
  if(v==="t"){
    const mk=[...F.m][0],pool=state.cars.filter(c=>mKey(c)===mk&&passes(c,"car")),ts=new Map();for(const c of fsAll())if(mKey(c)===mk&&trimOf(c))ts.set(tKey(c),trimOf(c));
    const n=k=>pool.filter(c=>tKey(c)===k).length;
    return [...ts.keys()].sort((x,y)=>n(y)-n(x)).map(k=>optRow("checkbox",F.t.has(k),ts.get(k),n(k),on=>{on?F.t.add(k):F.t.delete(k);apply()}));
  }
  if(v==="y")return [h("div",{class:"fsy"},secYear())];
  if(v==="op"){
    if(!OPTS)return [h("p",{class:"fnote",style:"padding:18px 16px"},"جاري تحميل الكماليات…")];
    const pool=state.cars.filter(c=>passes(c)),known=new Set(OPTS.o),g=OPT_GROUPS[fsOptTab];
    const tabs=h("div",{class:"fso-t"},OPT_GROUPS.map((x,i)=>{const s=x[1].filter(o=>F.op.has(o)).length;const b=h("button",{type:"button","aria-pressed":String(i===fsOptTab)},x[0],s?h("i",null,s):null);b.dataset.f="ot"+i;b.addEventListener("click",()=>{fsOptTab=i;renderSheet()});return b}));
    return [tabs,h("p",{class:"fnote",style:"padding:10px 16px 0;margin:0"},"العربيات اللي هتظهر فيها كل الكماليات اللي هتختارها."),...g[1].filter(o=>known.has(o)).map(o=>optRow("checkbox",F.op.has(o),o,pool.filter(c=>hasOpt(c,o)).length,on=>{on?F.op.add(o):F.op.delete(o);apply()}))];
  }
  return [secFacet(FACETS.find(x=>x.k===v))];
}
function renderSheet(){
  const d=$("fSheet");if(!d||!d.open)return;
  if((fsView==="m"&&F.b.size!==1)||(fsView==="t"&&F.m.size!==1))fsView=null;
  const old=d.querySelector(".fs-page"),same=old&&old.dataset.v===String(fsView),st=same?old.scrollTop:(fsView?0:renderSheet.y||0);
  if(old&&old.dataset.v==="null")renderSheet.y=old.scrollTop;
  const ae=d.contains(document.activeElement)&&document.activeElement,fk=ae&&ae.dataset.f,car=fk==="q"?ae.selectionStart:null;
  const n=fsN(),v=fsView;
  const back=h("button",{class:"fsbk",type:"button","aria-label":v?"رجوع":"إغلاق"},svg(ICON_BACK));back.addEventListener("click",()=>v?fsGo(v==="m"?"b":null):d.close());
  const page=h("div",{class:"fs-page"},v?fsSub(v):fsMain());page.dataset.v=String(v);
  const go=h("button",{class:"btn btn-accent",type:"button"},v?"تأكيد ("+fmt(n)+")":n?"بحث ("+fmt(n)+" عربية)":"مفيش عربيات بالمواصفات دي");
  go.addEventListener("click",()=>{if(v)return fsGo(null);fsGoTo=true;d.close()});
  const clr=h("button",{class:"btn btn-line",type:"button"},v?"مسح":"مسح الكل");
  clr.addEventListener("click",()=>{if(!v)return clearAll();if(v==="y"){F.y1=F.y2=0}else F[v].clear();apply()});
  d.replaceChildren(h("div",{class:"fs-top"},back,h("b",null,v?FS_TITLE[v]+(v==="m"?" — "+brandAr([...F.b][0]):""):"البحث عن العربيات")),page,v==="b"||v==="m"?"":h("div",{class:"fs-foot"},clr,go));
  page.scrollTop=st;
  if(fk){const e=[...d.querySelectorAll("[data-f]")].find(x=>x.dataset.f===fk);if(e){e.focus({preventScroll:true});if(car!=null)try{e.setSelectionRange(car,car)}catch(x){}}}
}
/* the phone's back button walks back inside the filter instead of leaving the site */
let fsGoTo=false;
function openSheet(){
  const d=ensureSheet();const s=sheetSec;fsView=({car:F.b.size===1?"m":"b",year:"y"})[s]||(FS_TITLE[s]?s:null);if(fsView==="op")loadOpts();
  if(!d.open){renderSheet.y=0;d.replaceChildren();d.showModal();document.documentElement.style.overflow="hidden";
    try{history.pushState({fs:1},"",location.href)}catch(e){}
    if(!d.dataset.h){d.dataset.h=1;d.addEventListener("cancel",e=>{if(fsView){e.preventDefault();fsGo(fsView==="m"?"b":null)}});
      d.addEventListener("close",()=>{if(history.state&&history.state.fs)history.back();else fsEnd()})}}
  popK=null;renderBar();renderSheet();
  if(s==="km"||s==="price"||s==="mk"||s==="st"){const p=d.querySelector(".fs-page"),t=s==="price"||s==="mk"?$("fsPrice"):s==="km"?p.querySelector(".fsb"):p.lastElementChild;if(t)p.scrollTop=t.offsetTop-p.offsetTop-10}
}
function fsEnd(){writeUrl();if(fsGoTo){fsGoTo=false;setTimeout(()=>$("cars").scrollIntoView({behavior:"smooth"}),30)}}
addEventListener("popstate",()=>{const d=$("fSheet");if(d&&d.open){if(fsView){try{history.pushState({fs:1},"",location.href)}catch(e){}fsGo(fsView==="m"?"b":null)}else d.close()}else fsEnd()});
