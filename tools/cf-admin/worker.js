// afandina-admin: the owner's dashboard, at afandinacars.com/admin/.
// It holds the purchase prices, so nothing here is ever served without a valid Cloudflare Access login:
//   GET /admin/                 the dashboard page (one gzipped file in the private bucket), only with an Access token
//   PUT /admin-seed/<file>      puts a new copy of the page in the bucket. It gets in only if the newest commit on the
//                               repo's main branch lists that exact file (name, bytes, SHA-256) in store/admin-seed.txt.
//                               Only someone who can push to the repo can write that line; the line is a checksum and
//                               says nothing about what is in the file. The file itself never touches the repo.
//   PUT /admin/save             the owner's browser saves the page (gzipped). Refused if someone else saved since that
//                               tab loaded, or if the new page is under half the size of the one it replaces.
//                               The copy it replaces is kept as page/prev, and the first copy of each day in history/.
//   PUT /admin/photo/<id>       a new photo, written to the site's photo store as assets/cars/<id>.jpg
//   GET /admin/p/<id>[?m=1]     a photo from the photo store (the small copy with ?m=1)
//   GET|PUT /admin-job/page     the scheduled jobs (site update, exchange rates, Encar watch) read the page and save it
//   GET|PUT /admin-job/base     back, and read the page as it was on Claude (the form the site build understands).
//                               A job proves itself with a secret it just made: the SHA-256 of that secret must be
//                               listed, with a time under 90 minutes old, in store/admin-job.txt on main's newest commit.
//                               Only someone who can push to the repo can list it, and the line gives nothing away.
//   POST /admin/apify           the dashboard's Encar buttons: runs one of two allowed Apify Actors, reads a run or its
//                               results, with the owner's Apify token (a Worker secret, APIFY_TOKEN, set by the owner)
//   GET /admin/fetch?u=         one Encar photo, passed through (ci.encar.com only)
//   /api/acct/*                 customer accounts for the public site: see account.js
//   /api/ai/*                   the car adviser on the public site (reads a visitor's wish, keeps a number he leaves):
//                               see advisor.js
//   GET|DELETE /admin/leads     the numbers visitors left with the adviser, for the dashboard's customer requests
//   POST /admin-job/ai-test     one question to one named model, to compare models; returns what it understood
//   GET /admin-job/photos       (weekly cleanup, tools/admin_prune.py) what the photo store holds, 1000 a page
//   GET|PUT /admin-job/state    the cleanup's own notes: which photos it found unused, and since when
//   POST /admin-job/prune       deletes the photo files named in the body (at most 1000) from the photo store. The
//                               owner asked for this on 2026-12-29: photos of cars he deleted are removed for good.
//   GET /admin-job/rejected     the owner's saves that were refused because someone saved first; kept, never lost
// The private bucket (afandina-admin) has no public address. This Worker lists only its rejected/ folder and never
// deletes from it.
import SHIM from "./shim.txt";
import { account, priceDrops } from "./account.js";
import { advisor, leads, aiTest } from "./advisor.js";
const REPO = "afandinacars/afandinacars.github.io";
const SEED = /^index\.html\.gz$/;
const MAX = 30 * 1024 * 1024, PHOTO_MAX = 12 * 1024 * 1024;
const PAGE = "page/index.html.gz", SITE = "https://afandinacars.com";
// a write must come from the dashboard page itself: same site, and a header a plain form or link cannot send
const ours = req => req.headers.get("origin") === SITE && req.headers.get("x-admin") === "1";
// Apify: only what the dashboard's own buttons use, and a ceiling on what one run may cost
const ACTORS = new Set(["apify/cheerio-scraper", "silentflow/encar-scraper"]);
const APIFY = "https://api.apify.com/v2/";
async function apify(env, tool, input) {
  if (!env.APIFY_TOKEN) return json({ out: "notoken" }, 501);
  const auth = { authorization: "Bearer " + env.APIFY_TOKEN }, id = /^[A-Za-z0-9]{6,40}$/;
  const wait = Math.max(0, Math.min(45, Number(input.waitSecs) || 0));
  let r;
  if (tool === "call-actor") {
    if (!ACTORS.has(input.actor)) return json({ out: "actor" }, 400);
    const cap = Math.max(0.01, Math.min(2, Number(input.callOptions && input.callOptions.maxTotalChargeUsd) || 2));
    r = await fetch(APIFY + "acts/" + input.actor.replace("/", "~") + "/runs?waitForFinish=" + wait + "&maxTotalChargeUsd=" + cap,
      { method: "POST", headers: { ...auth, "content-type": "application/json" }, body: JSON.stringify(input.input || {}) });
  } else if (tool === "get-actor-run") {
    if (!id.test(input.runId || "")) return json({ out: "bad" }, 400);
    r = await fetch(APIFY + "actor-runs/" + input.runId + "?waitForFinish=" + wait, { headers: auth });
  } else if (tool === "get-dataset-items") {
    if (!id.test(input.datasetId || "")) return json({ out: "bad" }, 400);
    r = await fetch(APIFY + "datasets/" + input.datasetId + "/items?clean=true&offset=" + (Number(input.offset) || 0) + "&limit=" + Math.max(1, Math.min(50, Number(input.limit) || 10)), { headers: auth });
  } else return json({ out: "tool" }, 400);
  return new Response(r.body, { status: r.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}
async function save(env, req, by) {
  const len = Number(req.headers.get("content-length")) || 0;
  if (len < 100000 || len > MAX) return json({ out: "size" }, 400);
  const cur = await env.ADMIN.head(PAGE);
  if (!cur) return json({ out: "nopage" }, 409);
  if (req.headers.get("if-match") !== cur.etag) {
    // Someone else saved first (a scheduled job, or another tab). The owner's page is refused, but never thrown
    // away: it is kept beside the live one, so the work in it (cars just imported) can be merged back.
    if (by !== "job") { try { await env.ADMIN.put("rejected/" + new Date().toISOString().replace(/[:.]/g, "-") + ".html.gz", req.body, { customMetadata: { by, at: new Date().toISOString(), had: req.headers.get("if-match") || "", live: cur.etag } }); } catch (e) {} }
    return json({ out: "conflict" }, 409);
  }
  if (len < cur.size / 2) return json({ out: "shrunk" }, 400);
  const day = "history/" + new Date().toISOString().slice(0, 10) + ".html.gz";
  if (!(await env.ADMIN.head(day))) { const o = await env.ADMIN.get(PAGE); if (o) await env.ADMIN.put(day, o.body, { customMetadata: o.customMetadata }); }
  { const o = await env.ADMIN.get(PAGE); if (o) await env.ADMIN.put("page/prev.html.gz", o.body, { customMetadata: o.customMetadata }); }
  const put = await env.ADMIN.put(PAGE, req.body, { onlyIf: { etagMatches: cur.etag }, customMetadata: { by, at: new Date().toISOString() } });
  if (!put) return json({ out: "conflict" }, 409);
  return json({ out: "ok", etag: put.etag, size: len });
}
// a scheduled job's pass: see the note at the top
// customer accounts (written by account.js), the latest used first; never the password or anything made from it
async function customers(env, from) {
  const all = []; let cursor;
  for (let i = 0; i < 10; i++) { const l = await env.ADMIN.list({ prefix: "acct/u/", limit: 1000, cursor }); all.push(...l.objects); if (!l.truncated) break; cursor = l.cursor; }
  all.sort((a, b) => b.uploaded - a.uploaded);
  const S = (v, n) => String(v || "").slice(0, n), list = [];
  await Promise.all(all.slice(from, from + 40).map(async (o, i) => {
    const r = await env.ADMIN.get(o.key), c = r ? await r.json().catch(() => null) : null;
    if (c) list[i] = { key: o.key, email: S(c.email, 120), name: S(c.name, 80), phone: S(c.phone, 24), created: S(c.created, 10), seen: o.uploaded, by: c.g ? "google" : "password",
      favs: (c.favs || []).slice(0, 60), alerts: (c.alerts || []).length, offers: !!(c.notify && c.notify.offers) };
  }));
  return { total: all.length, next: from + 40 < all.length ? from + 40 : null, list: list.filter(Boolean) };
}
async function job(req) {
  const n = req.headers.get("x-job") || "";
  if (!/^[0-9a-f]{64}$/.test(n)) return "form";
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(n));
  const h = Array.from(new Uint8Array(d), b => b.toString(16).padStart(2, "0")).join("");
  // main's newest commit by its id when GitHub answers; if it will not (it limits how often it is asked), the
  // branch's own copy of the file, which GitHub's file server may serve up to five minutes late
  const sha = await mainHead("");
  const r = await fetch("https://raw.githubusercontent.com/" + REPO + "/" + (sha || "main") + "/store/admin-job.txt");
  if (!r.ok) return "file" + r.status;
  const m = (await r.text()).match(new RegExp("^" + h + " (\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\dZ)$", "m"));
  if (!m) return "line";
  const age = Date.now() - Date.parse(m[1]);
  return age > -300000 && age < 5400000 ? "" : "age";
}
function kind(buf) {
  const b = new Uint8Array(buf, 0, Math.min(12, buf.byteLength));
  if (b[0] === 0xff && b[1] === 0xd8) return "image/jpeg";
  if (b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47) return "image/png";
  if (b.length >= 12 && b[0] === 0x52 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x46 && b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42 && b[11] === 0x50) return "image/webp";
  return "";
}
const txt = (s, status = 200) => new Response(s, { status, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex, nofollow" } });
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store", "x-robots-tag": "noindex, nofollow" } });

// the newest commit on main, straight from GitHub's git endpoint; remembered for a few seconds
const HEAD = { sha: "", at: 0 };
async function mainHead(expect) {
  const age = Date.now() - HEAD.at;
  if (HEAD.sha && (HEAD.sha === expect ? age < 15000 : age < 2000)) return HEAD.sha;
  const r = await fetch("https://github.com/" + REPO + ".git/info/refs?service=git-upload-pack", { headers: { "user-agent": "git/2.43.0" } });
  if (!r.ok) return "";
  const m = (await r.text()).match(/([0-9a-f]{40}) refs\/heads\/main\n/);
  if (!m) return "";
  HEAD.sha = m[1]; HEAD.at = Date.now();
  return m[1];
}
async function ticket(sha, name) {
  const r = await fetch("https://raw.githubusercontent.com/" + REPO + "/" + sha + "/store/admin-seed.txt");
  if (!r.ok) return null;
  const m = (await r.text()).match(new RegExp("^" + name.replace(/\./g, "\\.") + " (\\d+) ([0-9a-f]{64})$", "m"));
  return m ? { size: Number(m[1]), sum: m[2] } : null;
}

// Cloudflare Access puts a signed token on every request it lets through. Check it here too, so the page stays
// closed even if a route or an Access rule is ever changed by mistake.
const KEYS = { at: 0, list: null };
const b64 = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
async function who(req, env) {
  const team = env.ACCESS_TEAM, aud = env.ACCESS_AUD;
  if (!team || !aud) return null;
  const tok = req.headers.get("cf-access-jwt-assertion");
  if (!tok) return null;
  const p = tok.split(".");
  if (p.length !== 3) return null;
  let head, body;
  try { head = JSON.parse(new TextDecoder().decode(b64(p[0]))); body = JSON.parse(new TextDecoder().decode(b64(p[1]))); } catch (e) { return null; }
  const now = Date.now() / 1000;
  if (head.alg !== "RS256" || !(body.exp > now) || (body.nbf && body.nbf > now + 60)) return null;
  if (body.iss !== "https://" + team || !(Array.isArray(body.aud) ? body.aud : [body.aud]).includes(aud)) return null;
  if (!KEYS.list || Date.now() - KEYS.at > 3600000) {
    const r = await fetch("https://" + team + "/cdn-cgi/access/certs");
    if (!r.ok) return null;
    KEYS.list = (await r.json()).keys || []; KEYS.at = Date.now();
  }
  const jwk = KEYS.list.find(k => k.kid === head.kid);
  if (!jwk) { KEYS.at = 0; return null; }
  try {
    const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
    const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64(p[2]), new TextEncoder().encode(p[0] + "." + p[1]));
    return ok ? (body.email || "ok") : null;
  } catch (e) { return null; }
}

export default {
  async fetch(req, env, ctx) {
    const u = new URL(req.url), path = u.pathname;

    // customer accounts (account.js): public, nothing to do with the dashboard's login below
    if (path.startsWith("/api/acct/")) {
      try { return await account(req, env, path); }
      catch (e) { return json({ error: "server" }, 500); }
    }

    // the car adviser (advisor.js): public too
    if (path.startsWith("/api/ai/")) {
      try { return await advisor(req, env, path, ctx); }
      catch (e) { return json({ error: "server" }, 500); }
    }
    // how many customer accounts there are, for a job with a pass: counts and days only, never who they are.
    // DELETE removes the accounts left by our own tests (zz-test-...@afandinacars.com), and can remove no other.
    if (path === "/admin-job/accounts") {
      if (await job(req)) return txt("", 403);
      if (req.method !== "GET" && req.method !== "DELETE") return txt("", 405);
      const c = await customers(env, 0), test = x => /^zz-test-[^@]*@afandinacars\.com$/.test(x.email);
      if (req.method === "DELETE") { const k = c.list.filter(test).map(x => x.key); if (k.length) await env.ADMIN.delete(k); return json({ deleted: k.length }); }
      return json({ total: c.total, rows: c.list.map(x => ({ created: x.created, seen: x.seen, by: x.by, test: test(x), favs: x.favs.length })) });
    }
    // the price-drop e-mails (tools/price_mail.py after a site update)
    if (path === "/admin-job/drops") {
      if (await job(req)) return txt("", 403);
      if (req.method !== "POST") return txt("", 405);
      try { return json(await priceDrops(env, await req.json())); }
      catch (e) { return json({ out: "error", why: String(e && e.message || e).slice(0, 200) }, 500); }
    }
    if (path === "/admin-job/ai-test") {
      const no = await job(req);
      if (no) return json({ out: "nopass", why: no }, 403);
      if (req.method !== "POST") return txt("", 405);
      try { return await aiTest(req, env); }
      catch (e) { return json({ out: "error", why: String(e && e.message || e).slice(0, 200) }, 500); }
    }

    if (path.startsWith("/admin-seed/")) {
      if (req.method !== "PUT") return txt("", 405);
      const n = path.slice(12), sha = u.searchParams.get("sha") || "";
      const len = Number(req.headers.get("content-length")) || 0;
      if (!SEED.test(n) || !/^[0-9a-f]{40}$/.test(sha) || !len || len > MAX) return json({ out: "bad" }, 400);
      if (sha !== await mainHead(sha)) return json({ out: "nothead" }, 409);
      const t = await ticket(sha, n);
      if (!t) return json({ out: "noticket" }, 403);
      if (t.size !== len) return json({ out: "size" }, 400);
      // R2 checks the SHA-256 itself and refuses the file if it does not match the line in the repo
      try { await env.ADMIN.put("page/" + n, req.body, { sha256: t.sum, customMetadata: { commit: sha, at: new Date().toISOString() } }); }
      catch (e) { return json({ out: "sum" }, 400); }
      return json({ out: "ok", size: len });
    }

    if (path === "/admin-job/page" || path === "/admin-job/base") {
      const no = await job(req);
      if (no) return json({ out: "nopass", why: no }, 403);
      const key = path.endsWith("base") ? "page/base.html.gz" : PAGE;
      if (req.method === "GET") {
        const o = await env.ADMIN.get(key);
        if (!o) return json({ out: "none" }, 404);
        return new Response(o.body, { headers: { "content-type": "application/gzip", "cache-control": "no-store", "x-etag": o.etag, "x-saved": (o.customMetadata && o.customMetadata.at) || "" } });
      }
      if (req.method !== "PUT") return txt("", 405);
      if (key === PAGE && (await env.ADMIN.head(PAGE))) return save(env, req, "job");
      const len = Number(req.headers.get("content-length")) || 0;
      if (len < 100000 || len > MAX) return json({ out: "size" }, 400);
      const put = await env.ADMIN.put(key, req.body, { customMetadata: { by: "job", at: new Date().toISOString() } });
      return json({ out: "ok", etag: put.etag, size: len });
    }

    if (path === "/admin-job/rejected") {
      // the owner's saves that lost a race (see save): listed, or one fetched, so a job can merge them back
      const no = await job(req);
      if (no) return json({ out: "nopass", why: no }, 403);
      if (req.method !== "GET") return txt("", 405);
      const k = u.searchParams.get("key") || "";
      if (!k) { const r = await env.ADMIN.list({ prefix: "rejected/", limit: 200 }); return json({ files: r.objects.map(o => [o.key, o.size]) }); }
      if (!/^rejected\/[0-9TZ-]+\.html\.gz$/.test(k)) return json({ out: "bad" }, 400);
      const o = await env.ADMIN.get(k);
      if (!o) return json({ out: "none" }, 404);
      return new Response(o.body, { headers: { "content-type": "application/gzip", "cache-control": "no-store", "x-saved": (o.customMetadata && o.customMetadata.at) || "" }, encodeBody: "manual" });
    }
    if (path === "/admin-job/photos" || path === "/admin-job/state" || path === "/admin-job/prune") {
      const no = await job(req);
      if (no) return json({ out: "nopass", why: no }, 403);
      if (path.endsWith("photos")) {
        if (req.method !== "GET") return txt("", 405);
        const r = await env.PHOTOS.list({ prefix: "assets/cars/", cursor: u.searchParams.get("cursor") || undefined, limit: 1000 });
        return json({ files: r.objects.map(o => [o.key.slice(12), o.size, Math.floor(o.uploaded.getTime() / 1000), o.etag]), cursor: r.truncated ? r.cursor : null });
      }
      if (path.endsWith("state")) {
        if (req.method === "GET") {
          const o = await env.ADMIN.get("state/prune.json");
          return o ? new Response(o.body, { headers: { "content-type": "application/json", "cache-control": "no-store" } }) : json({});
        }
        if (req.method !== "PUT") return txt("", 405);
        const len = Number(req.headers.get("content-length")) || 0;
        if (!len || len > 8000000) return json({ out: "size" }, 400);
        await env.ADMIN.put("state/prune.json", req.body, { customMetadata: { at: new Date().toISOString() } });
        return json({ out: "ok" });
      }
      if (req.method !== "POST") return txt("", 405);
      let names;
      try { names = (await req.json()).names; } catch (e) { names = null; }
      if (!Array.isArray(names) || !names.length || names.length > 1000 || !names.every(n => typeof n === "string" && /^[0-9a-f]{32}(?:-m|-s)?\.(?:jpg|webp)$/.test(n))) return json({ out: "bad" }, 400);
      await env.PHOTOS.delete(names.map(n => "assets/cars/" + n));
      return json({ out: "ok", deleted: names.length });
    }

    if (path === "/admin") return Response.redirect(u.origin + "/admin/", 301);
    if (!path.startsWith("/admin/")) return txt("", 404);
    const email = await who(req, env);
    if (!email) return txt("الصفحة دي لصاحب المعرض فقط.", 403);

    if (path === "/admin/save") {
      if (req.method !== "PUT") return txt("", 405);
      if (!ours(req)) return json({ out: "notours" }, 403);
      return save(env, req, email);
    }
    let m = path.match(/^\/admin\/photo\/([0-9a-f]{32})$/);
    if (m) {
      if (req.method !== "PUT") return txt("", 405);
      if (!ours(req)) return json({ out: "notours" }, 403);
      const len = Number(req.headers.get("content-length")) || 0;
      if (!len || len > PHOTO_MAX) return json({ out: "size" }, 400);
      const buf = await req.arrayBuffer(), type = kind(buf);
      if (buf.byteLength !== len || !type) return json({ out: "notphoto" }, 400);
      const key = "assets/cars/" + m[1] + ".jpg";
      if (await env.PHOTOS.head(key)) return json({ out: "have" }, 409);
      await env.PHOTOS.put(key, buf, { httpMetadata: { contentType: type, cacheControl: "public, max-age=31536000, immutable" }, customMetadata: { by: email } });
      return json({ out: "ok", id: m[1], size: len });
    }
    if (path === "/admin/apify") {
      if (req.method !== "POST") return txt("", 405);
      if (!ours(req)) return json({ out: "notours" }, 403);
      let q; try { q = await req.json(); } catch (e) { return json({ out: "bad" }, 400); }
      return apify(env, String(q && q.tool || ""), (q && q.input) || {});
    }
    if (path === "/admin/leads") {
      if (req.method !== "GET" && req.method !== "DELETE") return txt("", 405);
      if (req.method === "DELETE" && !ours(req)) return json({ out: "notours" }, 403);
      return leads(req, env, u);
    }
    if (req.method !== "GET" && req.method !== "HEAD") return txt("", 405);
    // the registered customers, for the dashboard (the owner is signed in here): 40 at a time, the latest first
    if (path === "/admin/customers") {
      const c = await customers(env, Math.max(0, parseInt(u.searchParams.get("from"), 10) || 0));
      return json({ total: c.total, next: c.next, list: c.list.map(({ key, ...x }) => x) });
    }

    if (path === "/admin/fetch") {
      let t; try { t = new URL(u.searchParams.get("u") || ""); } catch (e) { return txt("", 400); }
      if (t.protocol !== "https:" || t.hostname !== "ci.encar.com") return txt("", 400);
      const r = await fetch(t.href, { headers: { "user-agent": "Mozilla/5.0", referer: "https://fem.encar.com/" } });
      if (!r.ok || !/^image\//.test(r.headers.get("content-type") || "")) return txt("", 502);
      return new Response(r.body, { headers: { "content-type": r.headers.get("content-type"), "cache-control": "private, max-age=3600" } });
    }
    m = path.match(/^\/admin\/p\/([0-9a-f]{32})$/);
    if (m) {
      for (const k of (u.searchParams.has("m") ? ["-m.webp", ".webp", ".jpg"] : [".webp", ".jpg"])) {
        const o = await env.PHOTOS.get("assets/cars/" + m[1] + k);
        if (o) return new Response(o.body, { headers: { "content-type": (o.httpMetadata && o.httpMetadata.contentType) || (k.endsWith("webp") ? "image/webp" : "image/jpeg"), "cache-control": "private, max-age=86400" } });
      }
      return txt("", 404);
    }
    if (path === "/admin/shim.js") return new Response(SHIM, { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "no-cache" } });
    if (path === "/admin/version") { const h = await env.ADMIN.head(PAGE); return json({ etag: h ? h.etag : null, size: h ? h.size : 0, at: (h && h.customMetadata && h.customMetadata.at) || "" }); }

    if (path === "/admin/") {
      const o = await env.ADMIN.get(PAGE);
      if (!o) return txt("لسه مفيش نسخة من الداشبورد هنا.", 404);
      return new Response(o.body, { encodeBody: "manual", headers: {
        "content-type": "text/html; charset=utf-8", "content-encoding": "gzip", "cache-control": "private, no-store",
        "x-robots-tag": "noindex, nofollow", "referrer-policy": "same-origin", "x-frame-options": "DENY",
        "x-admin-copy": (o.customMetadata && o.customMetadata.at) || "", "x-etag": o.etag } });
    }
    if (path === "/admin/whoami") return json({ email });
    if (path === "/admin/have.json") {
      const r = await fetch("https://afandinacars.com/assets/cars/have.json");
      return new Response(r.body, { status: r.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    }
    if (path.startsWith("/admin/cv/")) return json({});
    return txt("", 404);
  }
};
