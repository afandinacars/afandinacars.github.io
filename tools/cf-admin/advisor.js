// The car adviser's service (owner asked for it on 2027-01-01): a visitor writes what he needs and what he can spend,
// and the site's /advisor/ page shows him the cars that fit.
//
// What happens here is small on purpose. The model only turns the visitor's sentence into a short list of wishes
// (country, budget, body, seats, fuel, makes ...). Every value it gives is checked against a fixed list or a range
// before it leaves this file, and none of its own words are ever shown to anyone. The cars, their prices and the
// reasons come from the site's own list, in the visitor's browser: the model cannot invent a car or a price.
//
//   POST /api/ai/ask    {q, prev?, mk?}  -> {ok, crit, by: "ai" | "off", fx}
//        "off" = the day's free allowance is used up, this visitor asked too often, or the model did not answer:
//        the page then reads the sentence itself by its key words. Nobody is turned away.
//   POST /api/ai/lead   {phone, name?, mk, q, crit, picks} -> {ok}   only when the visitor chose to leave his number;
//        kept in the private bucket (leads/inbox.json) for the owner's dashboard, which lists and clears them.
//
// The model runs on Cloudflare's own Workers AI (the AI binding): no key, and on the free plan a call beyond the
// day's allowance simply fails, it never costs money. AI_MODELS (wrangler.jsonc) names the models to try, in order;
// moving to another provider later means replacing run() below and nothing else.
// The pound/dollar rate (a visitor in Egypt thinks in pounds, the site's Egypt prices are in dollars) is read once a
// day from open.er-api.com and only used to read the budget; it is never used to show a car's price.
const SITE = "https://afandinacars.com";
// DAY_ALL: a question costs about 45 of the 10,000 free units a day with the first model below, so about 220 fit
const MAXQ = 600, DAY_IP = 20, DAY_ALL = 210, LEAD_IP = 4, LEAD_ALL = 300, INBOX = "leads/inbox.json", KEEP = 300;
// chosen on 2027-01-01 from six models, on 16 requests in Egyptian and Saudi Arabic and English (50 of 51 wishes
// read right, 1.4 s). Models that "think" first (gemma-4, glm-4.7) are too slow and too dear for this.
const DEFAULT_MODELS = "@cf/meta/llama-3.3-70b-instruct-fp8-fast,@cf/mistralai/mistral-small-3.1-24b-instruct";

const BODY = ["suv", "sedan", "van", "pickup"], FUEL = ["petrol", "hybrid", "ev", "diesel"], CUR = ["EGP", "USD", "SAR"];
const USE = ["family", "economy", "luxury", "performance", "offroad", "city", "business", "comfort"];
const WANT = ["sunroof", "pano", "cam360", "hud", "acc", "leather", "cool_seats", "heat_seats", "power_trunk", "massage", "rear_screens",
  "premium_audio", "wireless_charger", "awd", "park_assist", "blind_spot", "air_suspension", "soft_close"];
const COLOR = ["white", "black", "gray", "silver", "blue", "red", "green", "brown", "beige", "gold", "orange", "yellow"];
const SORT = ["cheapest", "newest", "lowest_km", "best_value"];

const PROMPT = `You turn one message from a car-showroom customer (Egyptian or Saudi Arabic, sometimes English) into ONLY a JSON object of what he wants. No other text, no explanation.
Input JSON: {"market_selected":"eg"|"sa"|null,"previous":object|null,"message":string}
If previous is given, the message usually edits it: start from previous, apply the change, return the whole object ("أي ماركة"/"مش فارقة" clears a field). If the message is a complete request of its own (a kind of car or a make together with a budget or a use, and no word like خليها/كمان/بس), ignore previous.
Keys, always all of them (null or [] when he did not say):
mk: "eg" (مصر, جنيه) | "sa" (السعودية, ريال) | null
budget_max, budget_min: plain numbers in the currency he used. مليون ونص=1500000, ٢ مليون=2000000, مليون و٨٠٠ ألف=1800000, 200 ألف=200000, 30k=30000. budget_min only when he gives a range.
cur: "EGP" (جنيه) | "USD" (دولار, $) | "SAR" (ريال) | null
body: any of "suv" (جيب, كروس, SUV), "sedan" (سيدان, صالون), "van" (فان, ميني فان), "pickup". Only a kind he named: a family or a number of seats names no kind.
seats: the least number of seats he asked for (7 راكب -> 7, 9 راكب -> 9), else null. The size of his family alone is not seats.
fuel: any of "petrol" (بنزين), "hybrid" (هايبرد, هجين), "ev" (كهربا), "diesel" (ديزل, سولار)
brands, models: what he wants, in English ("Mercedes-Benz", "Kia"; "Sorento", "Carnival", "E-Class", "5 Series")
avoid: makes he refuses (ما ابي X, مش عايز X, بدون X, غير X), in English. A refused make is never in brands.
year_min, year_max: "2023 أو أحدث / وفوق" -> year_min 2023. "موديل 2024" -> both 2024.
km_max: "ممشى أقل من 50 ألف" -> 50000. زيرو -> 0.
use: any of "family" (عيلة, أولاد), "economy" (موفرة, اقتصادية), "luxury" (فخمة, فل كامل), "performance" (قوية, سريعة), "offroad", "city" (مشاوير يومية, زحمة), "business", "comfort" (مريحة, سفر)
want: any of "sunroof" (فتحة سقف), "pano" (بانوراما), "cam360", "hud", "acc" (مثبت سرعة تكيفي), "leather" (جلد), "cool_seats" (تبريد كراسي, مقاعد مبردة), "heat_seats", "power_trunk" (شنطة كهربا), "massage", "rear_screens", "premium_audio", "wireless_charger", "awd" (دفع رباعي, 4x4), "park_assist", "blind_spot", "air_suspension", "soft_close"
color: any of "white", "black", "gray", "silver", "blue", "red", "green", "brown", "beige", "gold", "orange", "yellow"
sort: "cheapest" (أرخص حاجة) | "newest" (أحدث) | "lowest_km" (أقل ممشى) | "best_value" (أحسن سعر) | null, only if he asked
Example input: {"market_selected":"eg","previous":null,"message":"عايز سيدان مرسيدس او بي ام مش عايز كيا، موديل 2022 وفوق، لحد 3 مليون جنيه ولونها اسود"}
Example output: {"mk":"eg","budget_max":3000000,"budget_min":null,"cur":"EGP","body":["sedan"],"seats":null,"fuel":[],"brands":["Mercedes-Benz","BMW"],"models":[],"avoid":["Kia"],"year_min":2022,"year_max":null,"km_max":null,"use":[],"want":[],"color":["black"],"sort":null}`;

const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
const fail = (why, s = 400) => json({ error: why }, s);
const ipOf = req => req.headers.get("cf-connecting-ip") || "?";
const today = () => new Date().toISOString().slice(0, 10);
async function sha(t) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join("");
}
// one counter a day per thing; returns how many times it has been counted today, this time included.
// The thing is kept as a hash (a visitor's address is never written down), and once a counter is past its ceiling
// nothing more is written: the answer is "too many" either way.
async function count(env, what, cap) {
  const k = "ai/rl/" + today() + "/" + (await sha(what)).slice(0, 24);
  let n = 0;
  const o = await env.ADMIN.get(k);
  if (o) n = Number(await o.text()) || 0;
  if (n > cap) return n;
  n++;
  await env.ADMIN.put(k, String(n)).catch(() => null);
  return n;
}
// the same counter in two steps, for the one path where a visitor is waiting: the number is read (several at once),
// and the new number is written after the answer has left
async function peek(env, what) {
  const k = "ai/rl/" + today() + "/" + (await sha(what)).slice(0, 24);
  const o = await env.ADMIN.get(k).catch(() => null);
  return { k, n: o ? Number(await o.text()) || 0 : 0 };
}
const bump = (env, c) => env.ADMIN.put(c.k, String(c.n + 1));
// the counters of earlier days are cleared by the first question of a new day
async function sweep(env) {
  const keep = "ai/rl/" + today() + "/";
  for (let i = 0; i < 3; i++) {
    const l = await env.ADMIN.list({ prefix: "ai/rl/", limit: 1000 });
    const old = l.objects.map(o => o.key).filter(k => !k.startsWith(keep));
    if (!old.length) return;
    await env.ADMIN.delete(old);
    if (!l.truncated) return;
  }
}

// ---- every value the model gives is checked here; anything else is dropped ----
const num = (v, lo, hi) => (typeof v === "number" && isFinite(v) && v >= lo && v <= hi ? Math.round(v) : null);
const pick = (v, list, max) => [...new Set((Array.isArray(v) ? v : typeof v === "string" ? [v] : []).map(x => String(x).toLowerCase().trim()).filter(x => list.includes(x)))].slice(0, max);
const names = (v, max) => [...new Set((Array.isArray(v) ? v : typeof v === "string" ? [v] : []).filter(x => typeof x === "string")
  .map(x => x.replace(/[^\p{L}\p{N} .\-]/gu, "").replace(/\s+/g, " ").trim().slice(0, 30)).filter(x => x.length > 1))].slice(0, max);
export function clean(o) {
  if (!o || typeof o !== "object" || Array.isArray(o)) return null;
  const c = {
    mk: o.mk === "eg" || o.mk === "sa" ? o.mk : null,
    budget_max: num(o.budget_max, 1000, 1e9), budget_min: num(o.budget_min, 1000, 1e9),
    cur: CUR.includes(String(o.cur || "").toUpperCase()) ? String(o.cur).toUpperCase() : null,
    body: pick(o.body, BODY, 4), seats: num(o.seats, 2, 9), fuel: pick(o.fuel, FUEL, 4),
    brands: names(o.brands, 6), models: names(o.models, 6), avoid: names(o.avoid, 6),
    year_min: num(o.year_min, 2000, 2035), year_max: num(o.year_max, 2000, 2035), km_max: num(o.km_max, 0, 500000),
    use: pick(o.use, USE, 5), want: pick(o.want, WANT, 10), color: pick(o.color, COLOR, 4),
    sort: SORT.includes(o.sort) ? o.sort : null
  };
  if (c.budget_min !== null && c.budget_max !== null && c.budget_min > c.budget_max) { const t = c.budget_min; c.budget_min = c.budget_max; c.budget_max = t; }
  if (c.year_min !== null && c.year_max !== null && c.year_min > c.year_max) { const t = c.year_min; c.year_min = c.year_max; c.year_max = t; }
  return c;
}
// did the model read anything at all out of the sentence?
const said = c => c.mk || c.budget_max !== null || c.budget_min !== null || c.seats !== null || c.year_min !== null || c.year_max !== null || c.km_max !== null || c.sort
  || c.body.length || c.fuel.length || c.brands.length || c.models.length || c.avoid.length || c.use.length || c.want.length || c.color.length;
function firstObject(text) {
  if (text && typeof text === "object") return text;
  const s = String(text || ""), a = s.indexOf("{");
  if (a < 0) return null;
  // the outermost {...}: models sometimes wrap it in a code fence or add a word after it
  let depth = 0, str = false, esc = false;
  for (let i = a; i < s.length; i++) {
    const ch = s[i];
    if (str) { if (esc) esc = false; else if (ch === "\\") esc = true; else if (ch === '"') str = false; continue; }
    if (ch === '"') str = true; else if (ch === "{") depth++; else if (ch === "}" && --depth === 0) { try { return JSON.parse(s.slice(a, i + 1)); } catch (e) { return null; } }
  }
  return null;
}
const modelsOf = env => String(env.AI_MODELS || DEFAULT_MODELS).split(",").map(x => x.trim()).filter(x => /^@(cf|hf)\/[A-Za-z0-9._\/-]{3,80}$/.test(x)).slice(0, 3);
const FAMILY = /عيل|عائل|عيال|[اأ]ولاد|[اأ]طفال|[اأ]سر[هة]|family|kids|children/i;
const BODY_WORD = /suv|جيب|جيمس|كروس|اس يو في|دفع رباعي|4x4|عالي|مرتفع|سيدان|صالون|sedan|saloon|فان|van|باص|بيك ?[اأ]ب|pick ?up|و[اأ]?نيت|دبل ?كابين|truck|هاتشباك|hatch|كوبيه|coupe/i;
// the one place that talks to a model: returns {crit, raw, model} or null
async function run(env, q, prev, mk, only) {
  if (!env.AI) return null;
  const user = JSON.stringify({ market_selected: mk, previous: prev, message: q });
  for (const model of only ? [only] : modelsOf(env)) {
    try {
      const r = await env.AI.run(model, { messages: [{ role: "system", content: PROMPT }, { role: "user", content: user }], max_tokens: 500, temperature: 0.1 });
      const use = r && r.usage ? { in: r.usage.prompt_tokens, out: r.usage.completion_tokens } : null;
      const raw = typeof r === "string" ? r : (r && (r.response ?? (r.result && r.result.response) ?? (r.choices && r.choices[0] && r.choices[0].message && r.choices[0].message.content) ?? r.output_text)) ?? r;
      const crit = clean(firstObject(raw));
      // "four-wheel drive" said outright is a feature he wants, even when the model files it under rough roads only
      if (crit && /رباعي|4x4|4wd|\bawd\b/i.test(q) && !crit.want.includes("awd") && !/مش عايز|ما ابي|بدون|من غير/.test(q)) crit.want.push("awd");
      // a kind of body counts only when he named one. "A family car" names none, and the model likes to answer it
      // with van and SUV, which would hide every large saloon from a family that never asked for that
      if (crit && crit.body.length && (crit.body.length >= 3 || (FAMILY.test(q) && !BODY_WORD.test(q)))) crit.body = prev && prev.body.length && prev.body.length < 3 ? prev.body : [];
      if (crit && (prev || said(crit))) return { crit, raw: typeof raw === "string" ? raw.slice(0, 1500) : raw, model, use };
      if (only) return { crit: null, raw: typeof raw === "string" ? raw.slice(0, 1500) : raw, model, use };
    } catch (e) { if (only) return { crit: null, raw: "ERR " + String(e && e.message || e).slice(0, 300), model }; }
  }
  return null;
}
// pounds per dollar, read at most once a day
async function rate(env) {
  const o = await env.ADMIN.get("ai/fx.json");
  let f = null;
  if (o) { try { f = JSON.parse(await o.text()); } catch (e) { f = null; } }
  if (f && f.day === today()) return f.egp ? { egp: f.egp, day: f.src } : null;
  let egp = null, src = "";
  try {
    const r = await fetch("https://open.er-api.com/v6/latest/USD");
    const j = r.ok ? await r.json() : null;
    if (j && j.result === "success" && j.rates && typeof j.rates.EGP === "number" && j.rates.EGP > 10 && j.rates.EGP < 1000) { egp = j.rates.EGP; src = String(j.time_last_update_utc || "").slice(5, 16); }
  } catch (e) { }
  if (!egp && f && f.egp) { egp = f.egp; src = f.src || ""; }   // yesterday's is better than none
  await env.ADMIN.put("ai/fx.json", JSON.stringify({ day: today(), egp, src })).catch(() => null);
  return egp ? { egp, day: src } : null;
}
async function readBody(req) {
  if (!/^application\/json/i.test(req.headers.get("content-type") || "")) return null;
  const t = await req.text();
  if (t.length > 8000) return null;
  try { const b = JSON.parse(t); return b && typeof b === "object" && !Array.isArray(b) ? b : null; } catch (e) { return null; }
}
const text = (v, max) => (typeof v === "string" ? v.replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, " ").trim().slice(0, max) : "");

export async function advisor(req, env, path, ctx) {
  if (req.method !== "POST") return fail("method", 405);
  if (req.headers.get("origin") !== SITE) return fail("origin", 403);
  const b = await readBody(req);
  if (!b) return fail("bad");

  if (path === "/api/ai/ask") {
    const q = text(b.q, MAXQ), mk = b.mk === "eg" || b.mk === "sa" ? b.mk : null, prev = b.prev ? clean(b.prev) : null;
    if (q.length < 2) return fail("empty");
    // what nobody waits for (a counter's new number, the day's clean-up) goes on after the answer has left
    const later = p => { const w = Promise.resolve(p).catch(() => null); if (ctx && ctx.waitUntil) ctx.waitUntil(w); return w; };
    const [fx, mine, all] = await Promise.all([rate(env), peek(env, "ip|" + ipOf(req)), peek(env, "all")]);
    if (mine.n >= DAY_IP) return json({ ok: true, crit: null, by: "off", why: "you", fx });
    later(bump(env, mine));
    if (all.n >= DAY_ALL) return json({ ok: true, crit: null, by: "off", why: "day", fx });
    later(bump(env, all));
    if (all.n === 0) later(sweep(env));
    const r = await run(env, q, prev, mk, null);
    return json(r && r.crit ? { ok: true, crit: r.crit, by: "ai", fx } : { ok: true, crit: null, by: "off", why: "model", fx });
  }

  if (path === "/api/ai/lead") {
    const phone = text(b.phone, 24).replace(/[^\d+]/g, ""), digits = phone.replace(/\D/g, "");
    if (digits.length < 8 || digits.length > 15) return fail("phone");
    if (await count(env, "leadip|" + ipOf(req), LEAD_IP) > LEAD_IP) return fail("slow", 429);
    if (await count(env, "leadall", LEAD_ALL) > LEAD_ALL) return fail("slow", 429);
    const lead = { id: "l" + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36), at: new Date().toISOString(), phone, name: text(b.name, 60),
      mk: b.mk === "sa" ? "sa" : "eg", q: text(b.q, MAXQ), crit: clean(b.crit),
      picks: (Array.isArray(b.picks) ? b.picks : []).filter(x => typeof x === "string" && /^[A-Za-z0-9-]{3,40}$/.test(x)).slice(0, 6) };
    // one small file, newest first; written only if nobody else wrote since it was read (two tries)
    for (let i = 0; i < 3; i++) {
      const o = await env.ADMIN.get(INBOX);
      let list = [];
      if (o) { try { list = JSON.parse(await o.text()); } catch (e) { list = []; } }
      if (!Array.isArray(list)) list = [];
      list.unshift(lead);
      const put = await env.ADMIN.put(INBOX, JSON.stringify(list.slice(0, KEEP)), o ? { onlyIf: { etagMatches: o.etag } } : {}).catch(() => null);
      if (put) return json({ ok: true });
    }
    return fail("busy", 503);
  }
  return fail("none", 404);
}

// ---- the owner's side (worker.js has already checked his login) ----
export async function leads(req, env, u) {
  const o = await env.ADMIN.get(INBOX);
  let list = [];
  if (o) { try { list = JSON.parse(await o.text()); } catch (e) { list = []; } }
  if (!Array.isArray(list)) list = [];
  if (req.method === "GET") return json({ leads: list });
  if (req.method !== "DELETE") return json({ out: "method" }, 405);
  const id = u.searchParams.get("id") || "";
  if (!/^l[a-z0-9]{6,20}$/.test(id)) return json({ out: "bad" }, 400);
  const left = list.filter(x => x && x.id !== id);
  if (left.length !== list.length) {
    const put = await env.ADMIN.put(INBOX, JSON.stringify(left), o ? { onlyIf: { etagMatches: o.etag } } : {}).catch(() => null);
    if (!put) return json({ out: "busy" }, 409);
  }
  return json({ out: "ok", left: left.length });
}

// ---- the jobs' door (worker.js has checked the pass): one question to one named model, nothing counted ----
export async function aiTest(req, env) {
  const b = await readBody(req);
  if (!b) return json({ out: "bad" }, 400);
  const model = typeof b.model === "string" && /^@(cf|hf)\/[A-Za-z0-9._\/-]{3,80}$/.test(b.model) ? b.model : modelsOf(env)[0];
  const t = Date.now(), r = await run(env, text(b.q, MAXQ), b.prev ? clean(b.prev) : null, b.mk === "eg" || b.mk === "sa" ? b.mk : null, model);
  return json({ out: "ok", ms: Date.now() - t, model, has_ai: !!env.AI, crit: r && r.crit, raw: r && r.raw, use: r && r.use, fx: b.fx ? await rate(env) : undefined });
}
