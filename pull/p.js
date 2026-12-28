/* Works on two sites. Pulls cars from the listing page the user has open, in the user's own browser, into one file for the dashboard.
   Reads one car at a time, stops at the first sign the site wants it to stop. */
(()=>{
if(window.__afPull){window.__afPull.open();return}
const host=location.hostname;
const KC=/(^|\.)kcar\.com$/.test(host),SITE=KC?"K Car":"إنكار";
if(!KC&&!/(^|\.)encar\.com$/.test(host)){alert("افتح الأول صفحة عربية أو صفحة بحث على Encar أو K Car، وبعدين دوس الزرار.");return}
const API="https://api.encar.com",IMG="https://ci.encar.com",sleep=ms=>new Promise(r=>setTimeout(r,ms)),nf=n=>Number(n||0).toLocaleString("en-US");
const COLOR={"흰색":"White","진주색":"Pearl white","검정색":"Black","쥐색":"Dark gray","은색":"Silver","은회색":"Silver gray","회색":"Gray","명은색":"Bright silver","은하색":"Galaxy silver","청색":"Blue","하늘색":"Sky blue","빨간색":"Red","갈색":"Brown","녹색":"Green","담녹색":"Dark green","연두색":"Light green","청옥색":"Turquoise","갈대색":"Beige","연금색":"Champagne gold","금색":"Gold","주황색":"Orange","노란색":"Yellow","보라색":"Purple","자주색":"Purple","분홍색":"Pink","흰색투톤":"White two-tone","진주투톤":"White two-tone","검정투톤":"Black two-tone","은색투톤":"Silver two-tone","금색투톤":"Gold two-tone","갈색투톤":"Brown two-tone"};
const OPT={"001":"ABS","002":"Electronic suspension","003":"CD player","004":"Front AV screen","005":"Navigation","010":"Sunroof","014":"Leather seats","015":"Keyless entry","017":"Alloy wheels","019":"Traction control (TCS)","020":"Side airbags","021":"Power driver seat","022":"Heated front seats","023":"Automatic climate control","024":"Power-folding mirrors","026":"Driver airbag","027":"Passenger airbag","029":"HID headlamps","030":"Auto-dimming mirror","031":"Steering wheel controls","032":"Rear parking sensors","033":"Tire pressure monitoring","034":"Ventilated driver seat","035":"Power passenger seat","051":"Driver seat memory","054":"Rear AV screen","055":"Stability control (ESC)","056":"Curtain airbags","057":"Smart key","058":"Rear camera","059":"Power tailgate","062":"Roof rack","063":"Heated rear seats","068":"Cruise control","071":"AUX port","072":"USB port","075":"LED headlamps","077":"Ventilated passenger seat","078":"Passenger seat memory","079":"Adaptive cruise control","080":"Soft-close doors","081":"Rain sensor","082":"Heated steering wheel","083":"Power steering column","084":"Paddle shifters","085":"Front parking sensors","086":"Blind-spot warning","087":"360-degree camera","088":"Lane departure warning","089":"Power rear seats","090":"Ventilated rear seats","091":"Massage seats","092":"Rear door sunshades","093":"Rear window sunshade","094":"Electronic parking brake","095":"Head-up display","096":"Bluetooth","097":"Automatic headlights"};
/* a group code ticked with none of its own lines (seats: power, heated, memory, ventilated) still means the car has it */
const OPT_GROUP=[["006",["021","035","089"],"Power driver seat"],["007",["022","063"],"Heated front seats"],["008",["051","078"],"Driver seat memory"],["009",["034","077","090"],"Ventilated driver seat"]];
/* the factory options the first owner paid for, as each site names and describes them: the place where a panoramic roof,
   a surround camera, a power tailgate or power seats are spelled out */
const FACT=[[/(파노라마|파노라믹)\s*(글라스\s*)?(선루프|썬루프|루프)|와이드\s*(선|썬)루프|비전\s*루프/,"Panoramic sunroof"],[/듀얼\s*(선|썬)루프/,"Dual sunroof"],[/(선|썬)루프/,"Sunroof"],[/(서라운드|어라운드)\s*뷰|360\s*도?\s*(카메라|뷰)/,"360-degree camera"],
[/(파워|전동식?|스마트)\s*(테일\s*게이트|트렁크)/,"Power tailgate"],[/운전석[^,]{0,14}(파워|전동)|(파워|전동)\s*시트[^,]{0,10}운전석/,"Power driver seat"],[/(동승석|조수석)[^,]{0,14}(파워|전동)|(파워|전동)\s*시트[^,]{0,10}(동승석|조수석)/,"Power passenger seat"],
[/헤드업\s*디스플레이|HUD/,"Head-up display"],[/(스마트|어댑티브)\s*크루즈/,"Adaptive cruise control"],[/무선\s*충전/,"Wireless phone charger"],[/빌트인\s*캠/,"Built-in dash cam"],
[/BOSE|KRELL|크렐|렉시콘|Lexicon|뱅앤올룹슨|Bang|JBL|메리디안|Meridian|하만|Harman|부메스터|Burmester|프리미엄\s*사운드/i,"Premium sound system"],
[/(운전석|앞좌석|1열)[^,]{0,8}통풍/,"Ventilated driver seat"],[/(동승석|조수석|앞좌석|1열)[^,]{0,8}통풍/,"Ventilated passenger seat"],[/(뒷좌석|2열|후석)[^,]{0,8}통풍/,"Ventilated rear seats"],[/(뒷좌석|2열|후석)[^,]{0,8}열선/,"Heated rear seats"],
[/열선\s*스티어링|스티어링\s*휠\s*열선|히티드\s*스티어링/,"Heated steering wheel"],[/마사지|에르고\s*모션/,"Massage seats"],[/전방\s*충돌\s*방지|자동\s*긴급\s*제동/,"Automatic emergency braking"],[/후측방\s*(충돌|모니터|경보)/,"Blind-spot warning"],
[/(차로|차선)\s*유지/,"Lane keeping assist"],[/원격\s*스마트\s*주차|주차\s*조향|파킹\s*어시스트/,"Parking assist"],[/에어\s*서스펜션|전자제어\s*서스펜션/,"Electronic suspension"],[/고스트\s*도어/,"Soft-close doors"],
[/(2열|뒷좌석|후석)[^,]{0,10}(모니터|엔터테인먼트)/,"Rear AV screen"],[/(후석|리어|3존|3-존)[^,]{0,6}에어컨/,"Rear air conditioning"],[/오토\s*홀드/,"Auto hold"]];
function factory(list){
  const out=[];
  for(const [n,d] of list){
    /* notes after the mark say what the package needs or drops; a clause that says "not fitted" is not a feature */
    const t=(String(n||"")+" , "+String(d||"").split("※")[0]).replace(/&amp;/g,"&").split(/[,\n]/).filter(c=>!/미적용|제외|삭제|불가/.test(c)).join(" , ");
    for(const [re,l] of FACT)if(re.test(t))out.push(l);
  }
  return out;
}
/* one line per feature, the way the dashboard writes them: the wider roof and the smarter cruise replace the plain ones */
function optList(a){
  let o=[...new Set(a.filter(Boolean))];
  if(o.includes("Panoramic sunroof")||o.includes("Dual sunroof"))o=o.filter(x=>x!=="Sunroof");
  if(o.includes("Adaptive cruise control"))o=o.filter(x=>x!=="Cruise control");
  return o;
}
const KEYOPT=[["Panoramic sunroof","بانوراما"],["Dual sunroof","فتحتين سقف"],["360-degree camera","كاميرا 360"],["Power tailgate","شنطة كهربا"],["Power driver seat","كرسي سواق كهربا"],["Power passenger seat","كرسي راكب كهربا"]];
const optNote=x=>{const k=KEYOPT.filter(([e])=>x.options.includes(e)).map(e=>e[1]);return x.options.length?x.options.length+" أوبشن"+(k.length?" ("+k.join("، ")+")":""):"البايع ما كتبش أوبشن"};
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
    if(r.status===403||r.status===429)throw new Stop(SITE+" طلب نهدّي شوية (كود "+r.status+"). استنى ساعة وكمّل، واسحب عدد أقل في المرة.");
    if(r.status>=500&&k<2){await sleep(2500*(k+1));continue}
    throw new Error("كود "+r.status);
  }
}
const js=async(u,o)=>{const r=await get(u,o);if(!r)return null;try{return await r.json()}catch(e){return null}};
/* ---- where are we: one car, or a search ---- */
function where(){
  if(KC)return kcWhere();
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
  const std=((v.options&&v.options.standard)||[]).map(String),picked=((v.options&&v.options.choice)||[]).map(String);
  const [ins,rec,choice]=await Promise.all([js(API+"/v1/readside/inspection/vehicle/"+real,true).catch(e=>{if(e instanceof Stop)throw e;return null}),
    v.vehicleNo?js(API+"/v1/readside/record/vehicle/"+real+"/open?vehicleNo="+encodeURIComponent(v.vehicleNo),true).catch(e=>{if(e instanceof Stop)throw e;return null}):null,
    picked.length?js(API+"/v1/readside/vehicles/car/"+real+"/options/choice",true).catch(e=>{if(e instanceof Stop)throw e;return null}):null]);
  const paid=(Array.isArray(choice)?choice:[]).filter(o=>o&&picked.includes(String(o.optionCd)));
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
    options:optList([...std.map(o=>OPT[o]),...OPT_GROUP.filter(([g,kids])=>std.includes(g)&&!kids.some(k=>std.includes(k))).map(g=>g[2]),...factory(paid.map(o=>[o.optionName,o.description]))]),
    inspectionAccident:m?!!(m.accdient||m.accident):null,inspectionSimpleRepair:m?!!m.simpleRepair:null,inspectionFlooded:m?!!det.waterlog:null,replacedParts:parts,
    recordOpen:!!ro,accidentCount:ro?(ro.myAccidentCnt||0)+(ro.otherAccidentCnt||0):0,ownDamageCount:ro?ro.myAccidentCnt||0:0,otherDamageCount:ro?ro.otherAccidentCnt||0:0,totalLossCount:ro?ro.totalLossCnt||0:0,
    floodDamageCount:ro?(ro.floodTotalLossCnt||0)+(ro.floodPartLossCnt||0):0,wasRentalCar:!!(ro&&(ro.loan||ro.business))||/렌트|영업/.test(JSON.stringify(det.usageChangeTypes||"")),
    isLeaseTakeover:!!ad.leaseRentInfo||/RENT|LEASE/.test(ad.advertisementType||""),sellType:"sale",status:ad.status||"",firstAd:String(v.manage&&(v.manage.firstAdvertisedDateTime||v.manage.registDateTime)||""),
    description:String(v.contents&&v.contents.text||"").slice(0,3000)};
  const ph=(v.photos||[]).filter(p=>p.path).sort((a,b)=>String(a.code).localeCompare(String(b.code)));
  x.optionsCount=x.options.length;x.photosCount=ph.length;x.images=ph.map(p=>IMG+p.path);
  return {x};
}
/* ---- K Car: the list comes from the page's own search (its own sort and its own "more"), each car from its detail record ---- */
const KAPI="https://api.kcar.com";
const KMAKE={"현대":"Hyundai","기아":"Kia","제네시스":"Genesis","KGM":"KG_Mobility_Ssangyong","KG모빌리티":"KG_Mobility_Ssangyong","쌍용":"KG_Mobility_Ssangyong","르노코리아":"Renault Korea","르노삼성":"Renault Korea","르노":"Renault Korea","쉐보레":"Chevrolet","벤츠":"Mercedes-Benz","아우디":"Audi","테슬라":"Tesla","볼보":"Volvo","렉서스":"Lexus","포르쉐":"Porsche","도요타":"Toyota","미니":"Mini","랜드로버":"Land Rover","폭스바겐":"Volkswagen","포드":"Ford","폴스타":"Polestar","지프":"Jeep","혼다":"Honda","링컨":"Lincoln","푸조":"Peugeot","캐딜락":"Cadillac","마세라티":"Maserati","재규어":"Jaguar","인피니티":"Infiniti","닛산":"Nissan","시트로엥":"Citroen"};
const KMODEL=[[/아이오닉\s?(\d)/,"Ioniq $1"],["아이오닉","Ioniq"],["그랜저","Grandeur"],["쏘나타","Sonata"],["아반떼","Avante"],["싼타페","Santa Fe"],["투싼","Tucson"],["팰리세이드","Palisade"],["코나","Kona"],["캐스퍼","Casper"],["베뉴","Venue"],["스타리아","Staria"],["스타렉스","Starex"],["넥쏘","Nexo"],["벨로스터","Veloster"],["엑센트","Accent"],["포터","Porter"],["맥스크루즈","Maxcruz"],["에쿠스","Equus"],["아슬란","Aslan"],
["모닝","Morning"],[/(^|\s)레이(\s|$)/,"Ray"],["쏘렌토","Sorento"],["스포티지","Sportage"],["카니발","Carnival"],["셀토스","Seltos"],["니로","Niro"],["모하비","Mohave"],["스팅어","Stinger"],["쏘울","Soul"],["스토닉","Stonic"],["봉고","Bongo"],["타스만","Tasman"],["카렌스","Carens"],["프라이드","Pride"],
["토레스","Torres"],["티볼리","Tivoli"],["렉스턴 스포츠","Rexton Sports"],["렉스턴","Rexton"],["코란도","Korando"],["액티언","Actyon"],["무쏘","Musso"],
["그랑 콜레오스","Grand Koleos"],["아르카나","Arkana"],["캡처","Captur"],["클리오","Clio"],["마스터","Master"],
["스파크","Spark"],["말리부","Malibu"],["트랙스","Trax"],["트레일블레이저","Trailblazer"],["이쿼녹스","Equinox"],["트래버스","Traverse"],["콜로라도","Colorado"],["올란도","Orlando"],["크루즈","Cruze"],["임팔라","Impala"],["볼트","Bolt"],["타호","Tahoe"],
["익스플로러","Explorer"],["머스탱","Mustang"],["레인지로버 스포츠","Range Rover Sport"],["레인지로버 벨라","Range Rover Velar"],["레인지로버 이보크","Range Rover Evoque"],["레인지로버","Range Rover"],["디스커버리","Discovery"],["디펜더","Defender"],["에스컬레이드","Escalade"],["랭글러","Wrangler"],["체로키","Cherokee"],["카이엔","Cayenne"],["마칸","Macan"],["파나메라","Panamera"],["타이칸","Taycan"],["모델\\s?([3SXY])","Model $1"]];
const KTRIM=[["가솔린","Gasoline"],["디젤","Diesel"],["터보","Turbo"],["플러그인","Plug-in"],["하이브리드","Hybrid"],["인승","-seater"],["프레스티지","Prestige"],["노블레스","Noblesse"],["시그니처","Signature"],["그래비티","Gravity"],["캘리그래피","Calligraphy"],["익스클루시브","Exclusive"],["프리미엄","Premium"],["모던","Modern"],["스마트","Smart"],["인스퍼레이션","Inspiration"],["럭셔리","Luxury"],["트렌디","Trendy"],["르블랑","Le Blanc"],["스포츠","Sport"],["스페셜","Special"],["플래티넘","Platinum"],["블랙","Black"],["에디션","Edition"],["마스터즈","Masters"],["베스트","Best"],["셀렉션","Selection"],["초이스","Choice"],["플러스","Plus"],["스탠다드","Standard"],["디럭스","Deluxe"],["어스","Earth"],["에어","Air"],["라이트","Light"],["롱레인지","Long Range"],["하이리무진","Hi-Limousine"],["리무진","Limousine"],["라운지","Lounge"],["투어러","Tourer"],["투어링","Touring"],["엣지","Edge"],["어드벤처","Adventure"],["밸류","Value"],["퍼포먼스","Performance"],["컴포트","Comfort"],["에센셜","Essential"],["아방가르드","Avantgarde"],["라인","Line"],["쿠페","Coupe"],["세단","Sedan"],["카브리올레","Cabriolet"],["컨버터블","Convertible"],["그란","Gran"],["밴","Van"]];
const KOPT=[[/파노라마/,"Panoramic sunroof"],[/(선|썬)루프/,"Sunroof"],[/LED\s*헤드/,"LED headlamps"],[/HID/,"HID headlamps"],[/어댑티브\s*헤드/,"Adaptive headlamps"],[/(전동|파워)\s*(식\s*)?(트렁크|테일)/,"Power tailgate"],[/전동\s*접이/,"Power-folding mirrors"],[/알루미늄\s*휠|알로이/,"Alloy wheels"],[/루프\s*랙/,"Roof rack"],[/(스티어링\s*휠|핸들)\s*열선|열선\s*(핸들|스티어링)/,"Heated steering wheel"],[/스티어링\s*휠\s*리모컨/,"Steering wheel controls"],[/패들\s*시프트/,"Paddle shifters"],[/ECM/,"Auto-dimming mirror"],[/에어백\s*:\s*사이드/,"Side airbags"],[/에어백\s*:\s*커튼/,"Curtain airbags"],[/에어백\s*:\s*운전석/,"Driver airbag"],[/에어백\s*:\s*(조수석|동승석)/,"Passenger airbag"],[/ABS/,"ABS"],[/ECS|전자제어\s*서스펜션/,"Electronic suspension"],[/차체자세|ESP|VDC|ESC/,"Stability control (ESC)"],[/TPMS|타이어\s*공기압/,"Tire pressure monitoring"],[/LDWS|차선\s*이탈/,"Lane departure warning"],[/자동\s*긴급\s*제동/,"Automatic emergency braking"],[/경사로|HAC/,"Hill-start assist"],[/감지센서\s*:\s*전방|전방\s*감지/,"Front parking sensors"],[/감지센서\s*:\s*후방|후방\s*감지/,"Rear parking sensors"],[/후측방/,"Blind-spot warning"],[/어라운드|서라운드|360/,"360-degree camera"],[/카메라\s*:\s*후방|후방\s*카메라/,"Rear camera"],[/카메라\s*:\s*전방|전방\s*카메라/,"Front camera"],[/스마트\s*크루즈|어댑티브\s*크루즈/,"Adaptive cruise control"],[/크루즈/,"Cruise control"],[/헤드업|HUD/,"Head-up display"],[/전자식\s*파킹/,"Electronic parking brake"],[/오토\s*에어컨|풀오토/,"Automatic climate control"],[/스마트\s*키/,"Smart key"],[/무선\s*도어|키리스/,"Keyless entry"],[/레인\s*센서/,"Rain sensor"],[/오토\s*라이트/,"Automatic headlights"],[/내비게이션/,"Navigation"],[/블루투스/,"Bluetooth"],[/USB/,"USB port"],[/AUX/,"AUX port"],[/가죽\s*시트/,"Leather seats"],[/전동시트\s*:\s*운전석/,"Power driver seat"],[/전동시트\s*:\s*(조수석|동승석)/,"Power passenger seat"],[/전동시트\s*:\s*뒷/,"Power rear seats"],[/열선시트\s*:\s*(운전석|조수석|동승석)/,"Heated front seats"],[/열선시트\s*:\s*뒷/,"Heated rear seats"],[/통풍시트\s*:\s*운전석/,"Ventilated driver seat"],[/통풍시트\s*:\s*(조수석|동승석)/,"Ventilated passenger seat"],[/통풍시트\s*:\s*뒷/,"Ventilated rear seats"],[/메모리시트\s*:\s*운전석/,"Driver seat memory"],[/메모리시트\s*:\s*(조수석|동승석)/,"Passenger seat memory"],[/마사지/,"Massage seats"],[/무선\s*충전/,"Wireless phone charger"],[/오토\s*홀드/,"Auto hold"],[/슬라이딩\s*도어/,"Power sliding doors"],[/주차\s*조향/,"Parking assist"],[/스탑앤고|ISG/,"Auto start-stop"],[/고스트\s*도어/,"Soft-close doors"]];
const HAN=/[\u3131-\u318e\uac00-\ud7a3]/,title=t=>String(t).toLowerCase().replace(/\b[a-z]/g,c=>c.toUpperCase());
function kcModel(n,hist){
  n=String(n||"").replace(/\s*\([^)]*\)/g," ");
  for(const [k,e] of KMODEL){if(k instanceof RegExp||/\\/.test(k)){const m=n.match(k instanceof RegExp?k:new RegExp(k));if(m)return e.replace("$1",m[1]||"")}else if(n.includes(k))return e}
  const t=n.replace(/시리즈/g,"-Series").replace(/-?클래스/g,"-Class").split(/\s+/).filter(w=>w&&!HAN.test(w)&&!/^(the|new|all)$/i.test(w));
  while(t.length>1&&/^[A-Z]{1,2}\d{2,3}$/.test(t[t.length-1]))t.pop();
  if(t.length)return t.join(" ");
  const en=(String(hist||"").match(/\(([A-Za-z0-9 .\-]+)\)/)||[])[1];
  return en?title(en):n.trim();
}
function kcTrim(g,model){
  let t=String(g||"");for(const [k,e] of KTRIM)t=t.split(k).join(" "+e+" ");
  t=t.split(/\s+/).filter(w=>w&&!HAN.test(w)).join(" ").replace(/(\d) -seater/g,"$1-seater").replace(/-\s+/g,"-").replace(/\s+/g," ").trim();
  return /하이브리드/.test(model||"")&&!/HEV|Hybrid/i.test(t)?("HEV "+t.replace(/\bGasoline( Turbo)?\b/,"")).replace(/\s+/g," ").trim():t;
}
function kcVue(){
  const el=document.querySelector("#app")||document.querySelector("#__nuxt"),root=el&&el.__vue__;if(!root)return null;
  const walk=(c,d,f)=>{if(f(c))return c;if(d>16)return null;for(const x of c.$children||[]){const r=walk(x,d+1,f);if(r)return r}return null};
  const top=walk(root,0,c=>c.activeWholeTab!==undefined);if(top&&top.activeWholeTab&&top.activeWholeTab!=="b2cCarList")return null;
  const ct=walk(root,0,c=>c.drctList&&c.searchCondByTab);if(!ct)return null;
  const cl=walk(ct,0,c=>c.$listeners&&c.$listeners.loadMore);return cl?{ct,cl}:null;
}
const kcRows=()=>{const k=kcVue();return (k&&k.ct.drctList&&k.ct.drctList.rows)||[]},kcTotal=()=>{const k=kcVue();return Number(k&&k.ct.drctList&&k.ct.drctList.totalCnt)||0};
function kcWhere(){
  const m=location.href.match(/i_sCarCd=([A-Z]{2}\d{6,10})/);if(m&&/detail/i.test(location.pathname))return {id:m[1]};
  const k=kcVue();if(!k)return {};let c="";try{c=JSON.stringify(k.ct.searchCond)}catch(e){}
  return {q:"kc|"+c,sort:"milg:asc"};
}
/* the page re-runs its own search when its sort changes */
async function kcSort(sort){
  const k=kcVue();if(!k)throw new Stop("صفحة البحث اتقفلت. افتحها تاني ودوس الزرار.");
  if(k.ct.searchCondByTab.orderBy===sort)return;
  const old=k.ct.drctList.rows;k.ct.searchCondByTab.orderBy=sort;
  for(let i=0;i<40;i++){await sleep(250);const r=kcRows();if(r!==old&&r.length)return}
}
/* the next rows, the way the page loads them when the visitor scrolls down */
async function kcMore(){
  const k=kcVue();if(!k)return false;const n=k.ct.drctList.rows.length;if(n>=kcTotal())return false;
  k.cl.$emit("loadMore");for(let i=0;i<40;i++){await sleep(250);if(kcRows().length>n)return true}return false;
}
async function kcRead(id){
  const j=await js(KAPI+"/bc/car-info-detail-of-ng?i_sCarCd="+encodeURIComponent(id)+"&i_sPassYn=N&bltbdKnd=CM050",true),d=j&&j.data,v=d&&d.rvo;
  if(!v||!v.carCd)return {skip:"مش موجودة (ممكن اتباعت)"};
  if(v.statCdNm&&v.statCdNm!=="판매중")return {skip:"مش معروضة للبيع دلوقتي"};
  const h=d.carhistory&&d.carhistory.rsltCd==="000"?d.carhistory:null,num=k=>h?Number(h[k])||0:0;
  const mk=String(v.mnuftrNm||"").replace(/\s*\(.*$/,"").trim(),model=String(v.modelNm||""),cm=String(v.acdtHistComnt||"");
  const grade=kcTrim([v.grdNm,v.grdDtlNm].filter(Boolean).join(" "),model),fr=String(v.fstCarRegYm||v.mfgDt||"");
  const x={id:String(v.carCd),src:"kcar",url:"https://www.kcar.com/bc/detail/carInfoDtl?i_sCarCd="+v.carCd,aliasIds:[String(v.carCd)],
    makeEnglish:KMAKE[mk]||mk,modelGroupEnglish:kcModel(model,h&&h.modelNm),gradeEnglish:grade,gradeDetailEnglish:"",
    year:v.regModelyr||String(v.mfgDt||"").slice(0,4),firstRegistration:fr.length>=6?fr.slice(0,4)+"-"+fr.slice(4,6):"",mileage:Number(v.milg)||0,displacement:Number(v.engdispmnt)||null,seats:Number(v.pasngrCnt)||null,
    fuelType:fuel(v.fuelTypecdNm||"",model+" "+grade),bodyType:/무쏘|렉스턴 스포츠|타스만|콜로라도|포터|봉고/.test(model)?"Truck":bodyOf(v.carctgr||v.carctgrCdNm||""),transmission:/수동/.test(v.trnsmsncdNm||"")?"Manual":"Automatic",color:COLOR[v.extrColorNm]||v.extrColorNm||"",
    price:Number(v.salprc)>0&&Number(v.salprc)<900000?Number(v.salprc)*1e4:null,
    options:optList([...(d.optList||[]).map(o=>{const n=String(o&&o.optnNm||""),hit=KOPT.find(([re])=>re.test(n));return hit?hit[1]:""}),...factory((d.carJatoOptList||[]).map(o=>[o&&o.optNm,o&&o.optDscr]))]),
    inspectionAccident:cm?!/무사고|단순/.test(cm):null,inspectionSimpleRepair:cm?/단순/.test(cm):null,inspectionFlooded:cm?false:null,replacedParts:[],
    recordOpen:!!h,accidentCount:num("owncarDmgeAcdtCnt")+num("othrcarWrdgAcdtCnt"),ownDamageCount:num("owncarDmgeAcdtCnt"),otherDamageCount:num("othrcarWrdgAcdtCnt"),totalLossCount:num("gnrlTtlsAcdtCnt")+num("rbrTtlsAcdtCnt"),floodDamageCount:num("fldgAcdtCnt"),
    wasRentalCar:!!h&&(h.rentHistYn==="Y"||h.bizuseHistYn==="Y"),isLeaseTakeover:false,sellType:"sale",status:"ADVERTISE",description:""};
  /* cars shot on the turntable keep their pictures as turntable frames plus detail shots; the others as plain photo lists */
  const vr=d.vrVo,B=vr&&vr.v_detail_base;let im=[];
  if(B&&/3D/i.test(v.view3dFg||"")){
    let ex=[];try{ex=JSON.parse(String(vr.v_extra_description||"[]").replace(/&quot;/g,'"')).map(e=>e&&e.extrapath?B+e.extrapath:"").filter(Boolean)}catch(e){}
    const fr3=a=>B+"/close/close_"+a+"_lq.jpg",pick=[3,4,1,2].map(i=>ex[i]).filter(Boolean),rest=ex.filter(u=>!pick.includes(u)&&u!==ex[0]);
    im=[fr3("340"),fr3("250"),fr3("160"),...pick.slice(0,2),fr3("020"),fr3("200"),...pick.slice(2),...rest,ex[0]].filter(Boolean);
  }else{
    const pl=(d.photoList||[]).filter(p=>p&&/\.jpe?g$/i.test(p.elanPath||"")),by=t=>pl.filter(p=>p.thumbnailType===t).map(p=>p.elanPath),e=by("01"),n=by("02");
    im=[...e.slice(0,3),...n.slice(0,2),...e.slice(3,6),...n.slice(2,4),...e.slice(6),...n.slice(4),...by("03")];
    if(!im.length)im=pl.map(p=>p.elanPath);
  }
  x.optionsCount=x.options.length;x.photosCount=im.length;x.images=[...new Set(im)];
  return {x};
}
const readAny=id=>KC?kcRead(id):readCar(id);
/* brand new: 100 km at most and first registered (or built) within the last year and a half, so an old car with a mistyped
   mileage does not pass. The second site gives 0 when the mileage is simply missing, so 0 does not count there. */
function isNew(x){
  const km=x.mileage;if(typeof km!=="number"||km<(x.src==="kcar"?1:0)||km>100)return false;
  const m=String(x.firstRegistration||"").match(/^(\d{4})-(\d{2})$/),d=new Date();
  return m?(d.getFullYear()-m[1])*12+d.getMonth()+1-m[2]<=18:Number(x.year)>=d.getFullYear();
}
const noPapers=x=>[x.inspectionAccident===null?"من غير تقرير فحص":"",x.recordOpen?"":"سجل التأمين مش ظاهر"].filter(Boolean).join("، ");
/* the same strict rule the dashboard uses, plus: the insurance record must be open to read.
   A brand-new car usually has neither paper yet: a missing one does not refuse it, anything bad that is written still does */
function why(x){
  const zero=isNew(x);
  if(x.isLeaseTakeover)return "معروضة إيجار أو تنازل عن إيجار، مش بيع";
  if(!x.price)return "من غير سعر واضح";
  if(x.inspectionAccident===null&&!zero)return "مفيش تقرير فحص";
  if(x.inspectionAccident)return "حادثة في الفحص";
  if(x.replacedParts.length)return "قطع متغيّرة: "+x.replacedParts.join("، ");
  if(x.inspectionSimpleRepair)return "سمكرة بسيطة";
  if(x.inspectionFlooded||x.floodDamageCount)return "غرق";
  if(x.totalLossCount)return "خسارة كلية";
  if(!x.recordOpen&&!zero)return "سجل التأمين مقفول";
  if(x.accidentCount)return x.accidentCount+" مطالبات تأمين";
  return "";
}
/* the detail shots of the second site are far larger than a listing needs */
async function slim(b){
  if(b.size<350000)return b;
  try{const bm=await createImageBitmap(b),k=Math.min(1,1600/Math.max(bm.width,bm.height)),cv=document.createElement("canvas");cv.width=Math.round(bm.width*k);cv.height=Math.round(bm.height*k);
    cv.getContext("2d").drawImage(bm,0,0,cv.width,cv.height);const o=await new Promise(r=>cv.toBlob(r,"image/jpeg",.85));return o&&o.size<b.size?o:b}catch(e){return b}
}
/* among its car photos the second site files a white checklist graphic: mostly pure white, unlike any studio shot */
async function sheet(b){
  try{const bm=await createImageBitmap(b),cv=document.createElement("canvas");cv.width=64;cv.height=36;const c=cv.getContext("2d");c.drawImage(bm,0,0,64,36);
    const d=c.getImageData(0,0,64,36).data;let w=0;for(let i=0;i<d.length;i+=4)if(Math.min(d[i],d[i+1],d[i+2])>243)w++;return w>.55*64*36}catch(e){return false}
}
async function photos(x,n,say){
  const u=x.images.slice(0,KC?n+4:n),out=new Array(u.length).fill(null);let i=0,d=0;
  const one=async()=>{while(i<u.length){const k=i++;try{const r=await get(u[k]+(KC?"":"?impolicy=heightRate&rh=696&cw=1160&ch=696&cg=Center"));const b=await r.blob();if(/^image\//.test(b.type)&&b.size>2000&&!(KC&&await sheet(b)))out[k]=KC?await slim(b):b}catch(e){if(e instanceof Stop)throw e}say(Math.min(++d,n),Math.min(u.length,n))}};
  await Promise.all([one(),one(),one()]);return out.filter(Boolean).slice(0,n);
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
ol{list-style:none;margin:0;padding:0;font-size:13.5px;display:grid;gap:3px;max-height:210px;overflow:auto}li{display:flex;gap:7px;justify-content:space-between;border-bottom:1px solid #eef2f4;padding:3px 0}li.ok b{color:#1e7a55}li.no{color:#7b878e}li span{text-align:left;font-size:12.5px}details{border:1px solid #dae1e6;border-radius:10px;padding:6px 10px;font-size:13.5px}summary{cursor:pointer;font-weight:600}#wl{display:grid;gap:4px;margin:8px 0;max-height:230px;overflow:auto}.wr{display:flex;gap:6px;align-items:center;justify-content:space-between;flex-wrap:wrap}.wr label{flex:1 1 130px;gap:7px}.wr select{padding:3px 6px;font-size:12.5px}.wr input{width:16px;height:16px}.mini{font:inherit;font-size:12.5px;border:1px solid #cfd8de;background:#fff;color:#0b1e28;border-radius:99px;padding:3px 11px;cursor:pointer}.mini:disabled{opacity:.5}
[hidden]{display:none!important}summary:focus-visible,button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #d2241f;outline-offset:2px}</style>
<section role="dialog" aria-label="سحب العربيات"><header><span>سحب العربيات ببلاش</span><button aria-label="إغلاق">×</button></header><div class="b">
<p id="w"></p><label id="ln">عايز كام عربية؟<select id="n"><option>5</option><option selected>10</option><option>20</option><option>30</option><option>50</option><option>100</option><option>150</option><option>200</option></select></label>
<label id="lo">يبدأ بـ<select id="o"><option value="Mileage" selected>الأقل ممشى</option><option value="ModifiedDate">الأحدث إعلاناً</option></select></label>
<label>صور لكل عربية<select id="ph"><option>10</option><option selected>15</option></select></label>
<label class="k" id="lc"><input type="checkbox" id="c" checked>السليم بس (بدون حوادث أو تأمين أو قطع متغيّرة)</label>
<p class="m">الإعلان المعروض للإيجار أو تنازل عن إيجار مش بيتسحب. العربية اللي كانت إيجار قبل كده وسليمة بتتسحب عادي. الزيرو (لحد 100 كم) بتتسحب حتى لو تقريرها مش ظاهر.</p>
<label class="k" id="ls"><input type="checkbox" id="s" checked>تخطّى اللي اتسحبت أو اترفضت قبل كده</label>
<button class="go" id="g">ابدأ السحب</button><button class="go s" id="d">اسحب الجديد النهارده من موديلاتي</button><details id="we"><summary id="ws">تعديل الموديلات</summary><label style="margin-top:8px">يسحب الإعلانات اللي نزلت من يوم<input type="date" id="wd" style="width:auto;height:auto;font:inherit;padding:3px 6px;border:1px solid #cfd8de;border-radius:8px"></label><div id="wl"></div><button class="mini" type="button" id="wa">＋ ضيف البحث المفتوح دلوقتي للقايمة</button> <button class="mini" type="button" id="wz">رجّع الأصلية</button><p class="m" id="wm" role="status"></p></details><div class="bar" id="br" hidden><i></i></div><p class="m" id="t" role="status" style="white-space:pre-line"></p><button class="go s" id="x" hidden>وقّف ونزّل اللي اتسحب</button><ol id="l"></ol></div></section>`;
const $=i=>R.getElementById(i);let W=where(),busy=false,halt=false,total=0;
const say=t=>{$("t").textContent=t};
function line(ok,name,note){const li=document.createElement("li");li.className=ok?"ok":"no";const b=document.createElement("b");b.textContent=(ok?"✓ ":"– ")+name;const s=document.createElement("span");s.textContent=note;li.append(b,s);$("l").prepend(li)}
async function look(){
  W=where();if(W.q)W.sort=$("o").value;$("ln").hidden=!W.q&&KC;$("ls").hidden=$("lo").hidden=!W.q;$("g").disabled=!(W.id||W.q);
  if(W.id){$("w").textContent="هيسحب العربية المفتوحة دي.";$("lc").hidden=true;return}
  $("lc").hidden=false;
  if(!W.q){$("w").textContent=KC?"افتح صفحة البحث في K Car (تبويب عربيات الشركة)، اختار الماركة والموديل، وبعدين دوس الزرار تاني.":"اعمل بحث الأول (اختار الماركة والموديل والسنة…) وبعدين دوس الزرار تاني.";return}
  $("w").textContent="بيعد نتايج البحث…";
  try{if(KC){for(let i=0;i<24&&!kcRows().length&&!kcTotal();i++)await sleep(250);total=kcTotal()}else{const j=await listPage(W,0,1);total=j&&j.Count||0}
    $("w").textContent="البحث المفتوح فيه "+nf(total)+" عربية. هيبدأ بـ«"+$("o").selectedOptions[0].textContent+"»."+(total>2000?" ضيّق البحث بالموديل والسنة عشان يجيب اللي محتاجه.":"");$("g").disabled=!total}catch(e){$("w").textContent=e.message}
}
const nameOf=x=>[x.makeEnglish,x.modelGroupEnglish,x.year].join(" ");
/* the new search pages change the address without reloading: notice it, so the panel never works on an older search */
const moved=()=>{const w=where();return (w.id||"")!==(W.id||"")||(w.q||"")!==(W.q||"")};
setInterval(()=>{if(!busy&&box.isConnected&&moved())look()},1500);
/* ---- the owner's own list: what is new today in the models he buys ----
   name, home (Y) or imported (N) make, make, model group (none = every model of the make), first model year (0 = any),
   fuels (p petrol, h hybrid), seats wanted. Each model's 100 most recently posted or renewed ads are looked at, newest first;
   an ad this browser already pulled or turned down is passed over, so every day only the new ones are left. */
const WATCH=[["Kia Sorento","Y","기아","쏘렌토",2024,"h"],["Kia K5","Y","기아","K5",2022,"ph"],["Kia K8","Y","기아","K8",2022,"ph"],["Kia Seltos","Y","기아","셀토스",2026,"ph"],["Kia Sportage","Y","기아","스포티지",2024,"ph"],["Kia Carnival","Y","기아","카니발",2024,"h",[7,9]],
["Mercedes E-Class","N","벤츠","E-클래스",2022,"ph"],["Mercedes C-Class","N","벤츠","C-클래스",2022,"ph"],["Mercedes GLC","N","벤츠","GLC-클래스",2022,"ph"],["Mercedes A-Class","N","벤츠","A-클래스",2022,"ph"],["Mercedes GLB","N","벤츠","GLB-클래스",2022,"ph"],["Mercedes S-Class","N","벤츠","S-클래스",2022,"ph"],
["Hyundai Tucson","Y","현대","투싼",2024,"ph"],["Hyundai Avante","Y","현대","아반떼",2024,"ph"],["KGM Torres","Y","KG모빌리티(쌍용)","토레스",2024,"ph"],["KGM Actyon","Y","KG모빌리티(쌍용)","액티언",2024,"ph"],
["Genesis GV80","Y","제네시스","GV80",2022,"ph"],["Genesis G80","Y","제네시스","G80",2022,"p"],["Genesis G90","Y","제네시스","G90",2022,"p"],["Genesis G70","Y","제네시스","G70",2022,"p"],["Genesis GV70","Y","제네시스","GV70",2022,"p"],
["Land Rover","N","랜드로버","",0,"ph"]],WATCH_TO=2027;
/* the owner's own changes to the list, kept in this browser: models switched off, a different first year or fuel,
   and searches of his own saved from the open results page (those carry their whole filter, so nothing else is checked) */
/* only ads first put up on or after this day are pulled (Korean date, as the site writes it). The site numbers its ads in
   the order they are entered, about 5,000 a day, and an ad can wait a few days before it is shown: so an ad numbered far
   below the newest one known to be older than the day is passed over unread, and the ones near it are opened and dated. */
const WATCH_SINCE="2026-12-26",WATCH_FLOOR=43408413,WATCH_GAP=30000;
const wSince=j=>/^\d{4}-\d{2}-\d{2}$/.test(j.since||"")?j.since:WATCH_SINCE;
const wFloor=j=>{const s=wSince(j);return Math.max(s===WATCH_SINCE?WATCH_FLOOR:0,j.floor&&j.floor.s===s?Number(j.floor.id)||0:0)};
const WKEY="afWatch",wLoad=()=>{try{const j=JSON.parse(localStorage.getItem(WKEY)||"{}");return {since:j.since,floor:j.floor,off:Array.isArray(j.off)?j.off:[],ed:j.ed&&typeof j.ed==="object"?j.ed:{},own:Array.isArray(j.own)?j.own.filter(o=>o&&o.n&&o.q):[]}}catch(e){return {off:[],ed:{},own:[]}}};
const wSave=j=>{try{localStorage.setItem(WKEY,JSON.stringify(j))}catch(e){}};
const watchAll=()=>{const j=wLoad();return [...WATCH.map(w=>{const e=j.ed[w[0]]||{},c=w.slice();if(e.y>=2000&&e.y<=WATCH_TO)c[4]=e.y;if(/^(p|h|ph)$/.test(e.f||""))c[5]=e.f;return c}),...j.own.map(o=>[o.n,"","","",0,"",null,o.q])]};
const watchOn=()=>{const off=new Set(wLoad().off);return watchAll().filter(w=>!off.has(w[0]))};
const watchQ=w=>w[7]||"(And.Hidden.N._.(C.CarType."+w[1]+"._."+(w[3]?"(C.Manufacturer."+w[2]+"._.ModelGroup."+w[3]+".)":"Manufacturer."+w[2]+".")+")"+(w[4]?"_.Year.range("+((w[4]-1)*100)+"..).":"")+")";
const watchRow=(w,r)=>{const f=String(r.FuelType||""),y=Number(r.FormYear)||0;
  if(w[7])return !r.SellType||r.SellType==="일반";
  return (!r.SellType||r.SellType==="일반")&&(!w[4]||(y>=w[4]&&y<=WATCH_TO))&&((w[5].includes("p")&&f==="가솔린")||(w[5].includes("h")&&f==="가솔린+전기"))};
async function dailyIds(skip,seatOf,say){
  const lanes=[],L=watchOn(),low=wFloor(wLoad())-WATCH_GAP;let seen=0,old=0;
  for(let k=0;k<L.length&&!halt;k++){const w=L[k],lane=[];say("بيشوف الجديد في موديلاتك: "+w[0]+" ("+(k+1)+" من "+L.length+")");
    for(let o=0;o<100;o+=50){const j=await listPage({q:watchQ(w),sort:"ModifiedDate"},o,50),rs=(j&&j.SearchResults)||[];
      for(const r of rs){const id=String(r.Id);if(!watchRow(w,r))continue;seen++;if(skip.has(id))continue;if(Number(id)<low){old++;continue}lane.push(id);if(w[6])seatOf[id]=w[6]}
      if(rs.length<50)break;await sleep(180)}
    lanes.push(lane)}
  /* one car from each model in turn, so a busy model does not use up the day's number */
  const ids=[];for(let i=0;lanes.some(l=>i<l.length);i++)for(const l of lanes)if(i<l.length)ids.push(l[i]);
  return {ids:[...new Set(ids)],seen,old};
}
/* the file is named after what is in it: the model and how many cars (the three biggest models when there are several),
   then the day (the owner's own clock) and a short code so two files of one day never share a name */
function packName(got){
  const m={};for(const c of got){const x=c.x||{},k=[x.makeEnglish,x.modelGroupEnglish].filter(Boolean).join(" ").replace(/[^A-Za-z0-9]+/g,"-").replace(/^-+|-+$/g,"")||"cars";m[k]=(m[k]||0)+1}
  const e=Object.entries(m).sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])),d=new Date(),day=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
  const head=e.length===1?e[0][0]:e.slice(0,3).map(v=>v[0]+"-"+v[1]).join("_")+(e.length>3?"_and-"+(e.length-3)+"-more-models":"");
  return (head+"_"+got.length+"-cars_"+day+"_"+Date.now().toString(36).slice(-4)).slice(0,150)+".afpack";
}
async function run(daily){
  daily=daily===true;
  const want=daily?+$("n").value:W.id?1:+$("n").value,np=+$("ph").value,clean=daily||(!W.id&&$("c").checked),skip=new Set(daily?[...load(KEY),...load(KEY2)]:!W.id&&$("s").checked?[...load(KEY),...(clean?load(KEY2):[])]:[]),got=[],did=new Set(),no=[],whys={},krow={},seatOf={},since=daily?wSince(wLoad()):"";let read=0,off=0,err="",jumped=0,rent="",out=false,twin=0,pre=0,dseen=0,dold=0,olds=0,floorId=0;
  if(!daily&&moved()){await look();if(!(W.id||(W.q&&total)))return}
  if(daily)W={q:"daily",sort:"ModifiedDate"};else if(W.q)W.sort=$("o").value;busy=true;if($("d"))$("d").hidden=$("we").hidden=true;halt=false;$("g").hidden=true;$("x").hidden=!W.q;$("br").hidden=false;$("l").textContent="";
  const bar=k=>{$("br").firstChild.style.width=Math.min(100,k*100)+"%"};bar(0);
  try{
    let ids=W.id?[W.id]:[];const cap=Math.max(60,want*8);
    if(daily){const dl=await dailyIds(skip,seatOf,say);ids=dl.ids;dseen=dl.seen;dold=dl.old}
    /* lowest-mileage order stays put, so its pages are read as they are needed. The newest-first list
       reshuffles every few seconds: there the ids are taken in one quick pass first */
    const lazy=!!W.q&&(KC||W.sort==="Mileage");let at=0;
    if(KC&&W.q){say("بيرتّب البحث…");await kcSort(W.sort);total=kcTotal()}
    if(W.q&&!lazy&&!daily){const lim=Math.min(total,1500),all=new Set();
      for(let o=0;o<lim&&!halt;o+=50){say("بيجمع قايمة العربيات… "+nf(ids.length)+" من "+nf(lim));const j=await listPage(W,o,50);const pg=((j&&j.SearchResults)||[]).map(r=>String(r.Id));if(!pg.length)break;for(const i of pg)if(!all.has(i)){all.add(i);ids.push(i)}await sleep(150)}}
    while(got.length<want&&!halt){
      if(!ids.length&&lazy&&at<total&&read<cap){
        if(KC){if(at>=kcRows().length){say("بيحمّل عربيات أكتر من البحث…");await kcMore()}const pg=kcRows().slice(at,at+26);at+=pg.length||total;pg.forEach(r=>{krow[String(r.carCd)]=r});ids=pg.map(r=>String(r.carCd))}
        else{const j=await listPage(W,at,50);at+=50;ids=((j&&j.SearchResults)||[]).map(r=>String(r.Id))}}
      if(!ids.length){out=true;break}
      if(read-olds>=cap||read>=cap+400||pre>=Math.max(600,want*60))break;
      const id=ids.shift();if(did.has(id)){twin++;continue}if(skip.has(id)){jumped++;continue}
      /* K Car writes its own verdict on every card: a car it marks as repaired or damaged is turned down without opening it */
      const kr=KC&&clean&&krow[id]&&String(krow[id].acdtHistCnts||"");
      if(kr&&!/무사고/.test(kr)){did.add(id);pre++;const t=/단순/.test(kr)?"سمكرة بسيطة":"حادثة في الفحص";whys[t]=(whys[t]||0)+1;no.push(id);continue}
      did.add(id);read++;
      say("بيفحص عربية رقم "+read+" · "+(clean?"سليمة":"اتسحبت")+" لحد دلوقتي "+got.length+" من "+want+(jumped?" · اتخطّى "+jumped+" من قبل كده":""));
      let r;try{r=await readAny(id)}catch(e){if(e instanceof Stop)throw e;r={skip:e.message}}
      if(!r.x){line(false,"عربية "+id,r.skip);await sleep(400);continue}
      const x=r.x;if(x.id!==id&&(did.has(x.id)||skip.has(x.id))){twin++;read--;line(false,nameOf(x),"نفس العربية بإعلان تاني");continue}x.aliasIds.forEach(a=>did.add(a));
      const w=why(x),never=x.isLeaseTakeover?"معروضة إيجار أو تنازل عن إيجار، مش بيع":since&&x.firstAd&&x.firstAd.slice(0,10)<since?"إعلان قديم، نزل "+x.firstAd.slice(0,10):seatOf[id]&&x.seats&&!seatOf[id].includes(Number(x.seats))?x.seats+" كراسي، مش من المطلوب":"";
      if(/^إعلان قديم/.test(never)){olds++;floorId=Math.max(floorId,Number(id)||0)}
      if(never||(clean&&w)){const t=never||w;if(never&&x.isLeaseTakeover)rent=never;const k=t.replace(/^إعلان قديم.*$/,"إعلان قديم").replace(/^\d+ كراسي/,"كراسي").replace(/^\d+ /,"").replace(/:.*$/,"").replace("، مش بيع","");whys[k]=(whys[k]||0)+1;line(false,nameOf(x),t);if(!TEMP.test(t))no.push(...x.aliasIds);await sleep(400);continue}
      const bl=await photos(x,np,(a,b)=>{say("بينزّل صور "+nameOf(x)+": "+a+" من "+b);bar((got.length+a/b)/want)});
      if(!bl.length){line(false,nameOf(x),"الصور ما نزلتش");continue}
      got.push({x,blobs:bl});line(true,nameOf(x),nf(x.mileage)+" كم · "+(x.price?nf(x.price/1e4)+" مان وون":"—")+" · "+optNote(x)+(x.wasRentalCar?" · كانت إيجار":"")+(!w&&noPapers(x)?" · زيرو "+noPapers(x):"")+(w?" · ⚠ "+w:""));bar(got.length/want);await sleep(500);
    }
  }catch(e){err=e.message||String(e)}
  busy=false;$("g").hidden=false;if(!daily)$("g").textContent="اسحب تاني";if($("d"))$("d").hidden=$("we").hidden=KC;$("x").hidden=true;remember(KEY2,no,30000);
  if(daily&&floorId){const j=wLoad();if(floorId>wFloor(j)){j.floor={s:since,id:floorId};wSave(j)}}
  if(!err&&!halt)bar(1);
  const nno=Object.values(whys).reduce((a,b)=>a+b,0),tally=W.q&&(read+pre)?"\nاتفحص "+nf(read+pre)+" عربية: "+got.length+" اتسحبت"+(nno?" · "+nno+" اترفضت ("+Object.entries(whys).sort((a,b)=>b[1]-a[1]).map(e=>e[0]+" "+e[1]).join(" · ")+")":"")+(twin?" · "+twin+" إعلان متكرر لنفس العربيات":"")+"."+(out&&got.length<want?" دي كل اللي ينفع في البحث ده، مفيش عربيات تانية.":""):"";
  window.__afPull.last=got;
  if(daily&&!got.length){say(err||(!read?"مفيش إعلانات جديدة من يوم "+since+" في موديلاتك ("+nf(dseen)+" إعلان اتشافوا: كلهم أقدم من اليوم ده أو اتسحبوا أو اترفضوا قبل كده).":"مفيش عربية سليمة جديدة من يوم "+since+" في موديلاتك."+tally));return}
  if(!got.length){say(err||(W.id?(rent?"العربية دي ما اتسحبتش: "+rent+". الأداة مش بتسحب الإعلانات المعروضة للإيجار.":"العربية دي ما اتسحبتش."):!read&&!pre&&jumped?"كل عربيات البحث ده ("+jumped+") اتسحبت أو اترفضت قبل كده. غيّر البحث.":"ملقيتش عربيات جديدة بالشروط دي في "+(read+pre)+" عربية اتفحصت"+(jumped?" (واتخطّى "+jumped+" من قبل كده)":"")+". وسّع البحث أو شيل علامة «السليم بس»."+tally));return}
  const f=pack(got),name=packName(got);
  window.__afPull.file=f;if(!window.__afPull.dry){const a=document.createElement("a");a.href=URL.createObjectURL(f);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),6e4)}
  remember(KEY,got.flatMap(c=>c.x.aliasIds),8000);
  say((err?err+" — ":"")+"خلص ✓ "+got.length+" عربية في ملف "+name+" ("+(f.size/1048576).toFixed(1)+" ميجا)"+(jumped?" · اتخطّى "+jumped+" من قبل كده":"")+". ارفعه من الداشبورد."+(got.length>=want&&W.q&&!out?(daily?" لسه فيه جديد: دوس «اسحب الجديد» تاني يكمّل.":" دوس «اسحب تاني» يكمّل على اللي بعدهم."):"")+tally);
}
$("g").onclick=()=>{if(!busy)run()};$("d").onclick=()=>{if(!busy)run(true)};$("d").hidden=$("we").hidden=KC;
/* ---- the list editor ---- */
function drawWatch(){
  const j=wLoad(),off=new Set(j.off),all=watchAll(),on=all.filter(w=>!off.has(w[0])).length,box=$("wl");
  $("d").textContent="اسحب الجديد النهارده من موديلاتي ("+on+")";$("d").disabled=!on;$("ws").textContent="تعديل الموديلات ("+on+" شغّال من "+all.length+")";
  box.textContent="";$("wd").value=wSince(j);
  for(const w of all){
    const row=document.createElement("div");row.className="wr";
    const lb=document.createElement("label");lb.className="k";const cb=document.createElement("input");cb.type="checkbox";cb.checked=!off.has(w[0]);
    cb.onchange=()=>{const x=wLoad(),o=new Set(x.off);cb.checked?o.delete(w[0]):o.add(w[0]);x.off=[...o];wSave(x);drawWatch()};
    const nm=document.createElement("span");nm.textContent=w[0]+(w[6]?" · "+w[6].join("/")+" كراسي":"");nm.dir="auto";lb.append(cb,nm);row.append(lb);
    if(w[7]){const del=document.createElement("button");del.type="button";del.className="mini";del.textContent="شيل";del.setAttribute("aria-label","شيل "+w[0]);
      del.onclick=()=>{const x=wLoad();x.own=x.own.filter(o=>o.n!==w[0]);x.off=x.off.filter(n=>n!==w[0]);wSave(x);drawWatch()};row.append(del)}
    else{
      const set=(k,v)=>{const x=wLoad();x.ed[w[0]]=Object.assign({},x.ed[w[0]],{[k]:v});wSave(x);drawWatch()};
      if(w[4]){const y=document.createElement("select");y.setAttribute("aria-label","من موديل سنة");for(let v=2018;v<=WATCH_TO;v++){const o=document.createElement("option");o.value=v;o.textContent="من "+v;if(v===w[4])o.selected=true;y.append(o)}y.onchange=()=>set("y",+y.value);row.append(y)}
      const f=document.createElement("select");f.setAttribute("aria-label","الوقود");for(const [v,t] of [["ph","بنزين وهايبرد"],["h","هايبرد بس"],["p","بنزين بس"]]){const o=document.createElement("option");o.value=v;o.textContent=t;if(v===w[5])o.selected=true;f.append(o)}f.onchange=()=>set("f",f.value);row.append(f)}
    box.append(row)}
}
/* a search of his own: whatever is filtered on the open results page, under the name of its first car */
$("wa").onclick=async()=>{
  const w=where();if(!w.q){$("wm").textContent="اعمل البحث اللي عايزه على إنكار الأول (ماركة، موديل، سنة، وقود…) وبعدين دوس هنا.";return}
  const x=wLoad();if(x.own.some(o=>o.q===w.q)){$("wm").textContent="البحث ده موجود في القايمة قبل كده.";return}
  $("wa").disabled=true;$("wm").textContent="بيقرا البحث…";let n="";
  try{const j=await listPage({q:w.q,sort:"ModifiedDate"},0,1),r0=j&&j.SearchResults&&j.SearchResults[0];
    if(!r0){$("wm").textContent="البحث ده مفيهوش عربيات.";$("wa").disabled=false;return}
    try{const v=await js(API+"/v1/readside/vehicle/"+r0.Id,true),c=v&&v.category;if(c)n=[c.manufacturerEnglishName,c.modelGroupEnglishName].filter(Boolean).join(" ")}catch(e){}
    if(!n)n=[r0.Manufacturer,r0.Model].filter(Boolean).join(" ");
    n="بحثي: "+n+" ("+nf(j.Count)+")";let k=2;const base=n;while(watchAll().some(a=>a[0]===n))n=base+" "+k++;
    x.own.push({n,q:w.q});wSave(x);drawWatch();$("wm").textContent="اتضاف ✓ "+n+". فلاتر البحث (السنة، الوقود، الممشى…) محفوظة معاه.";
  }catch(e){$("wm").textContent=e.message||"ما اتقراش. جرب تاني."}
  $("wa").disabled=false};
$("wd").onchange=()=>{const v=$("wd").value,x=wLoad();if(!/^\d{4}-\d{2}-\d{2}$/.test(v)){$("wd").value=wSince(x);return}x.since=v;delete x.floor;wSave(x);$("wm").textContent="تمام: هيسحب الإعلانات اللي نزلت من يوم "+v+" وطالع. الأقدم من كده مش هيتسحب."};
$("wz").onclick=()=>{const k=wLoad();wSave({since:k.since,floor:k.floor,off:[],ed:{},own:k.own});drawWatch();$("wm").textContent="القايمة الأصلية رجعت زي ما كانت. بحوثك المحفوظة لسه موجودة."};
drawWatch();$("o").onchange=()=>{if(!busy)look()};$("x").onclick=()=>{halt=true;say("بيوقّف بعد العربية دي…")};
R.querySelector("header button").onclick=()=>{halt=true;box.remove()};
addEventListener("hashchange",()=>{if(!busy&&box.isConnected)look()});
if(KC)$("o").innerHTML='<option value="milg:asc" selected>الأقل ممشى</option><option value="mfg_dt:desc">الأحدث موديل</option><option value="prc:asc">الأقل سعر</option>';
window.__afPull={open(){if(!box.isConnected)document.documentElement.append(box);if(!busy)look()},run,root:R,where,readCar:readAny,why,dailyIds,WATCH,watchQ,watchOn};
window.__afPull.open();
})();
