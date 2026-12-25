// afandina-photos: keeps the R2 photo store in step with the photos in the site's GitHub repo.
// It can only read a photo from the site's own repo and write it under the same name, and it never deletes,
// so it is safe to leave open: nobody can put anything into the store that is not already one of the site's photos.
const REPO = "afandinacars/afandinacars.github.io";
const NAME = /^[0-9a-f]{32}(-m|-s)?\.(jpg|webp)$/;
const TYPES = { jpg: "image/jpeg", webp: "image/webp" };
const CORS = { "access-control-allow-origin": "*", "access-control-allow-headers": "content-type" };
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store", ...CORS } });

function looksRight(name, buf) {
  const b = new Uint8Array(buf, 0, Math.min(12, buf.byteLength));
  if (name.endsWith(".jpg")) return b[0] === 0xff && b[1] === 0xd8;
  return b.length >= 12 && b[0] === 0x52 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x46 && b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42 && b[11] === 0x50;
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

    return json({ ok: true, service: "afandina-photos" });
  },
};
