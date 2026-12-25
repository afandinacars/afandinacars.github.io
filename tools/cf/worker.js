// afandina-photos: the door to the R2 photo store.
// A photo gets in by one of two ways, and nothing is ever deleted or overwritten:
//   /copy  reads a photo from the site's own GitHub repo and writes it under the same name;
//   /put   takes a photo sent by the site's sync, but only if the newest commit on the repo's main branch lists
//          that exact file (name, bytes and SHA-256) in store/up/. Only someone who can push to the repo can
//          write that list, so the door needs no password and can stay open.
const REPO = "afandinacars/afandinacars.github.io";
const NAME = /^[0-9a-f]{32}(-m|-s)?\.(jpg|webp)$/;
const TYPES = { jpg: "image/jpeg", webp: "image/webp" };
const CORS = { "access-control-allow-origin": "*", "access-control-allow-headers": "content-type", "access-control-allow-methods": "GET, POST, PUT, OPTIONS" };
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store", ...CORS } });

function looksRight(name, buf) {
  const b = new Uint8Array(buf, 0, Math.min(12, buf.byteLength));
  if (name.endsWith(".jpg")) return b[0] === 0xff && b[1] === 0xd8;
  return b.length >= 12 && b[0] === 0x52 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x46 && b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42 && b[11] === 0x50;
}

// the newest commit on main, straight from GitHub's git endpoint (no API limit, no CDN delay); remembered for 15 s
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

// the list of files that commit allows in, kept in 256 small files by the first two letters of the name:
// store/up/<xx>.txt, one line per file: "<name> <bytes> <sha256>"
const TICKETS = new Map();
async function ticket(sha, name) {
  const k = sha + name.slice(0, 2);
  let t = TICKETS.get(k);
  if (t === undefined) {
    const r = await fetch("https://raw.githubusercontent.com/" + REPO + "/" + sha + "/store/up/" + name.slice(0, 2) + ".txt");
    t = r.ok ? await r.text() : r.status === 404 ? "" : null;
    if (t === null) return null;
    if (TICKETS.size > 600) TICKETS.clear();
    TICKETS.set(k, t);
  }
  const m = t.match(new RegExp("^" + name.replace(".", "\\.") + " (\\d+) ([0-9a-f]{64})$", "m"));
  return m ? { size: Number(m[1]), sum: m[2] } : null;
}

// copy up to 8 photos from the repo (at one exact commit) into the store; ones already there are left alone.
// The free plan allows 10 ms of processor time per call, so a photo is streamed straight through, never held in memory.
async function copy(env, sha, src, list) {
  const want = (Array.isArray(list) ? list : [])
    .map(x => (Array.isArray(x) ? x : [x, 0]))
    .filter(x => typeof x[0] === "string" && NAME.test(x[0]))
    .slice(0, 8);
  const out = {};
  const one = async ([n, size]) => {
    const key = "assets/cars/" + n;
    try {
      const have = await env.PHOTOS.head(key);
      if (have && (!size || have.size === size)) { out[n] = "have"; return; }
      const url = src === "site"
        ? "https://afandinacars.com/assets/cars/" + n
        : "https://raw.githubusercontent.com/" + REPO + "/" + sha + "/assets/cars/" + n;
      const r = await fetch(url);
      if (!r.ok) { out[n] = "src" + r.status; return; }
      const meta = { httpMetadata: { contentType: TYPES[n.split(".").pop()], cacheControl: "public, max-age=31536000, immutable" } };
      const len = Number(r.headers.get("content-length")) || 0;
      if (len && r.body && !r.headers.get("content-encoding")) {
        if (size && len !== size) { r.body.cancel(); out[n] = "size" + len; return; }
        await env.PHOTOS.put(key, r.body, meta);
      } else {
        const buf = await r.arrayBuffer();
        if (!buf.byteLength || !looksRight(n, buf)) { out[n] = "notphoto"; return; }
        if (size && buf.byteLength !== size) { out[n] = "size" + buf.byteLength; return; }
        await env.PHOTOS.put(key, buf, meta);
      }
      out[n] = "ok";
    } catch (e) { out[n] = "err"; }
  };
  for (let i = 0; i < want.length; i += 4) await Promise.all(want.slice(i, i + 4).map(one));
  return out;
}

export default {
  // every few minutes: the last deploy lists the photos it could not get into the store in time; keep trying those
  async scheduled(ev, env) {
    let m = null;
    for (const u of ["https://afandinacars.com/photos-missing.json", "https://afandinacars.pages.dev/photos-missing.json"]) {
      try { const r = await fetch(u); if (r.ok) { m = await r.json(); break; } } catch (e) {}
    }
    if (!m || !/^[0-9a-f]{40}$/.test(m.sha || "") || !Array.isArray(m.missing) || !m.missing.length) return;
    const at = (Math.floor(Date.now() / 120000) * 8) % m.missing.length;
    await copy(env, m.sha, "raw", m.missing.concat(m.missing).slice(at, at + 8));
  },

  async fetch(req, env) {
    const u = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { headers: CORS });

    // what the store holds: [name, bytes] in pages of 400
    if (u.pathname === "/list") {
      const r = await env.PHOTOS.list({ prefix: "assets/cars/", cursor: u.searchParams.get("cursor") || undefined, limit: 400 });
      return json({ files: r.objects.map(o => [o.key.slice(12), o.size]), cursor: r.truncated ? r.cursor : null });
    }

    if (u.pathname === "/copy" && req.method === "POST") {
      let b;
      try { b = await req.json(); } catch (e) { return json({ error: "body" }, 400); }
      const sha = /^[0-9a-f]{40}$/.test(b.sha || "") ? b.sha : null;
      const src = b.src === "site" ? "site" : "raw";
      if (src === "raw" && !sha) return json({ error: "sha" }, 400);
      return json({ out: await copy(env, sha, src, b.names) });
    }

    // a new photo from the sync: PUT /put/<name>?sha=<the commit on main that lists it>
    if (u.pathname.startsWith("/put/") && req.method === "PUT") {
      const n = u.pathname.slice(5), sha = u.searchParams.get("sha") || "";
      const len = Number(req.headers.get("content-length")) || 0;
      if (!NAME.test(n) || !/^[0-9a-f]{40}$/.test(sha) || !len || len > 3000000) return json({ out: "bad" }, 400);
      if (sha !== await mainHead(sha)) return json({ out: "nothead" }, 409);
      const t = await ticket(sha, n);
      if (!t) return json({ out: "noticket" }, 403);
      const key = "assets/cars/" + n;
      const have = await env.PHOTOS.head(key);
      if (have) return json({ out: "have", size: have.size });
      if (t.size !== len) return json({ out: "size" }, 400);
      const buf = await req.arrayBuffer();
      if (buf.byteLength !== len || !looksRight(n, buf)) return json({ out: "notphoto" }, 400);
      try {
        await env.PHOTOS.put(key, buf, { httpMetadata: { contentType: TYPES[n.split(".").pop()], cacheControl: "public, max-age=31536000, immutable" }, sha256: t.sum });
      } catch (e) { return json({ out: "sum" }, 400); }
      return json({ out: "ok", size: len });
    }

    // which of these (up to 40) names the store holds: {name: bytes, or 0}
    if (u.pathname === "/has" && req.method === "POST") {
      let b;
      try { b = await req.json(); } catch (e) { return json({ error: "body" }, 400); }
      const names = (Array.isArray(b.names) ? b.names : []).filter(x => typeof x === "string" && NAME.test(x)).slice(0, 40);
      const out = {};
      for (let i = 0; i < names.length; i += 10) await Promise.all(names.slice(i, i + 10).map(async n => { const h = await env.PHOTOS.head("assets/cars/" + n); out[n] = h ? h.size : 0; }));
      return json({ out });
    }

    return json({ ok: true, service: "afandina-photos", v: 2 });
  },
};
