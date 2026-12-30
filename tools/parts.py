"""The spare-parts page, /parts/ (owner asked for it on 2026-12-31 and gave the WhatsApp number).

A visitor says which car and which part; the page writes the message and opens WhatsApp on the parts number.
Nothing is sent anywhere else and nothing is stored: the visitor sends the message himself. The page promises
only what it does (an answer on WhatsApp with availability and price)."""
import html, json, os
E = lambda t: html.escape(str(t), quote=True)
WA = "201151596777"          # the owner's parts number, +20 115 159 6777
BRANDS = ["Hyundai", "Kia", "Genesis", "KGM / SsangYong", "Chevrolet", "Renault Korea", "Mercedes-Benz", "BMW", "Audi", "Land Rover", "Toyota", "Lexus"]
QUICK = ["فلتر زيت", "فلتر هواء", "تيل فرامل", "طنابير", "مساعدين", "بطارية", "بوجيهات", "سير كاتينة", "فانوس أمامي", "فانوس خلفي", "صدام", "مراية", "ردياتير", "كمبروسر تكييف"]


def page(site):
    opts = "".join(f'<option value="{E(b)}">' for b in BRANDS)
    chips = "".join(f'<button type="button" class="q">{E(q)}</button>' for q in QUICK)
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": "قطع غيار — أفندينا موتورز", "url": site + "parts/", "inLanguage": "ar",
          "isPartOf": {"@type": "WebSite", "name": "أفندينا موتورز", "url": site}}
    desc = "اطلب قطعة غيار لعربيتك من أفندينا موتورز: اكتب الماركة والموديل والسنة ورقم الشاسيه والقطعة المطلوبة، وابعت الطلب على واتساب ونرد عليك بالتوفر والسعر."
    return f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>قطع غيار — اطلب القطعة على واتساب | أفندينا موتورز</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="{site}parts/"><meta name="theme-color" content="#002838">
<meta property="og:type" content="website"><meta property="og:site_name" content="أفندينا موتورز"><meta property="og:title" content="قطع غيار — أفندينا موتورز"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{site}parts/"><meta property="og:image" content="{site}assets/og-cover.jpg">
<link rel="icon" type="image/png" sizes="64x64" href="{site}assets/favicon-64.png"><link rel="apple-touch-icon" href="{site}assets/apple-touch-icon.png">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>@font-face{{font-family:Kufi;src:url(/assets/fonts/kufi-arabic-700.woff2) format("woff2");font-weight:600 800;font-display:swap}}
:root{{--bg:#F3F5F7;--card:#fff;--fg:#0B1E28;--mut:#4F6370;--line:#D5DDE3;--navy:#002838;--gold:#F0C56A;--gr:#117A43;--ok:#0B6B3D;--bad:#B3261E;--chip:#EEF2F5}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0B1419;--card:#13212A;--fg:#E8EEF2;--mut:#9DB0BC;--line:#2A3D49;--ok:#7FDDAA;--bad:#FF9A92;--chip:#1B2C37;color-scheme:dark}}}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;background:var(--bg);color:var(--fg)}}
.top{{background:var(--navy);color:#fff;padding:0 max(16px,env(safe-area-inset-right,0px)) 0 max(16px,env(safe-area-inset-left,0px));padding-top:env(safe-area-inset-top,0px)}}
.bar{{max-width:1000px;margin:auto;display:flex;align-items:center;gap:14px;padding:10px 0}}.bar a{{color:#fff;text-decoration:none;font-weight:600}}
.lg{{background:#fff;border-radius:999px;padding:3px 12px;line-height:0}}.lg img{{height:40px;width:auto;display:block}}.bar .sp{{flex:1}}.bar .lk{{display:inline-flex;align-items:center;min-height:44px;padding:0 .8rem;border-radius:999px;white-space:nowrap}}.bar .lk:hover{{background:#ffffff1f}}
.hd{{max-width:1000px;margin:auto;padding:26px 0 74px}}.eb{{color:var(--gold);font-size:.8rem;letter-spacing:.18em;font-weight:700}}
h1{{font:800 2rem/1.35 Kufi,system-ui,sans-serif;margin:.3rem 0 .4rem;text-wrap:balance}}.hd p{{margin:0;color:#C9D6DE;max-width:38em}}
main{{max-width:1000px;margin:-52px auto 0;padding:0 max(16px,env(safe-area-inset-right,0px)) 48px max(16px,env(safe-area-inset-left,0px));display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:18px;align-items:start}}
@media (max-width:860px){{main{{grid-template-columns:minmax(0,1fr)}}h1{{font-size:1.55rem}}.hd{{padding-bottom:66px}}}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;box-shadow:0 14px 34px -22px #0006}}
fieldset{{border:0;padding:0;margin:0 0 18px;min-width:0}}legend{{font:700 1.05rem/1.5 Kufi,system-ui,sans-serif;padding:0;margin-bottom:10px;display:flex;align-items:center;gap:.55em}}
legend i{{font-style:normal;display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--navy);color:#fff;font-size:.85rem}}
.g{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}}@media (max-width:560px){{.g{{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}.g .w2{{grid-column:1/-1}}}}
label{{display:block;font-weight:600;font-size:.92rem}}label small{{font-weight:400;color:var(--mut)}}
input,textarea{{display:block;width:100%;margin-top:5px;font:inherit;color:inherit;background:var(--bg);border:1.5px solid var(--line);border-radius:12px;padding:.7rem .85rem;min-height:48px}}
textarea{{min-height:96px;resize:vertical}}input:focus,textarea:focus,.seg button:focus-visible,.q:focus-visible,.go:focus-visible{{outline:3px solid #2F7FB5;outline-offset:1px}}
[aria-invalid=true]{{border-color:var(--bad)}}.er{{color:var(--bad);font-size:.88rem;font-weight:600;margin:4px 0 0;min-height:0}}
.vin{{position:relative;display:block}}.vin input{{direction:ltr;text-align:left;letter-spacing:.12em;font-family:ui-monospace,Menlo,Consolas,monospace;text-transform:uppercase;padding-right:4.6rem}}
.vin output{{position:absolute;right:.85rem;bottom:.8rem;font-size:.82rem;color:var(--mut);direction:ltr;unicode-bidi:isolate;white-space:nowrap}}.vin output.ok{{color:var(--ok);font-weight:700}}
.hint{{color:var(--mut);font-size:.86rem;margin:6px 0 0}}
.qs{{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0}}.q{{font:inherit;font-size:.88rem;border:1px solid var(--line);background:var(--chip);color:inherit;border-radius:999px;padding:.3rem .8rem;min-height:36px;cursor:pointer}}.q:hover{{border-color:var(--mut)}}
.seg{{display:grid;grid-template-columns:1fr 1fr;gap:4px;background:var(--bg);border:1.5px solid var(--line);border-radius:12px;padding:3px;margin-top:5px}}.seg button{{font:inherit;border:0;background:none;color:var(--mut);border-radius:9px;min-height:42px;cursor:pointer}}.seg button[aria-pressed=true]{{background:var(--navy);color:#fff;font-weight:700}}
.go{{display:flex;align-items:center;justify-content:center;gap:.6em;width:100%;font:700 1.08rem/1 Kufi,system-ui,sans-serif;border:0;border-radius:14px;background:var(--gr);color:#fff;min-height:56px;cursor:pointer;margin-top:4px}}.go:hover{{filter:brightness(1.08)}}.go svg{{width:22px;height:22px}}
.after{{text-align:center;color:var(--mut);font-size:.88rem;margin:10px 0 0}}
aside .card{{padding:18px}}aside h2{{font:700 1.02rem/1.5 Kufi,system-ui,sans-serif;margin:0 0 8px}}ol.st{{list-style:none;padding:0;margin:0;display:grid;gap:12px;counter-reset:s}}
ol.st li{{counter-increment:s;display:grid;grid-template-columns:30px 1fr;gap:10px;font-size:.93rem}}ol.st li::before{{content:counter(s);display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--gold);color:#2A1E04;font-weight:800}}ol.st b{{display:block}}
aside .card+.card{{margin-top:14px}}ul.vw{{margin:0;padding-inline-start:1.1rem;font-size:.92rem;color:var(--mut)}}ul.vw li{{margin:.2rem 0}}
.num{{direction:ltr;unicode-bidi:isolate;font-weight:700;white-space:nowrap}}footer{{color:var(--mut);font-size:.85rem;text-align:center;padding:0 16px 28px}}
</style>
<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}}'></script></head>
<body><div class="top"><div class="bar"><a class="lg" href="{site}" aria-label="أفندينا موتورز — الرئيسية"><img src="{site}assets/logo-t.webp" alt="أفندينا موتورز" width="420" height="446"></a><span class="sp"></span><a class="lk" href="{site}#cars">العربيات</a><a class="lk" href="{site}#branches">الفروع</a></div>
<div class="hd"><div class="eb">AFANDINA MOTORS</div><h1>قطع غيار لعربيتك</h1><p>اكتب بيانات العربية والقطعة اللي محتاجها، وابعت الطلب على واتساب. هنرد عليك بالتوفر والسعر.</p></div></div>
<main><form class="card" id="f" novalidate>
<fieldset><legend><i>1</i>بيانات العربية</legend><div class="g">
<label class="w2">الماركة<input id="brand" list="bl" autocomplete="off" required placeholder="Hyundai" dir="auto"><datalist id="bl">{opts}</datalist></label>
<label>الموديل<input id="model" autocomplete="off" required placeholder="Tucson" dir="auto"></label>
<label>سنة الصنع<input id="year" inputmode="numeric" maxlength="4" autocomplete="off" required placeholder="2022" dir="ltr"></label></div>
<p class="er" id="e1" role="alert"></p>
<label style="margin-top:12px">رقم الشاسيه (VIN) <small>اختياري، وبيضمن إن القطعة تطلع مظبوطة</small><span class="vin"><input id="vin" maxlength="17" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="KMHJ3815XNU000000" aria-describedby="vh"><output id="vc" dir="ltr">0 / 17</output></span></label>
<p class="hint" id="vh">17 حرف ورقم. مكتوب في رخصة العربية، وتحت الزجاج الأمامي ناحية السواق، وعلى باب السواق من جوه.</p><p class="er" id="e2" role="alert"></p></fieldset>
<fieldset><legend><i>2</i>القطعة المطلوبة</legend>
<label>اكتب القطعة أو اوصفها<textarea id="part" required placeholder="مثال: تيل فرامل أمامي + طنابير"></textarea></label>
<div class="qs" aria-label="قطع بيتكرر طلبها">{chips}</div><p class="er" id="e3" role="alert"></p>
<label style="margin-top:12px">رقم القطعة <small>اختياري، لو عارفه</small><input id="pn" autocomplete="off" dir="ltr" placeholder="58101-D3A11" style="text-align:left"></label></fieldset>
<fieldset><legend><i>3</i>بياناتك</legend><div class="g">
<label class="w2">الاسم <small>اختياري</small><input id="name" autocomplete="name"></label>
<div class="w2" style="grid-column:span 2"><label id="cl">الاستلام في</label><div class="seg" role="group" aria-labelledby="cl"><button type="button" data-c="مصر" aria-pressed="true">مصر</button><button type="button" data-c="السعودية" aria-pressed="false">السعودية</button></div></div></div></fieldset>
<button class="go" type="submit"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2Zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8s-.4-.1-.6.1-.6.8-.8 1-.3.2-.5.1a6.700 6.700 0 0 1-3.300-2.900c-.3-.4.2-.4.7-1.300.1-.2 0-.3 0-.500l-.800-1.800c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 2.900 2.900 0 0 0-.9 2.200 5 5 0 0 0 1.100 2.700 11.500 11.500 0 0 0 4.400 3.900c1.600.7 2.300.8 3.100.6a2.600 2.600 0 0 0 1.700-1.200 2.100 2.100 0 0 0 .2-1.200c-.1-.200-.300-.200-.500-.300Z"/></svg>ابعت الطلب على واتساب</button>
<p class="after">هيفتح واتساب برسالة جاهزة على <span class="num">+20 115 159 6777</span>. تقدر تبعت صورة القطعة أو الرخصة في نفس المحادثة.</p></form>
<aside><div class="card"><h2>الطلب بيمشي إزاي</h2><ol class="st"><li><span><b>اكتب بيانات العربية</b>الماركة والموديل والسنة، ورقم الشاسيه لو معاك.</span></li><li><span><b>حدد القطعة</b>بالاسم أو الوصف أو رقم القطعة.</span></li><li><span><b>ابعت على واتساب</b>ونرد عليك بالتوفر والسعر.</span></li></ol></div>
<div class="card"><h2>تلاقي رقم الشاسيه فين؟</h2><ul class="vw"><li>رخصة العربية (الاستمارة)</li><li>تحت الزجاج الأمامي ناحية السواق</li><li>ملصق على باب السواق من جوه</li></ul></div></aside></main>
<footer>أفندينا موتورز — استيراد سيارات من كوريا الجنوبية إلى مصر والسعودية والخليج</footer>
<script>(function(){{var $=function(i){{return document.getElementById(i)}},WA="{WA}",c="مصر";
try{{if(Intl.DateTimeFormat().resolvedOptions().timeZone==="Asia/Riyadh")c="السعودية"}}catch(e){{}}
function seg(){{[].forEach.call(document.querySelectorAll(".seg button"),function(b){{b.setAttribute("aria-pressed",b.dataset.c===c)}})}}seg();
[].forEach.call(document.querySelectorAll(".seg button"),function(b){{b.addEventListener("click",function(){{c=b.dataset.c;seg()}})}});
var v=$("vin"),vc=$("vc");function vin(){{var x=v.value.toUpperCase().replace(/[^A-Z0-9]/g,"");if(x!==v.value)v.value=x;vc.textContent=x.length+" \u2044 17".replace("\u2044","/");vc.className=x.length===17?"ok":""}}v.addEventListener("input",vin);
$("year").addEventListener("input",function(){{var a=this.value.replace(/[٠-٩]/g,function(d){{return"٠١٢٣٤٥٦٧٨٩".indexOf(d)}}).replace(/\\D/g,"");if(a!==this.value)this.value=a}});
[].forEach.call(document.querySelectorAll(".q"),function(b){{b.addEventListener("click",function(){{var p=$("part"),t=p.value.trim();p.value=t?t+" + "+b.textContent:b.textContent;p.focus();bad(p,"e3","")}})}});
function bad(el,id,msg){{$(id).textContent=msg;if(msg)el.setAttribute("aria-invalid","true");else el.removeAttribute("aria-invalid")}}
$("f").addEventListener("submit",function(e){{e.preventDefault();vin();var b=$("brand").value.trim(),m=$("model").value.trim(),y=$("year").value.trim(),p=$("part").value.trim(),x=v.value,first=null,yn=+y,now=new Date().getFullYear()+1;
["brand","model","year"].forEach(function(i){{$(i).removeAttribute("aria-invalid")}});
var m1=!b?"اكتب ماركة العربية.":!m?"اكتب الموديل.":!(y.length===4&&yn>=1980&&yn<=now)?"اكتب سنة الصنع بأربع أرقام، مثلاً 2022.":"";
bad($(!b?"brand":!m?"model":"year"),"e1",m1);if(m1)first=$(!b?"brand":!m?"model":"year");
var m2=x&&x.length!==17?"رقم الشاسيه لازم يكون 17 حرف ورقم. المكتوب "+x.length+". صححه أو امسحه.":x&&/[IOQ]/.test(x)?"رقم الشاسيه مفيهوش الحروف I و O و Q. راجعه (ممكن تكون 1 أو 0).":"";bad(v,"e2",m2);if(m2&&!first)first=v;
var m3=!p?"اكتب القطعة اللي محتاجها.":"";bad($("part"),"e3",m3);if(m3&&!first)first=$("part");
if(first){{first.focus();first.scrollIntoView({{block:"center",behavior:"smooth"}});return}}
var L=["طلب قطعة غيار — أفندينا موتورز","العربية: "+b+" "+m+" "+y];if(x)L.push("رقم الشاسيه: "+x);L.push("القطعة: "+p);if($("pn").value.trim())L.push("رقم القطعة: "+$("pn").value.trim());L.push("الاستلام في: "+c);if($("name").value.trim())L.push("الاسم: "+$("name").value.trim());
location.href="https://wa.me/"+WA+"?text="+encodeURIComponent(L.join("\\n"))}})}})();</script>
</body></html>'''


def write(repo, site):
    d = os.path.join(repo, 'parts')
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(page(site))
    return site + 'parts/'
