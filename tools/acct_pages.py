"""The customer-account pages (owner asked for accounts on 2026-12-31): /login/, /register/, /account/.

Same header, footer and font as the parts page. The pages talk to /api/acct/* (tools/cf-admin/account.js), on the
same site, and to nothing else; "Sign in with Google" loads Google's own button only when the owner's client id is
set in tools/cf-admin/wrangler.jsonc (GOOGLE_CLIENT_ID).

An account is never needed to browse or to write to the company on WhatsApp. What it adds: favourites that follow
the customer to every device and a say in what he is told about (offers, auction cars). Price alerts are kept by
the service already, but their card on the account page stays hidden until the site can really send them.
The sign-in pages and the account page are kept out of search engines.
The privacy page was removed at the owner's request on 2027-01-01 (its text is in this file's history)."""
import html, json, os, re
E = lambda t: html.escape(str(t), quote=True)

CSS = ('.tile{width:64px;height:64px;border-radius:18px;background:#F0C56A;color:#2A1E04;display:grid;place-items:center;margin:0 auto 12px}.tile svg{width:32px;height:32px}'
       '.hd{text-align:center;margin:0 0 20px}.hd h1{margin:0;font-size:1.7rem}.hd p{margin:.2rem 0 0;color:var(--mut)}'
       '.card.sm{max-width:520px}.card h2{text-align:start;font-size:1.15rem;margin:0 0 12px}.card+.card{margin-top:16px}'
       '.go.gold{background:#F0C56A;color:#2A1E04}.go.line{background:none;color:inherit;border:1.5px solid var(--line);min-height:48px;font-size:1rem}.go.red{background:none;color:var(--bad);border:1.5px solid var(--bad);min-height:48px;font-size:1rem}.go[disabled]{opacity:.6;cursor:wait}'
       '.alt{text-align:center;margin:14px 0 0;color:var(--mut)}.alt a,.lnk{color:#8A5A00;font-weight:700}@media (prefers-color-scheme:dark){.alt a,.lnk{color:#F0C56A}}'
       '.or{display:flex;align-items:center;gap:12px;color:var(--mut);max-width:520px;margin:18px auto 14px}.or::before,.or::after{content:"";flex:1;border-top:1px solid var(--line)}'
       '#gbtn{max-width:520px;margin:0 auto;display:flex;justify-content:center;min-height:44px}'
       '.msg{border-radius:12px;padding:.6rem .9rem;margin:0 0 14px;font-weight:700;font-size:.95rem}.msg.bad{background:#FDECEA;color:#8C1D18}.msg.ok{background:#E4F5EC;color:#0B5A34}.msg:empty{display:none}'
       '.pw{position:relative;display:block}.pw input{padding-left:4.6rem}.pw button{position:absolute;left:4px;bottom:4px;height:44px;min-width:44px;border:0;background:none;color:var(--mut);font-weight:700;font-size:.85rem;cursor:pointer;padding:0 .6rem}'
       '.row{display:flex;gap:10px;flex-wrap:wrap}.row .go{flex:1;margin-top:0}'
       '.chk{display:flex;align-items:center;gap:.7em;font-weight:500;margin:0 0 10px;min-height:44px}.chk input{width:22px;height:22px;min-height:0;margin:0;flex:none}'
       'ul.cl{list-style:none;padding:0;margin:0 0 12px;display:grid;gap:8px}ul.cl li{display:flex;align-items:center;gap:10px;background:var(--bg);border-radius:12px;padding:.5rem .8rem}ul.cl a{flex:1;min-width:0;color:inherit;font-weight:700;text-decoration:none}ul.cl button{border:0;background:none;color:var(--bad);font-weight:700;cursor:pointer;min-height:40px}'
       '.mut{color:var(--mut);font-size:.92rem;margin:0 0 12px}.pp h2{font-size:1.2rem;font-weight:800;margin:1.4rem 0 .3rem}.pp p,.pp li{margin:.3rem 0}.pp{max-width:760px;margin:0 auto}'
       '[hidden]{display:none!important}')
ICON = {'in': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 3h3a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3h-3"/><path d="M10 17l5-5-5-5"/><path d="M15 12H3"/></svg>',
        'new': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0"/><path d="M19 8v6M16 11h6"/></svg>',
        'me': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>'}
# what the service's short answers mean, in the customer's words
ERR = {"email": "اكتب الإيميل صح، مثلاً name@gmail.com.", "password": "كلمة السر لازم تكون 8 حروف أو أكتر.", "exists": "الإيميل ده عليه حساب قبل كده. سجّل دخول بيه.",
       "wrong": "الإيميل أو كلمة السر مش مظبوطين.", "slow": "محاولات كتير ورا بعض. استنى ساعة وجرّب تاني.", "signin": "سجّل دخولك الأول.",
       "off": "الدخول بجوجل مش متاح دلوقتي.", "busy": "حصل ضغط، جرّب تاني بعد لحظة.", "net": "مفيش اتصال بالنت، أو الخدمة مش بترد. جرّب تاني.",
       "mailoff": "استعادة كلمة السر مش متاحة دلوقتي. كلمنا على واتساب ونساعدك.", "link": "الرابط ده انتهى أو اتستخدم قبل كده. اطلب رابط جديد."}
# shared by the three pages: one request to the service, and where to go after signing in (this site only)
JS = ('<script>var AF=(function(){var E=' + json.dumps(ERR, ensure_ascii=False) + ';function api(m,p,b){return fetch("/api/acct/"+p,{method:m,credentials:"same-origin",headers:m==="GET"?{}:{"content-type":"application/json"},body:m==="GET"?void 0:JSON.stringify(b||{})})'
      '.then(function(r){return r.json().then(function(j){j.status=r.status;return j},function(){return{error:"net",status:r.status}})},function(){return{error:"net",status:0}})}'
      'function say(el,j,ok){el.className="msg "+(j&&j.error?"bad":"ok");el.textContent=j&&j.error?(E[j.error]||"حصلت مشكلة. جرّب تاني."):(ok||"")}'
      'function next(){var n=new URLSearchParams(location.search).get("next")||"";return /^\\/(?!\\/)[A-Za-z0-9\\/_\\-?=&#.%]*$/.test(n)?n:"/account/"}'
      'function favs(){try{var a=JSON.parse(localStorage.getItem("afandina-favs")||"[]");return Array.isArray(a)?a.filter(function(x){return typeof x==="string"}).slice(0,300):[]}catch(e){return[]}}'
      'function keep(me){try{if(me&&me.favs)localStorage.setItem("afandina-favs",JSON.stringify(me.favs))}catch(e){}}'
      'function eye(){[].forEach.call(document.querySelectorAll(".pw button"),function(b){b.addEventListener("click",function(){var i=b.parentNode.querySelector("input"),s=i.type==="password";i.type=s?"text":"password";b.textContent=s?"إخفاء":"إظهار"})})}'
      'return{api:api,say:say,next:next,favs:favs,keep:keep,eye:eye}})();</script>')


def client_id(repo):
    try:
        m = re.search(r'"GOOGLE_CLIENT_ID"\s*:\s*"([^"]*)"', open(os.path.join(repo, 'tools', 'cf-admin', 'wrangler.jsonc'), encoding='utf-8').read())
        return m.group(1) if m and re.fullmatch(r'[0-9A-Za-z._-]+\.apps\.googleusercontent\.com', m.group(1)) else ''
    except OSError:
        return ''


def _google(cid):
    """Google's own button, only when the owner's client id is set"""
    if not cid:
        return '', ''
    return ('<div class="or">أو</div><div id="gbtn"></div>',
            '<script>function afG(){google.accounts.id.initialize({client_id:' + json.dumps(cid)
            + ',callback:function(r){var m=document.getElementById("msg");AF.api("POST","google",{credential:r.credential,favs:AF.favs()}).then(function(j){if(j.error){AF.say(m,j);return}AF.keep(j.me);location.replace(AF.next())})}});'
            'google.accounts.id.renderButton(document.getElementById("gbtn"),{theme:"outline",size:"large",shape:"pill",text:"continue_with",locale:"ar",width:Math.min(400,document.getElementById("gbtn").clientWidth||320)})}</script><script src="https://accounts.google.com/gsi/client" async defer onload="afG()"></script>')


def _shell(site, sold, path, title, desc, body, script, index=False):
    import extras, parts
    nav = extras.nav_html(' hidden=""', sold, True, site, True, True)
    return f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)} | أفندينا موتورز</title><meta name="description" content="{E(desc)}">{'' if index else '<meta name="robots" content="noindex,follow">'}
<link rel="canonical" href="{site}{path}"><meta name="theme-color" content="#002838"><meta name="referrer" content="strict-origin-when-cross-origin">
<link rel="icon" type="image/png" sizes="64x64" href="{site}assets/favicon-64.png"><link rel="apple-touch-icon" href="{site}assets/apple-touch-icon.png">
<link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/kufi-arabic-500.woff2">
<style>{parts.FONT}{parts.CSS}{CSS}</style>{extras.nav_css()}</head>
<body>{nav}
<main>{body}</main>
{parts.footer(site)}
{extras.HEAD_JS}{JS}{script}
</body></html>'''


def login(site, sold, cid):
    g, gs = _google(cid)
    body = f'''<div class="hd"><div class="tile">{ICON['in']}</div><h1>تسجيل الدخول</h1><p>ادخل على حسابك: مفضلتك وتنبيهات الأسعار.</p></div>
<form class="card sm" id="f" novalidate><p class="msg" id="msg" role="alert"></p>
<label>الإيميل<input id="email" class="ltr" type="email" inputmode="email" autocomplete="username" required></label>
<label>كلمة السر<span class="pw"><input id="pass" class="ltr" type="password" autocomplete="current-password" required><button type="button">إظهار</button></span></label>
<button class="go gold" type="submit">تسجيل الدخول</button>
<p class="alt">معندكش حساب؟ <a href="{site}register/" id="alt">اعمل حساب جديد</a></p>
<p class="alt" id="fgw" hidden><a href="#forgot" id="fg">نسيت كلمة السر؟</a></p></form>
<form class="card sm" id="ff" hidden novalidate><h2 style="margin:0 0 8px;font-size:1.15rem">استعادة كلمة السر</h2><p class="mut">اكتب إيميل حسابك وهنبعتلك رابط صالح لساعة تعمل بيه كلمة سر جديدة.</p><p class="msg" id="fmsg" role="alert"></p>
<label>الإيميل<input id="femail" class="ltr" type="email" inputmode="email" autocomplete="username" required></label><button class="go gold" type="submit">ابعتلي الرابط</button></form>{g}'''
    script = '''<script>AF.eye();(function(){var q=location.search;if(q)document.getElementById("alt").href+=q;AF.api("GET","me").then(function(j){if(j.me)location.replace(AF.next())});
AF.api("GET","mail").then(function(j){if(j.on){document.getElementById("fgw").hidden=false;if(location.hash==="#forgot")document.getElementById("ff").hidden=false}});
var ff=document.getElementById("ff"),fm=document.getElementById("fmsg");document.getElementById("fg").addEventListener("click",function(e){e.preventDefault();ff.hidden=false;document.getElementById("femail").value=document.getElementById("email").value;document.getElementById("femail").focus()});
ff.addEventListener("submit",function(e){e.preventDefault();var em=document.getElementById("femail").value.trim(),b=ff.querySelector(".go");if(!/^[^\\s@]+@[^\\s@]+\\.[A-Za-z0-9-]{2,}$/.test(em)){AF.say(fm,{error:"email"});return}
b.disabled=true;AF.api("POST","forgot",{email:em}).then(function(j){b.disabled=false;if(j.error){AF.say(fm,j);return}AF.say(fm,null,"لو الإيميل ده عليه حساب، هيوصلك رابط خلال دقايق. بص في الرسائل غير المرغوبة كمان.")})});
var f=document.getElementById("f"),m=document.getElementById("msg"),b=f.querySelector(".go");f.addEventListener("submit",function(e){e.preventDefault();var em=document.getElementById("email").value.trim(),p=document.getElementById("pass").value;
if(!em||!p){AF.say(m,{error:"wrong"});return}b.disabled=true;AF.api("POST","login",{email:em,password:p}).then(function(j){b.disabled=false;if(j.error){AF.say(m,j);return}
var mine=AF.favs();if(mine.length)AF.api("PUT","data",{addFavs:mine}).then(function(k){AF.keep(k.me||j.me);location.replace(AF.next())});else{AF.keep(j.me);location.replace(AF.next())}})})})();</script>'''
    if cid:
        a = 'b.disabled=false;if(j.error){AF.say(m,j);return}'
        assert script.count(a) == 1
        script = script.replace(a, 'b.disabled=false;if(j.error){AF.say(m,j);if(j.error==="wrong")m.textContent+=" لو حسابك معمول بجوجل، ادخل بزر جوجل اللي تحت.";return}')
    script += gs
    return _shell(site, sold, 'login/', 'تسجيل الدخول', 'ادخل على حسابك في أفندينا موتورز.', body, script)


def register(site, sold, cid):
    g, gs = _google(cid)
    body = f'''<div class="hd"><div class="tile">{ICON['new']}</div><h1>حساب جديد</h1><p>احفظ مفضلتك، وخلّينا نبلّغك لما سعر عربية ينزل أو ينزل عرض جديد.</p></div>
<form class="card sm" id="f" novalidate><p class="msg" id="msg" role="alert"></p>
<label>الاسم<input id="name" autocomplete="name" maxlength="80"></label>
<label>الإيميل<input id="email" class="ltr" type="email" inputmode="email" autocomplete="username" required></label>
<label>رقم الموبايل <small>اختياري، بكود الدولة</small><input id="tel" class="ltr" type="tel" inputmode="tel" autocomplete="tel" maxlength="24"></label>
<label>كلمة السر <small>8 حروف أو أكتر</small><span class="pw"><input id="pass" class="ltr" type="password" autocomplete="new-password" minlength="8" required><button type="button">إظهار</button></span></label>
<label>تأكيد كلمة السر<span class="pw"><input id="pass2" class="ltr" type="password" autocomplete="new-password" required><button type="button">إظهار</button></span></label>
<button class="go gold" type="submit">إنشاء الحساب</button>
<p class="alt">عندك حساب؟ <a href="{site}login/" id="alt">سجّل دخول</a></p></form>{g}'''
    script = '''<script>AF.eye();(function(){var q=location.search;if(q)document.getElementById("alt").href+=q;var $=function(i){return document.getElementById(i)},f=$("f"),m=$("msg"),b=f.querySelector(".go");
f.addEventListener("submit",function(e){e.preventDefault();var em=$("email").value.trim(),p=$("pass").value;
if(!/^[^\\s@]+@[^\\s@]+\\.[A-Za-z0-9-]{2,}$/.test(em)){AF.say(m,{error:"email"});$("email").focus();return}
if(p.length<8){AF.say(m,{error:"password"});$("pass").focus();return}
if(p!==$("pass2").value){m.className="msg bad";m.textContent="كلمة السر وتأكيدها مش زي بعض.";$("pass2").focus();return}
b.disabled=true;AF.api("POST","register",{email:em,password:p,name:$("name").value,phone:$("tel").value,favs:AF.favs()}).then(function(j){b.disabled=false;if(j.error){AF.say(m,j);return}AF.keep(j.me);location.replace(AF.next())})})})();</script>''' + gs
    return _shell(site, sold, 'register/', 'حساب جديد', 'اعمل حساب في أفندينا موتورز: مفضلتك وتنبيهات الأسعار والعروض.', body, script)


def reset(site, sold):
    body = f'''<div class="hd"><div class="tile">{ICON['in']}</div><h1>كلمة سر جديدة</h1><p>اكتب كلمة السر الجديدة لحسابك.</p></div>
<form class="card sm" id="f" novalidate><p class="msg" id="msg" role="alert"></p><input type="text" autocomplete="username" id="un" hidden>
<label>كلمة السر الجديدة <small>8 حروف أو أكتر</small><span class="pw"><input id="pass" class="ltr" type="password" autocomplete="new-password" minlength="8" required><button type="button">إظهار</button></span></label>
<label>تأكيد كلمة السر<span class="pw"><input id="pass2" class="ltr" type="password" autocomplete="new-password" required><button type="button">إظهار</button></span></label>
<button class="go gold" type="submit">حفظ والدخول</button>
<p class="alt"><a href="{site}login/#forgot">اطلب رابط جديد</a></p></form>'''
    script = '''<script>AF.eye();(function(){var $=function(i){return document.getElementById(i)},f=$("f"),m=$("msg"),b=f.querySelector(".go"),t=new URLSearchParams(location.search).get("t")||"";
if(!/^[A-Za-z0-9_-]{20,64}$/.test(t)){AF.say(m,{error:"link"});b.disabled=true}
f.addEventListener("submit",function(e){e.preventDefault();var p=$("pass").value;if(p.length<8){AF.say(m,{error:"password"});$("pass").focus();return}
if(p!==$("pass2").value){m.className="msg bad";m.textContent="كلمة السر وتأكيدها مش زي بعض.";$("pass2").focus();return}
b.disabled=true;AF.api("POST","reset",{token:t,password:p}).then(function(j){if(j.error){b.disabled=j.error==="link";AF.say(m,j);return}AF.keep(j.me);AF.say(m,null,"اتحفظت. بندخّلك…");setTimeout(function(){location.replace("/account/")},600)})})})();</script>'''
    return _shell(site, sold, 'reset/', 'كلمة سر جديدة', 'اعمل كلمة سر جديدة لحسابك في أفندينا موتورز.', body, script)


def account(site, sold):
    body = f'''<div class="hd"><div class="tile">{ICON['me']}</div><h1 id="hi">حسابي</h1><p id="who" class="ltr" style="text-align:center"></p></div>
<p class="msg card sm" id="msg" role="status" style="margin:0 auto 16px"></p>
<div id="all" hidden>
<section class="card sm"><h2>المفضلة</h2><p class="mut" id="fn"></p><ul class="cl" id="fl"></ul><a class="go line" href="{site}?fav=1#cars" style="text-decoration:none">افتح المفضلة في المعرض</a></section>
<section class="card sm" id="ac" hidden><h2>تنبيهات السعر</h2><p class="mut" id="an"></p><ul class="cl" id="al"></ul></section>
<section class="card sm"><h2>بلّغني بالجديد</h2><label class="chk"><input type="checkbox" id="n1">عروض أفندينا</label><label class="chk"><input type="checkbox" id="n2">عربيات المزاد</label></section>
<form class="card sm" id="pf" novalidate><h2>بياناتي</h2><label>الاسم<input id="name" autocomplete="name" maxlength="80"></label><label>رقم الموبايل <small>اختياري</small><input id="tel" class="ltr" type="tel" inputmode="tel" autocomplete="tel" maxlength="24"></label><button class="go line" type="submit">حفظ</button></form>
<form class="card sm" id="wf" novalidate><h2 id="wt">تغيير كلمة السر</h2><input type="text" autocomplete="username" id="un" hidden>
<label id="ol">كلمة السر الحالية<span class="pw"><input id="old" class="ltr" type="password" autocomplete="current-password"><button type="button">إظهار</button></span></label>
<label>كلمة السر الجديدة <small>8 حروف أو أكتر</small><span class="pw"><input id="np" class="ltr" type="password" autocomplete="new-password" minlength="8"><button type="button">إظهار</button></span></label><button class="go line" type="submit">حفظ كلمة السر</button></form>
<section class="card sm"><div class="row"><button class="go line" type="button" id="out">تسجيل الخروج</button><button class="go red" type="button" id="del">حذف الحساب</button></div>
<div id="dz" hidden style="margin-top:14px"><p class="mut">الحذف نهائي: المفضلة والتنبيهات وبياناتك هتتمسح.</p><label id="dl">اكتب كلمة السر للتأكيد<span class="pw"><input id="dp" class="ltr" type="password" autocomplete="current-password"><button type="button">إظهار</button></span></label><button class="go red" type="button" id="del2">تأكيد حذف الحساب</button></div></section>
</div>'''
    script = '''<script>AF.eye();(function(){var $=function(i){return document.getElementById(i)},m=$("msg"),me=null;
function title(id,a){fetch("/car/"+id+"/").then(function(r){return r.ok?r.text():""}).then(function(t){var x=/<h1>([^<]{2,120})/.exec(t);if(x){var d=document.createElement("textarea");d.innerHTML=x[1];a.textContent=d.value}else{a.textContent="عربية مش متاحة دلوقتي ("+id+")"}}).catch(function(){})}
function list(ul,arr,drop){ul.textContent="";arr.slice(0,40).forEach(function(id){var li=document.createElement("li"),a=document.createElement("a"),b=document.createElement("button");a.href="/car/"+id+"/";a.textContent=id;title(id,a);b.type="button";b.textContent="شيل";b.addEventListener("click",function(){drop(id)});li.append(a,b);ul.append(li)})}
function show(){$("all").hidden=false;$("hi").textContent=me.name?"أهلاً "+me.name:"حسابي";$("who").textContent=me.email;$("un").value=me.email;
$("fn").textContent=me.favs.length?"عندك "+me.favs.length+" عربية في المفضلة.":"لسه مفيش عربيات في المفضلة. دوس على القلب اللي على أي عربية في المعرض.";
list($("fl"),me.favs,function(id){put({favs:me.favs.filter(function(x){return x!==id})})});
$("an").textContent=me.alerts.length?"هنبلّغك لو سعر العربيات دي نزل:":"مفيش تنبيهات. افتح أي عربية ودوس «بلّغني لو السعر نزل بالإيميل».";
list($("al"),me.alerts,function(id){put({dropAlert:id})});
$("n1").checked=me.notify.offers;$("n2").checked=me.notify.auction;if(document.activeElement!==$("name"))$("name").value=me.name;if(document.activeElement!==$("tel"))$("tel").value=me.phone;
$("ol").hidden=!me.hasPassword;$("dl").hidden=!me.hasPassword;$("wt").textContent=me.hasPassword?"تغيير كلمة السر":"اعمل كلمة سر (اختياري)";AF.keep(me)}
function put(b,ok){return AF.api("PUT","data",b).then(function(j){if(j.error){if(j.status===401){location.replace("/login/?next=/account/");return j}AF.say(m,j);return j}me=j.me;show();if(ok)AF.say(m,null,ok);return j})}
AF.api("GET","me").then(function(j){if(!j.me){if(j.error){AF.say(m,j);return}location.replace("/login/?next=/account/");return}me=j.me;show()});AF.api("GET","mail").then(function(j){if(j.on)$("ac").hidden=false});
$("n1").addEventListener("change",function(){put({notify:{offers:$("n1").checked,auction:$("n2").checked}},"اتحفظ.")});$("n2").addEventListener("change",function(){put({notify:{offers:$("n1").checked,auction:$("n2").checked}},"اتحفظ.")});
$("pf").addEventListener("submit",function(e){e.preventDefault();put({name:$("name").value,phone:$("tel").value},"بياناتك اتحفظت.")});
$("wf").addEventListener("submit",function(e){e.preventDefault();var p=$("np").value;if(p.length<8){AF.say(m,{error:"password"});m.scrollIntoView({block:"center"});return}
AF.api("POST","password",{old:$("old").value,password:p}).then(function(j){if(j.error){if(j.error==="wrong"){m.className="msg bad";m.textContent="كلمة السر الحالية مش مظبوطة."}else AF.say(m,j)}else{me=j.me;$("old").value=$("np").value="";show();AF.say(m,null,"كلمة السر اتغيرت. أي جهاز تاني كان داخل بالحساب خرج.")}m.scrollIntoView({block:"center"})})});
$("out").addEventListener("click",function(){AF.api("POST","logout").then(function(){location.replace("/")})});
$("del").addEventListener("click",function(){$("dz").hidden=!$("dz").hidden});
$("del2").addEventListener("click",function(){AF.api("POST","delete",{password:$("dp").value}).then(function(j){if(j.error){if(j.error==="wrong"){m.className="msg bad";m.textContent="كلمة السر مش مظبوطة."}else AF.say(m,j);m.scrollIntoView({block:"center"});return}try{localStorage.removeItem("afandina-favs")}catch(e){}location.replace("/")})})})();</script>'''
    return _shell(site, sold, 'account/', 'حسابي', 'حسابك في أفندينا موتورز.', body, script)


def write(repo, site, sold=False):
    """writes the four pages; returns the addresses that belong in the sitemap (none: they are kept out of search)"""
    cid = client_id(repo)
    for path, text in (('login', login(site, sold, cid)), ('register', register(site, sold, cid)), ('account', account(site, sold)), ('reset', reset(site, sold))):
        os.makedirs(os.path.join(repo, path), exist_ok=True)
        open(os.path.join(repo, path, 'index.html'), 'w', encoding='utf-8').write(text)
    return []
