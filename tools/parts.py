"""The spare-parts page, /parts/ (owner asked for it on 2026-12-31 and gave the WhatsApp number, one for Egypt and
Saudi Arabia). He wanted it simple: one card, the site's own header above and footer below, one font throughout.

A visitor writes the car and the part; the page makes the message and opens WhatsApp on the parts number. Nothing
is stored or sent anywhere else: the visitor sends the message himself."""
import html, json, os
E = lambda t: html.escape(str(t), quote=True)
WA = "201151596777"          # +20 115 159 6777
_R = 'U+060C,U+061B,U+061F,U+0621-063A,U+0640-0652,U+0660-066C,U+0670,U+067E,U+0686,U+06A4,U+06AF,U+200C-200F'
_L = 'U+0020-007E,U+00A0,U+00AB,U+00B0,U+00B2,U+00B7,U+00BB,U+00D7,U+2013,U+2014,U+2018-201E,U+2022,U+2026,U+2190-2193,U+2212'
FONT = "".join(f'@font-face{{font-family:"Noto Kufi Arabic";font-weight:{w};font-display:swap;src:url(/assets/fonts/kufi-{s}-{w}.woff2) format("woff2");unicode-range:{r}}}'
               for w in (500, 700, 800) for s, r in (('arabic', _R), ('latin', _L)))
CSS = (':root{--bg:#F3F5F7;--card:#fff;--fg:#0B1E28;--mut:#4F6370;--line:#D5DDE3;--navy:#002838;--ok:#0B6B3D;--bad:#B3261E}'
       '@media (prefers-color-scheme:dark){:root{--bg:#0B1419;--card:#13212A;--fg:#E8EEF2;--mut:#9DB0BC;--line:#2A3D49;--ok:#7FDDAA;--bad:#FF9A92;color-scheme:dark}}'
       '*{box-sizing:border-box}body{margin:0;font:500 16px/1.8 "Noto Kufi Arabic",system-ui,sans-serif;background:var(--bg);color:var(--fg)}'
       'input,textarea,button{font:inherit}'
       'main{max-width:1180px;margin:0 auto;padding:calc(104px + env(safe-area-inset-top,0px)) max(16px,env(safe-area-inset-right,0px)) 56px max(16px,env(safe-area-inset-left,0px))}'
       'h1{font-size:2rem;font-weight:800;line-height:1.4;margin:0 0 20px}'
       '.card{max-width:760px;margin:0 auto;background:var(--card);border:1px solid var(--line);border-radius:22px;padding:28px}'
       '.card h2{font-size:1.4rem;font-weight:800;line-height:1.5;margin:0;text-align:center;text-wrap:balance}.card>p{margin:.2rem 0 1.3rem;text-align:center;color:var(--mut)}'
       '.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media (max-width:600px){.two{grid-template-columns:1fr}.card{padding:20px 16px}h1{font-size:1.6rem}}'
       'label{display:block;font-weight:700;margin:0 0 14px}label small{font-weight:500;color:var(--mut);font-size:.85rem}'
       'input,textarea{display:block;width:100%;margin-top:6px;font-weight:500;color:inherit;background:var(--bg);border:1.5px solid var(--line);border-radius:14px;padding:.7rem .9rem;min-height:52px}'
       'textarea{min-height:104px;resize:vertical}input:focus,textarea:focus,.go:focus-visible{outline:3px solid #2F7FB5;outline-offset:1px}.ltr{direction:ltr;text-align:left}'
       '#vin{text-transform:uppercase;letter-spacing:.08em}[aria-invalid=true]{border-color:var(--bad)}'
       '.hint{display:block;font-weight:500;color:var(--mut);font-size:.85rem;line-height:1.7;margin-top:6px}.er{display:block;color:var(--bad);font-size:.88rem;font-weight:700;margin-top:4px}.er:empty{display:none}'
       '.go{display:flex;align-items:center;justify-content:center;gap:.6em;width:100%;font-weight:700;font-size:1.1rem;border:0;border-radius:14px;background:#117A43;color:#fff;min-height:58px;cursor:pointer;margin-top:6px}.go:hover{filter:brightness(1.08)}.go svg{width:22px;height:22px}'
       '.after{text-align:center;color:var(--mut);font-size:.88rem;margin:12px 0 0}.num{direction:ltr;unicode-bidi:isolate;font-weight:700;white-space:nowrap}'
       # the site's footer, as on the home page
       '.wrap{max-width:1180px;margin:0 auto;padding-inline:max(16px,env(safe-area-inset-left,0px))}'
       '.site-foot{background:#001620;color:#C9D8DF;padding-block:2.5rem 1.25rem;padding-bottom:calc(1.25rem + env(safe-area-inset-bottom,0px))}'
       '.foot-grid{display:grid;grid-template-columns:1.6fr 1fr;gap:28px}.foot-grid>*{min-width:0}@media (max-width:560px){.foot-grid{grid-template-columns:1fr}}'
       '.foot-logo{display:inline-block;background:rgba(255,255,255,.9);border-radius:14px;padding:4px 10px;line-height:0}.foot-logo img{height:72px;width:auto;display:block}'
       '.foot-brand p{margin:.8rem 0 0;font-size:.9rem;max-width:36ch;color:#9DB6C2}.site-foot h3{font-size:.95rem;font-weight:700;color:#fff;margin:0 0 .6rem}'
       '.foot-links{display:flex;flex-direction:column;gap:8px;align-items:flex-start}.site-foot a{color:#C9D8DF;text-decoration:none;font-size:.92rem}.site-foot a:hover{color:#E2B85A}'
       '.foot-bottom{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;border-top:1px solid rgba(255,255,255,.1);margin-top:2rem;padding-top:1rem;font-size:.82rem;color:#8FAAB7}')
WA_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" d="M12 3a9 9 0 0 0-7.7 13.6L3 21l4.5-1.2A9 9 0 1 0 12 3Z"/>'
           '<path fill="currentColor" d="M9.3 7.6c-.3 0-.7.1-1 .5-.4.5-.9 1.200-.9 2.300 0 1.200.8 2.400 1.800 3.500 1.300 1.400 2.900 2.300 4.400 2.600 1 .2 1.900-.2 2.500-.9.300-.4.400-.9.300-1.200l-2.100-1c-.3-.1-.5 0-.7.200l-.6.800c-.2.200-.4.200-.7.100-1-.5-2-1.400-2.600-2.400-.1-.2-.1-.5.1-.7l.6-.7c.2-.2.2-.5.1-.7l-.8-1.900c-.1-.3-.3-.5-.4-.5Z"/></svg>')


def footer(site):
    """the site's footer, as on the home page (the other small pages use it too)"""
    import datetime
    return f'''<footer class="site-foot"><div class="wrap foot-grid"><div class="foot-brand"><span class="foot-logo"><img src="{site}assets/logo-t.webp" alt="أفندينا موتورز" width="420" height="446" loading="lazy"></span><p>استيراد سيارات من كوريا الجنوبية إلى مصر والسعودية والخليج.</p></div>
<nav class="foot-links" aria-label="روابط الموقع"><h3>روابط سريعة</h3><a href="{site}#cars">السيارات المتاحة</a><a href="{site}#about">من نحن</a><a href="{site}#how">إزاي بنشتغل</a><a href="{site}#request">اطلب عربية</a><a href="{site}parts/">قطع غيار</a><a href="{site}equipment/">المعدات الزراعية والثقيلة</a><a href="{site}#branches">الفروع والتواصل</a></nav></div>
<div class="wrap foot-bottom"><span>© {datetime.date.today().year} أفندينا موتورز. جميع الحقوق محفوظة.</span><a href="#hnav">↑ لأعلى الصفحة</a></div></footer>'''


def page(site, sold=False):
    import datetime, extras
    nav = extras.nav_html(' hidden=""', sold, True, site, True, True).replace(f'<a href="{site}parts/">', f'<a href="{site}parts/" aria-current="page">')
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": "قطع غيار — أفندينا موتورز", "url": site + "parts/", "inLanguage": "ar",
          "isPartOf": {"@type": "WebSite", "name": "أفندينا موتورز", "url": site}}
    desc = "اطلب قطعة غيار لعربيتك من أفندينا موتورز: اكتب رقم الشاسيه ووصف العربية والقطعة المطلوبة، وابعت الطلب على واتساب ونرد عليك بالتوفر والسعر."
    return f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>قطع غيار — اطلب القطعة على واتساب | أفندينا موتورز</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="{site}parts/"><meta name="theme-color" content="#002838">
<meta property="og:type" content="website"><meta property="og:site_name" content="أفندينا موتورز"><meta property="og:title" content="قطع غيار — أفندينا موتورز"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{site}parts/"><meta property="og:image" content="{site}assets/og-cover.jpg">
<link rel="icon" type="image/png" sizes="64x64" href="{site}assets/favicon-64.png"><link rel="apple-touch-icon" href="{site}assets/apple-touch-icon.png">
<link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/kufi-arabic-500.woff2">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{FONT}{CSS}</style>{extras.nav_css()}
<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{{"token": "a8d65ec403f14ea3a96d7f4250d69be2"}}'></script></head>
<body>{nav}
<main><h1>قطع غيار</h1>
<form class="card" id="f" novalidate><h2>مش لاقي قطعة الغيار اللي محتاجها؟</h2><p>املا البيانات وابعتها على واتساب، وهنرد عليك بالتوفر والسعر.</p>
<div class="two"><label>رقم الشاسيه (VIN) <small>اختياري</small><input id="vin" class="ltr" maxlength="17" autocomplete="off" autocapitalize="characters" spellcheck="false" aria-describedby="vh"><span class="hint" id="vh">17 حرف ورقم. تلاقيه في رخصة العربية، أو تحت الزجاج الأمامي ناحية السواق، أو على باب السواق من جوه.</span><span class="er" id="e1" role="alert"></span></label>
<label>رقم الموبايل <small>اختياري</small><input id="tel" class="ltr" type="tel" inputmode="tel" autocomplete="tel" maxlength="20"></label></div>
<label>وصف عربيتك <small>(الماركة، الموديل، السنة)</small><textarea id="car" required></textarea><span class="er" id="e2" role="alert"></span></label>
<label>وصف القطعة المطلوبة<textarea id="part" required></textarea><span class="er" id="e3" role="alert"></span></label>
<button class="go" type="submit">{WA_ICON}ابعت على واتساب</button>
<p class="after">هيفتح واتساب برسالة جاهزة على <span class="num">+20 115 159 6777</span>. تقدر تبعت صورة القطعة أو الرخصة في نفس المحادثة.</p></form></main>
{footer(site)}
{extras.HEAD_JS}
<script>(function(){{var $=function(i){{return document.getElementById(i)}},v=$("vin");
function vin(){{var x=v.value.toUpperCase().replace(/[^A-Z0-9]/g,"");if(x!==v.value)v.value=x;return x}}v.addEventListener("input",vin);
function bad(el,id,msg){{$(id).textContent=msg;if(msg)el.setAttribute("aria-invalid","true");else el.removeAttribute("aria-invalid")}}
$("f").addEventListener("submit",function(e){{e.preventDefault();var x=vin(),c=$("car").value.trim(),p=$("part").value.trim(),t=$("tel").value.trim(),first=null;
var m1=x&&x.length!==17?"رقم الشاسيه لازم يكون 17 حرف ورقم، والمكتوب "+x.length+". صححه أو امسحه.":x&&/[IOQ]/.test(x)?"رقم الشاسيه مفيهوش الحروف I و O و Q. راجعه، ممكن تكون 1 أو 0.":"";bad(v,"e1",m1);if(m1)first=v;
var m2=c?"":"اكتب الماركة والموديل والسنة.";bad($("car"),"e2",m2);if(m2&&!first)first=$("car");
var m3=p?"":"اكتب القطعة اللي محتاجها.";bad($("part"),"e3",m3);if(m3&&!first)first=$("part");
if(first){{first.focus();first.scrollIntoView({{block:"center",behavior:"smooth"}});return}}
var L=["طلب قطعة غيار — أفندينا موتورز","العربية: "+c];if(x)L.push("رقم الشاسيه: "+x);L.push("القطعة: "+p);if(t)L.push("رقم الموبايل: "+t);
location.href="https://wa.me/{WA}?text="+encodeURIComponent(L.join("\\n"))}})}})();</script>
</body></html>'''


def write(repo, site, sold=False):
    d = os.path.join(repo, 'parts')
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(page(site, sold))
    return site + 'parts/'
