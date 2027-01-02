// Customer accounts for afandinacars.com (owner asked for them on 2026-12-31): /api/acct/*
//
//   POST   /api/acct/register   {email, password, name?, phone?}   -> signs in
//   POST   /api/acct/login      {email, password}
//   POST   /api/acct/google     {credential}   a Google ID token from the "Sign in with Google" button
//   POST   /api/acct/logout
//   GET    /api/acct/me         the signed-in customer: name, favourites, price alerts, what to be told about
//   PUT    /api/acct/data       {favs?, alerts?, notify?, name?, phone?}
//   POST   /api/acct/password   {old, password}
//   POST   /api/acct/delete     {password?}    the customer deletes the account and everything in it
//   POST   /api/acct/forgot     {email}        e-mails a reset link (the answer is the same whether or not the address exists)
//   POST   /api/acct/reset      {token, password}   sets a new password from that link and signs in
//   GET    /api/acct/mail       {on: true|false}  whether the site can send e-mail (the pages hide "forgot" until it can)
//
// E-mail goes through Resend (https://resend.com) when the secret RESEND_KEY is set on the Worker (the owner enters it
// in the Cloudflare dashboard; it is never in this repository) and MAIL_FROM names the sender on a domain verified
// there. Without the key nothing is sent and "forgot" answers {error:"mailoff"}.
//   acct/reset/<sha256(token)>  a reset request: who, until when (one hour, one use)
//
// Everything is kept in the private bucket (the one the dashboard lives in), under acct/:
//   acct/secret                 the key that signs sign-in cookies, made here the first time it is needed
//   acct/u/<sha256(email)>.json one customer
//   acct/rl/<...>               counters that slow down guessing
// A password is never stored: only PBKDF2-SHA256 of it with its own salt. Nothing here is readable from the web.
//
// A session is a cookie signed by this Worker (HttpOnly, Secure, SameSite=Lax, 30 days). Changing the password or
// deleting the account ends every session of that customer. Requests that change anything must come from the site
// itself (Origin check) and be JSON, so another website cannot make a visitor's browser act for him.

const SITE = "https://afandinacars.com";
const DAY = 86400;
const SESSION_DAYS = 30;
const ITER = 100000;                 // the most PBKDF2 rounds a Worker allows
const MAX_FAVS = 300, MAX_ALERTS = 100;
const ID = /^[A-Za-z0-9-]{3,40}$/;
const enc = new TextEncoder();

const b64u = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64u = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4)), c => c.charCodeAt(0));
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
const sha = async s => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));

function out(o, status = 200, cookies = []) {
  const h = new Headers({ "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex, nofollow", "x-content-type-options": "nosniff" });
  for (const c of cookies) h.append("set-cookie", c);
  return new Response(JSON.stringify(o), { status, headers: h });
}
const fail = (code, status = 400) => out({ error: code }, status);

// ---- the signing key ----
let KEY = null;
async function key(env) {
  if (KEY) return KEY;
  let o = await env.ADMIN.get("acct/secret");
  let raw;
  if (o) raw = new Uint8Array(await o.arrayBuffer());
  else {
    raw = crypto.getRandomValues(new Uint8Array(32));
    // whichever key is in the bucket wins: two Workers starting at the same moment must end up with one key
    await env.ADMIN.put("acct/secret", raw, { onlyIf: new Headers({ "if-none-match": "*" }) }).catch(() => null);
    o = await env.ADMIN.get("acct/secret");
    if (!o) { await env.ADMIN.put("acct/secret", raw); o = await env.ADMIN.get("acct/secret"); }
    raw = new Uint8Array(await o.arrayBuffer());
  }
  KEY = await crypto.subtle.importKey("raw", raw, { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
  return KEY;
}

// ---- passwords ----
async function pbkdf(password, salt, iter) {
  const k = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations: iter }, k, 256));
}
async function makePw(password) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  return { s: b64u(salt), h: b64u(await pbkdf(password, salt, ITER)), i: ITER };
}
async function checkPw(password, pw) {
  if (!pw || !pw.s || !pw.h) return false;
  const a = await pbkdf(password, unb64u(pw.s), pw.i || ITER), b = unb64u(pw.h);
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a[i] ^ b[i];
  return d === 0;
}
const okPassword = p => typeof p === "string" && p.length >= 8 && p.length <= 200;

// ---- customers ----
const normEmail = e => String(e || "").trim().toLowerCase();
const okEmail = e => e.length <= 254 && /^[^\s@<>"'\\]+@[^\s@<>"'\\]+\.[a-z0-9-]{2,}$/.test(e);
const userKey = async email => "acct/u/" + await sha(email) + ".json";
async function load(env, k) {
  const o = await env.ADMIN.get(k);
  if (!o) return null;
  try { return { u: JSON.parse(await o.text()), etag: o.etag }; } catch (e) { return null; }
}
// a write that loses to another write of the same customer says so (false) instead of undoing it
async function save(env, k, u, etag) {
  const r = await env.ADMIN.put(k, JSON.stringify(u), Object.assign({ httpMetadata: { contentType: "application/json" } }, etag ? { onlyIf: { etagMatches: etag } } : {}));
  return !!r;
}
const clean = (s, n) => String(s == null ? "" : s).replace(/[\u0000-\u001f\u007f<>]/g, "").trim().slice(0, n);
const ids = (a, max) => [...new Set((Array.isArray(a) ? a : []).filter(x => typeof x === "string" && ID.test(x)))].slice(0, max);
const view = u => ({ email: u.email, name: u.name || "", phone: u.phone || "", favs: u.favs || [], alerts: u.alerts || [], notify: { offers: !!(u.notify && u.notify.offers), auction: !!(u.notify && u.notify.auction) }, hasPassword: !!u.pw, google: !!u.g, created: u.created });

// ---- sessions ----
async function cookieFor(env, u) {
  const exp = Math.floor(Date.now() / 1000) + SESSION_DAYS * DAY;
  const body = b64u(enc.encode(JSON.stringify({ k: await sha(u.email), v: u.ver || 1, e: exp })));
  const sig = b64u(await crypto.subtle.sign("HMAC", await key(env), enc.encode(body)));
  const base = `; Path=/; Max-Age=${SESSION_DAYS * DAY}; Secure; SameSite=Lax`;
  // af_s is the session (the page's scripts cannot read it); af_u only tells the page "someone is signed in"
  return [`af_s=${body}.${sig}${base}; HttpOnly`, `af_u=1${base}`];
}
const noCookies = () => ["af_s=; Path=/; Max-Age=0; Secure; SameSite=Lax; HttpOnly", "af_u=; Path=/; Max-Age=0; Secure; SameSite=Lax"];
async function session(req, env) {
  const m = /(?:^|;\s*)af_s=([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)/.exec(req.headers.get("cookie") || "");
  if (!m) return null;
  let ok = false, p;
  try {
    ok = await crypto.subtle.verify("HMAC", await key(env), unb64u(m[2]), enc.encode(m[1]));
    p = JSON.parse(new TextDecoder().decode(unb64u(m[1])));
  } catch (e) { return null; }
  if (!ok || !p || !/^[0-9a-f]{64}$/.test(p.k || "") || !(p.e > Date.now() / 1000)) return null;
  const k = "acct/u/" + p.k + ".json", r = await load(env, k);
  if (!r || (r.u.ver || 1) !== p.v) return null;
  return { k, u: r.u, etag: r.etag };
}

// ---- slowing down guessing: at most `limit` tries per `secs` for one thing ----
async function tooMany(env, what, limit, secs) {
  const k = "acct/rl/" + await sha(what), now = Math.floor(Date.now() / 1000);
  let c = { n: 0, t: now };
  const o = await env.ADMIN.get(k);
  if (o) { try { c = JSON.parse(await o.text()); } catch (e) { } }
  if (now - c.t >= secs) c = { n: 0, t: now };
  c.n++;
  await env.ADMIN.put(k, JSON.stringify(c)).catch(() => null);
  return c.n > limit;
}
const ipOf = req => req.headers.get("cf-connecting-ip") || "?";

// ---- Google ----
let CERTS = { at: 0, keys: [] };
async function googleEmail(token, clientId) {
  const part = String(token || "").split(".");
  if (part.length !== 3) return null;
  let head, p;
  try { head = JSON.parse(new TextDecoder().decode(unb64u(part[0]))); p = JSON.parse(new TextDecoder().decode(unb64u(part[1]))); } catch (e) { return null; }
  if (head.alg !== "RS256") return null;
  if (Date.now() - CERTS.at > 3600e3 || !CERTS.keys.some(k => k.kid === head.kid)) {
    const r = await fetch("https://www.googleapis.com/oauth2/v3/certs");
    if (!r.ok) return null;
    CERTS = { at: Date.now(), keys: (await r.json()).keys || [] };
  }
  const jwk = CERTS.keys.find(k => k.kid === head.kid);
  if (!jwk) return null;
  const k = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  if (!await crypto.subtle.verify("RSASSA-PKCS1-v1_5", k, unb64u(part[2]), enc.encode(part[0] + "." + part[1]))) return null;
  const now = Date.now() / 1000;
  if (p.aud !== clientId || !["accounts.google.com", "https://accounts.google.com"].includes(p.iss) || !(p.exp > now) || p.email_verified !== true || !p.email) return null;
  return { email: normEmail(p.email), name: clean(p.name, 80), sub: String(p.sub || "") };
}

// ---- e-mail ----
export const mailOn = env => !!(env.RESEND_KEY && env.MAIL_FROM);
export async function sendMail(env, to, subject, html, text) {
  if (!mailOn(env)) return false;
  const r = await fetch("https://api.resend.com/emails", { method: "POST", headers: { authorization: "Bearer " + env.RESEND_KEY, "content-type": "application/json" },
    body: JSON.stringify({ from: env.MAIL_FROM, to: [to], subject, html, text }) });
  return r.ok;
}
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
// one look for every e-mail the site sends: dark header, one button, plain words
export function mailHtml(title, lines, btn, href, foot) {
  return `<!doctype html><html dir="rtl" lang="ar"><body style="margin:0;background:#f3f4f6;font-family:Tahoma,Arial,sans-serif;color:#1c1c1c"><div style="max-width:560px;margin:0 auto;padding:24px 14px">
<div style="background:#002838;color:#F1CB72;border-radius:14px 14px 0 0;padding:16px 20px;font-weight:700;font-size:18px">أفندينا موتورز</div>
<div style="background:#fff;border-radius:0 0 14px 14px;padding:22px 20px;line-height:1.8;font-size:16px"><h1 style="font-size:20px;margin:0 0 10px">${esc(title)}</h1>${lines.map(l => `<p style="margin:0 0 10px">${esc(l)}</p>`).join("")}
${btn ? `<p style="margin:18px 0"><a href="${esc(href)}" style="display:inline-block;background:#E9B949;color:#3A2A05;font-weight:700;text-decoration:none;padding:12px 22px;border-radius:999px">${esc(btn)}</a></p><p style="font-size:13px;color:#666;direction:ltr;text-align:left;word-break:break-all">${esc(href)}</p>` : ""}
<p style="font-size:13px;color:#666;margin:18px 0 0">${esc(foot || "")}</p></div></div></body></html>`;
}

// the price-drop e-mails, called by tools/price_mail.py after a site update with store/drops.json. For every dropped car,
// every customer holding an alert on it gets one mail per new price (acct/sent/<car>/<price> remembers it). Reads every
// account, so it is for a job, not a page; the accounts are 15 today, and it stops at 2,000 reads a run.
export async function priceDrops(env, body) {
  if (!mailOn(env)) return { out: "mailoff", mailed: 0 };
  const drops = Array.isArray(body && body.drops) ? body.drops.filter(d => d && ID.test(String(d.id || ""))).slice(0, 200) : [];
  if (!drops.length) return { out: "ok", mailed: 0, drops: 0 };
  const want = new Map(drops.map(d => [d.id, d]));
  const all = []; let cursor;
  for (let i = 0; i < 3; i++) { const l = await env.ADMIN.list({ prefix: "acct/u/", limit: 1000, cursor }); all.push(...l.objects); if (!l.truncated) break; cursor = l.cursor; }
  let mailed = 0, skipped = 0;
  const money = (v, cur) => Number(v).toLocaleString("en-US") + " " + ({ EGP: "جنيه", USD: "دولار", SAR: "ريال" }[cur] || cur || "");
  for (const o of all.slice(0, 2000)) {
    const r = await env.ADMIN.get(o.key), u = r ? await r.json().catch(() => null) : null;
    if (!u || !u.email || !Array.isArray(u.alerts) || !u.alerts.length) continue;
    const mine = u.alerts.map(id => want.get(id)).filter(Boolean);
    for (const d of mine) {
      const p = d.eg || d.sa; if (!p) continue;
      const sk = "acct/sent/" + d.id + "/" + p[0] + "/" + (await sha(u.email)).slice(0, 16);
      if (await env.ADMIN.head(sk)) { skipped++; continue; }
      const href = SITE + "/car/" + d.id + "/", both = d.eg && d.sa;
      const lines = [(u.name ? u.name + "، " : "") + "سعر " + (d.title || "العربية") + " اللي طلبت نبلّغك عنها نزل.",
        ...(both ? ["في مصر: " + money(d.eg[0], d.eg[1]) + " بدل " + money(d.eg[2], d.eg[1]) + ".", "في السعودية: " + money(d.sa[0], "SAR") + " بدل " + money(d.sa[2], "SAR") + "."] : ["السعر دلوقتي " + money(p[0], p[1]) + " بدل " + money(p[2], p[1]) + "."]),
        "العربية واحدة، وأول واحد يحجز ياخدها."];
      const ok = await sendMail(env, u.email, "▼ سعر " + (d.title || "العربية") + " نزل — أفندينا موتورز",
        mailHtml("السعر نزل", lines, "شوف العربية", href, "وصلك الإيميل ده لأنك طلبت تنبيه السعر لهذه العربية من حسابك في afandinacars.com. تقدر تشيل التنبيه من صفحة حسابي."), lines.join("\n") + "\n" + href);
      if (ok) { mailed++; await env.ADMIN.put(sk, "1"); }
    }
  }
  return { out: "ok", mailed, skipped, drops: drops.length };
}

export async function account(req, env, path) {
  const m = req.method;
  if (m !== "GET") {
    // only the site's own pages may change anything
    if (req.headers.get("origin") !== SITE) return fail("origin", 403);
    if (!(req.headers.get("content-type") || "").startsWith("application/json")) return fail("json", 415);
  }
  let b = {};
  if (m !== "GET") {
    const t = await req.text();
    if (t.length > 20000) return fail("big", 413);
    try { b = t ? JSON.parse(t) : {}; } catch (e) { return fail("json"); }
    if (!b || typeof b !== "object" || Array.isArray(b)) return fail("json");
  }

  if (path === "/api/acct/register" && m === "POST") {
    const email = normEmail(b.email);
    if (!okEmail(email)) return fail("email");
    if (!okPassword(b.password)) return fail("password");
    if (await tooMany(env, "reg|" + ipOf(req), 8, 3600)) return fail("slow", 429);
    const k = await userKey(email);
    if (await load(env, k)) return fail("exists", 409);
    const u = { email, name: clean(b.name, 80), phone: clean(b.phone, 24), pw: await makePw(b.password), ver: 1, created: new Date().toISOString().slice(0, 10), favs: ids(b.favs, MAX_FAVS), alerts: [], notify: { offers: true, auction: true } };
    if (!await save(env, k, u, null)) return fail("exists", 409);
    return out({ ok: true, me: view(u) }, 200, await cookieFor(env, u));
  }

  if (path === "/api/acct/login" && m === "POST") {
    const email = normEmail(b.email);
    if (!okEmail(email) || typeof b.password !== "string" || b.password.length > 200) return fail("wrong", 401);
    // ten tries an hour for one address, forty for one connection: enough for a forgetful owner, useless for guessing
    if (await tooMany(env, "log|" + email, 10, 3600) || await tooMany(env, "logip|" + ipOf(req), 40, 3600)) return fail("slow", 429);
    const r = await load(env, await userKey(email));
    // the same work whether or not the address exists, so the answer's speed does not give that away
    const good = await checkPw(b.password, r && r.u.pw ? r.u.pw : { s: "AAAAAAAAAAAAAAAAAAAAAA", h: "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", i: ITER });
    if (!r || !r.u.pw || !good) return fail("wrong", 401);
    return out({ ok: true, me: view(r.u) }, 200, await cookieFor(env, r.u));
  }

  if (path === "/api/acct/mail" && m === "GET") return out({ on: mailOn(env) });

  if (path === "/api/acct/forgot" && m === "POST") {
    if (!mailOn(env)) return fail("mailoff", 503);
    const email = normEmail(b.email);
    if (!okEmail(email)) return fail("email");
    // three a day for one address, twenty an hour for one connection
    if (await tooMany(env, "fgt|" + email, 3, DAY) || await tooMany(env, "fgtip|" + ipOf(req), 20, 3600)) return fail("slow", 429);
    const k = await userKey(email), r = await load(env, k);
    // the answer is the same whether or not the address has an account; the mail goes only where one exists
    if (r) {
      const token = b64u(crypto.getRandomValues(new Uint8Array(24)));
      await env.ADMIN.put("acct/reset/" + await sha(token), JSON.stringify({ k, until: Date.now() + 3600e3 }), { httpMetadata: { contentType: "application/json" } });
      const href = SITE + "/reset/?t=" + token;
      const lines = ["حد طلب تغيير كلمة السر لحسابك في أفندينا موتورز (" + email + ").", "لو كنت إنت، دوس على الزر ده خلال ساعة:", r.u.pw ? "" : "حسابك ده معمول بجوجل من غير كلمة سر؛ الزر هيخلّيك تعمل واحدة، والدخول بجوجل هيفضل شغال."].filter(Boolean);
      await sendMail(env, email, "تغيير كلمة السر — أفندينا موتورز", mailHtml("تغيير كلمة السر", lines, "اعمل كلمة سر جديدة", href, "لو ما طلبتش ده، سيب الإيميل زي ما هو وكلمة السر هتفضل زي ما هي."),
        lines.join("\n") + "\n" + href + "\n\nلو ما طلبتش ده، سيب الإيميل زي ما هو.");
    }
    return out({ ok: true });
  }

  if (path === "/api/acct/reset" && m === "POST") {
    if (typeof b.token !== "string" || !/^[A-Za-z0-9_-]{20,64}$/.test(b.token)) return fail("link");
    if (!okPassword(b.password)) return fail("password");
    if (await tooMany(env, "rstip|" + ipOf(req), 30, 3600)) return fail("slow", 429);
    const rk = "acct/reset/" + await sha(b.token), o = await env.ADMIN.get(rk);
    let t = null; try { t = o ? JSON.parse(await o.text()) : null; } catch (e) { }
    if (!t || !(t.until > Date.now())) { if (o) await env.ADMIN.delete(rk); return fail("link"); }
    const r = await load(env, t.k);
    if (!r) { await env.ADMIN.delete(rk); return fail("link"); }
    const u = Object.assign({}, r.u, { pw: await makePw(b.password), ver: (r.u.ver || 1) + 1 });
    if (!await save(env, t.k, u, r.etag)) return fail("busy", 503);
    await env.ADMIN.delete(rk);
    return out({ ok: true, me: view(u) }, 200, await cookieFor(env, u));
  }

  if (path === "/api/acct/google" && m === "POST") {
    if (!env.GOOGLE_CLIENT_ID) return fail("off", 503);
    if (await tooMany(env, "goog|" + ipOf(req), 30, 3600)) return fail("slow", 429);
    const g = await googleEmail(b.credential, env.GOOGLE_CLIENT_ID);
    if (!g || !okEmail(g.email)) return fail("wrong", 401);
    const k = await userKey(g.email);
    for (let i = 0; i < 3; i++) {
      const r = await load(env, k);
      let u;
      if (!r) u = { email: g.email, name: g.name, phone: "", pw: null, g: g.sub, ver: 1, created: new Date().toISOString().slice(0, 10), favs: ids(b.favs, MAX_FAVS), alerts: [], notify: { offers: true, auction: true } };
      else if (r.u.g) u = r.u;
      else {
        // an account made with this address and a password, by someone who never proved the address was his: Google
        // has just proved whose it is, so the password goes and every session of that account ends
        u = Object.assign({}, r.u, { g: g.sub, pw: null, ver: (r.u.ver || 1) + 1, name: r.u.name || g.name });
      }
      if (u === (r && r.u) || await save(env, k, u, r ? r.etag : null)) return out({ ok: true, me: view(u) }, 200, await cookieFor(env, u));
    }
    return fail("busy", 503);
  }

  if (path === "/api/acct/logout" && m === "POST") return out({ ok: true }, 200, noCookies());

  const s = await session(req, env);
  if (path === "/api/acct/me" && m === "GET") return s ? out({ me: view(s.u) }) : out({ me: null }, 200, (req.headers.get("cookie") || "").includes("af_u=") ? noCookies() : []);
  if (!s) return fail("signin", 401);

  if (path === "/api/acct/data" && m === "PUT") {
    let cur = s;
    for (let i = 0; i < 4; i++) {
      const u = Object.assign({}, cur.u);
      if ("favs" in b) u.favs = ids(b.favs, MAX_FAVS);
      if ("alerts" in b) u.alerts = ids(b.alerts, MAX_ALERTS);
      if ("addFavs" in b) u.favs = ids([...(u.favs || []), ...ids(b.addFavs, MAX_FAVS)], MAX_FAVS);
      if ("addAlert" in b && typeof b.addAlert === "string" && ID.test(b.addAlert)) u.alerts = ids([...(u.alerts || []), b.addAlert], MAX_ALERTS);
      if ("dropAlert" in b) u.alerts = (u.alerts || []).filter(x => x !== b.dropAlert);
      if (b.notify && typeof b.notify === "object") u.notify = { offers: !!b.notify.offers, auction: !!b.notify.auction };
      if ("name" in b) u.name = clean(b.name, 80);
      if ("phone" in b) u.phone = clean(b.phone, 24);
      if (await save(env, cur.k, u, cur.etag)) return out({ ok: true, me: view(u) });
      const r = await load(env, cur.k);
      if (!r) return fail("signin", 401);
      cur = { k: cur.k, u: r.u, etag: r.etag };
    }
    return fail("busy", 503);
  }

  if (path === "/api/acct/password" && m === "POST") {
    if (!okPassword(b.password)) return fail("password");
    if (await tooMany(env, "pw|" + s.u.email, 10, 3600)) return fail("slow", 429);
    if (s.u.pw && !await checkPw(String(b.old || ""), s.u.pw)) return fail("wrong", 401);
    const u = Object.assign({}, s.u, { pw: await makePw(b.password), ver: (s.u.ver || 1) + 1 });
    if (!await save(env, s.k, u, s.etag)) return fail("busy", 503);
    return out({ ok: true, me: view(u) }, 200, await cookieFor(env, u));
  }

  if (path === "/api/acct/delete" && m === "POST") {
    if (s.u.pw && !await checkPw(String(b.password || ""), s.u.pw)) return fail("wrong", 401);
    await env.ADMIN.delete(s.k);
    return out({ ok: true }, 200, noCookies());
  }
  return fail("nothing", 404);
}
