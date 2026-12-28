// afandina-admin: the owner's dashboard, at afandinacars.com/admin/.
// It holds the purchase prices, so nothing here is ever served without a valid Cloudflare Access login:
//   GET /admin/                 the dashboard page (one gzipped file in the private bucket), only with an Access token
//   PUT /admin-seed/<file>      puts a new copy of the page in the bucket. It gets in only if the newest commit on the
//                               repo's main branch lists that exact file (name, bytes, SHA-256) in store/admin-seed.txt.
//                               Only someone who can push to the repo can write that line; the line is a checksum and
//                               says nothing about what is in the file. The file itself never touches the repo.
// The private bucket (afandina-admin) has no public address. This Worker never lists it and never deletes from it.
const REPO = "afandinacars/afandinacars.github.io";
const SEED = /^index\.html\.gz$/;
const MAX = 30 * 1024 * 1024;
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
  async fetch(req, env) {
    const u = new URL(req.url), path = u.pathname;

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

    if (path === "/admin") return Response.redirect(u.origin + "/admin/", 301);
    if (!path.startsWith("/admin/")) return txt("", 404);
    const email = await who(req, env);
    if (!email) return txt("الصفحة دي لصاحب المعرض فقط.", 403);
    if (req.method !== "GET" && req.method !== "HEAD") return txt("", 405);

    if (path === "/admin/") {
      const o = await env.ADMIN.get("page/index.html.gz");
      if (!o) return txt("لسه مفيش نسخة من الداشبورد هنا.", 404);
      return new Response(o.body, { encodeBody: "manual", headers: {
        "content-type": "text/html; charset=utf-8", "content-encoding": "gzip", "cache-control": "private, no-store",
        "x-robots-tag": "noindex, nofollow", "referrer-policy": "same-origin", "x-frame-options": "DENY",
        "x-admin-copy": (o.customMetadata && o.customMetadata.at) || "" } });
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
