// Runs on Cloudflare's build machine before each deploy of the site (Pages build command: node cf/build.mjs).
// Job: every photo the site needs must be in the R2 photo store before the new pages go live.
// It asks the afandina-photos Worker what the store holds, and has it copy the missing ones from the site's
// GitHub repo at the exact commit the pages were built from. Whatever could not be copied in time is written to
// site/photos-missing.json; the Worker's timer keeps retrying those every few minutes. The deploy is never blocked.
import { readFileSync, writeFileSync } from "node:fs";

const W = "https://afandina-photos.mahmoudkotb199.workers.dev";
const BATCH = 8, LANES = 3, ROUNDS = 8, BUDGET_MS = 11 * 60 * 1000;
const t0 = Date.now();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const chunk = (a, n) => Array.from({ length: Math.ceil(a.length / n) }, (_, i) => a.slice(i * n, i * n + n));

async function call(path, body) {
  for (let i = 0; ; i++) {
    try {
      const r = await fetch(W + path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
      if (r.ok) return await r.json();
      throw new Error("HTTP " + r.status);
    } catch (e) {
      if (i >= 3) throw e;
      await sleep(1500 * (i + 1));
    }
  }
}

const [sha, ...lines] = readFileSync(new URL("./photos.txt", import.meta.url), "utf8").trim().split("\n");

// Every answer from the site carries this deploy's id in an X-V header. The site's offline worker compares it with
// the id of the page copy it kept, so it can tell "nothing new" from a headers-only request instead of
// downloading the page again. A failure here must never stop the deploy.
try {
  const ver = String(process.env.CF_PAGES_COMMIT_SHA || sha || "").slice(0, 12);
  if (/^[0-9a-f]{7,12}$/.test(ver)) {
    const hp = new URL("../site/_headers", import.meta.url);
    const h = readFileSync(hp, "utf8");
    if (!/^\s*X-V:/m.test(h)) {
      writeFileSync(hp, /^\/\*$/m.test(h) ? h.replace(/^\/\*$/m, "/*\n  X-V: " + ver) : "/*\n  X-V: " + ver + "\n\n" + h);
      console.log("site version header: " + ver);
    }
  }
} catch (e) {
  console.log("site version header: skipped (" + (e && e.message || e) + ")");
}
const want = new Map(lines.map(l => { const [n, s] = l.split(" "); return [n, Number(s)]; }));
let todo = [], note = "";
try {
  const have = new Map();
  let cursor = null;
  do {
    const r = await call("/list" + (cursor ? "?cursor=" + encodeURIComponent(cursor) : ""));
    for (const [n, s] of r.files) have.set(n, s);
    cursor = r.cursor;
  } while (cursor);
  todo = [...want].filter(([n, s]) => have.get(n) !== s);
  console.log(`photos: the site needs ${want.size}, the store has ${have.size}, to copy now ${todo.length}`);

  for (let round = 1; todo.length && round <= ROUNDS && Date.now() - t0 < BUDGET_MS; round++) {
    const failed = [], why = {};
    const batches = chunk(todo, BATCH);
    let next = 0;
    await Promise.all(Array.from({ length: Math.min(LANES, batches.length) }, async () => {
      while (next < batches.length && Date.now() - t0 < BUDGET_MS) {
        const b = batches[next++];
        let out = {};
        try { out = (await call("/copy", { sha, names: b })).out || {}; } catch (e) { out = {}; }
        for (const x of b) {
          const res = out[x[0]] || "noanswer";
          if (res !== "ok" && res !== "have") { failed.push(x); why[res] = (why[res] || 0) + 1; }
        }
      }
      while (next < batches.length) failed.push(...batches[next++]);
    }));
    console.log(`photos: round ${round}: copied ${todo.length - failed.length}, left ${failed.length}`, failed.length ? JSON.stringify(why) : "");
    todo = failed;
    if (todo.length && round < ROUNDS) await sleep(Math.min(20000 * round, 90000));
  }
} catch (e) {
  note = String(e && e.message || e);
  console.log("photos: could not reach the photo store: " + note);
}
if (todo.length) console.log(`photos: WARNING ${todo.length} photos are not in the store yet; the store's timer will keep trying`);
else console.log("photos: all in the store");
writeFileSync(new URL("../site/photos-missing.json", import.meta.url), JSON.stringify({ sha, missing: todo.slice(0, 4000), more: Math.max(0, todo.length - 4000), note }));
