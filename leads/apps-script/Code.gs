/**
 * عملاء أفندينا اليومي — Backend على Google Sheets
 * 1) افتح Google Sheet ← Extensions ← Apps Script ← الصق الكود ده كله.
 * 2) غيّر الأرقام السرية تحت، وشغّل الدالة setup مرة واحدة.
 * 3) Deploy ← New deployment ← Web app ← Execute as: Me ← Who has access: Anyone ← Deploy.
 *    (لو بتحدّث نسخة شغالة: Deploy ← Manage deployments ← Edit ← Version: New version، واللينك مش هيتغير)
 * 4) انسخ لينك الـ Web app وحطه في API_URL في config.js.
 *
 * التابات في الشيت:
 *  - "العملاء": كل عميل في صف (الوقت، السيلز، التصنيف، المصدر، الدولة). العميل اللي اتلغى بيتعلّم "ملغي" ومبيتمسحش.
 *  - "المبيعات": كل عربية اتباعت في صف (السيلز، التصنيف، مصدر العميل، العربية).
 *  - "السيلز": الأسماء وتارجت العربيات المباعة في الشهر. سيلز جديد = اكتب اسمه في أول صف فاضي. "مخفي" = ساب الشغل.
 *  - "الإعدادات": إيميلات تقرير آخر اليوم وساعته.
 *  - "الغياب": اللي متعلّم عليهم غايبين، عشان "الدور على مين" يتخطاهم.
 */

// غيّر دول قبل ما تشغّل setup
const EDIT_PIN = '1234'; // رقم الموزّع: يسجّل ويعدّل
const VIEW_PIN = '0000'; // رقم المشاهدة: يشوف الأرقام بس (سيبه فاضي '' لو مش عايزه)

const DEP_SHEET = 'العرابين';
const EV_SHEET = 'العملاء', SALE_SHEET = 'المبيعات', AG_SHEET = 'السيلز', ABS_SHEET = 'الغياب', SET_SHEET = 'الإعدادات';
const SEED = [
  ['kotb', 'محمود قطب'], ['desouky', 'مصطفى دسوقي'], ['ghobashy', 'حسين غباشي'],
  ['bahaa', 'إبراهيم بهاء'], ['mondy', 'محمود موندي'], ['hamdy', 'أحمد حمدي']
];
const CATS = { personal: 'استيراد شخصي', expat: 'مبادرة المغتربين', saudi: 'شحن للسعودية', other: 'شحن لدول تانية' };
const SRCS = { fb: 'فيسبوك', ig: 'إنستجرام', tt: 'تيك توك', wa: 'واتساب', ref: 'ترشيح', walk: 'زيارة للمعرض', other: 'تاني' };
const EV_HEAD = ['id', 'الوقت', 'اليوم', 'agent', 'السيلز', 'التصنيف', 'cat', 'المصدر', 'src', 'الدولة', 'ملغي'];
const SALE_HEAD = ['id', 'الوقت', 'اليوم', 'agent', 'السيلز', 'التصنيف', 'cat', 'مصدر العميل', 'src', 'العربية', 'ملغي', 'العميل المهم', 'vid', 'did'];
// العربون: عميل دفع عربون ولسه ما كملش — رقم لوحده مش من التارجت. لما يكمل بيتسجل بيعة وبيتعلّم "اتحوّل لبيعة"
const DEP_HEAD = ['id', 'الوقت', 'اليوم', 'agent', 'السيلز', 'التصنيف', 'cat', 'مصدر العميل', 'src', 'العربية', 'ملغي', 'العميل المهم', 'vid', 'اتحوّل لبيعة'];
const TARGET_HEAD = 'تارجت الشهر (عربيات مباعة)';
const VIP_SHEET = 'العملاء المهمين';
const VIP_HEAD = ['id', 'الوقت', 'اليوم', 'agent', 'السيلز', 'اسم العميل', 'الرقم', 'العربية المطلوبة', 'ملاحظات', 'واتساب', 'ملغي', 'الحالة', 'معاد المتابعة', 'آخر تحديث'];
// حالة العميل المهم — المفتوحين (جديد/اتكلمنا/جاي يعاين) لو معاد متابعتهم فات أو بقالهم ٣ أيام محدش حدّثهم = متأخرين
const VST = { new: 'جديد', talk: 'اتكلمنا', visit: 'جاي يعاين', dep: 'دفع عربون', sold: 'اتباع', lost: 'مش مهتم' };
const VST_OPEN = { new: 1, talk: 1, visit: 1 }, STALE_DAYS = 3;
const vstKey_ = v => { v = String(v || '').trim(); for (const k in VST) if (VST[k] === v || k === v) return k; return 'new'; };
const BACKUP_KEEP = 8; // عدد النسخ الاحتياطية الأسبوعية اللي بتتحفظ (الأقدم بيتكتب عليه)
const SO_HEAD = 'مبيعات وتارجت بس (من غير توزيع عملاء)؟';
const PIN_HEAD = 'رقمه السري (بيشوف مبيعاته بس)';
const TZ = 'Africa/Cairo';
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
const WINDOW_DAYS = 45; // الأيام اللي بتتبعت للتطبيق في كل تحديث

/* ===================== setup ===================== */
function setup() {
  if (String(EDIT_PIN) === '1234') throw new Error('غيّر EDIT_PIN لرقم سري خاص بيك قبل ما تشغّل setup.');
  if (VIEW_PIN && String(VIEW_PIN) === '0000') throw new Error('غيّر VIEW_PIN لرقم سري خاص بيك، أو خليه فاضي \'\' لو مش عايز رقم مشاهدة.');
  if (VIEW_PIN && String(VIEW_PIN) === String(EDIT_PIN)) throw new Error('رقم المشاهدة لازم يبقى مختلف عن رقم الموزّع.');
  if (!/^\d{6,}$/.test(String(EDIT_PIN)) || (VIEW_PIN && !/^\d{6,}$/.test(String(VIEW_PIN)))) throw new Error('الرقم السري لازم يبقى ٦ أرقام أو أكتر.');
  const p = PropertiesService.getScriptProperties();
  p.setProperty('EDIT_PIN', String(EDIT_PIN));
  p.setProperty('VIEW_PIN', String(VIEW_PIN || ''));
  evSheet_(); saleSheet_(); depSheet_(); vipSheet_(); agentsSheet_(); absSheet_(); setSheet_();
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'reportTick').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('reportTick').timeBased().everyHours(1).create();
}

/* تصليح أرقام العملاء المهمين اللي اتحفظت #ERROR! (رقم بيبدأ بـ +) — من لينك الواتساب اللي جنبها */
function repairPhones() {
  const s = vipSheet_(), n = s.getLastRow() - 1;
  if (n < 1) return 0;
  const v = s.getRange(2, 7, n, 4).getDisplayValues(); let fixed = 0;
  v.forEach((r, i) => { if (!waNum_(r[0])) { const wa = waFromLink_(r[3]); if (wa) { s.getRange(i + 2, 7).setValue("'+" + wa); fixed++; } } });
  CacheService.getScriptCache().removeAll([CACHE_KEY + '_n', VIP_KEY + '_n']);
  return fixed;
}

/* ===================== web app ===================== */
function doGet() {
  return out_({ ok: true, msg: 'Afandina leads API is running' });
}

function doPost(e) {
  try {
    const b = JSON.parse(e.postData.contents);
    const p = PropertiesService.getScriptProperties();
    const editPin = p.getProperty('EDIT_PIN'), viewPin = p.getProperty('VIEW_PIN');
    let pin = String(b.pin || '');
    if (!pin) return out_({ ok: false, error: 'pin' });
    if (['list', 'save', 'events', 'vip', 'vipadd', 'vipdel', 'vipupd'].indexOf(b.action) < 0) return out_({ ok: false, error: 'bad_action' });

    // بعد أول دخول الموبايل بيبعت "مفتاح جلسة" بدل الرقم السري (الرقم نفسه مش بيتخزن على الموبايل)
    const viaTok = TOK_RE.test(pin);
    if (viaTok) { pin = tokPin_(pin); if (!pin) return out_({ ok: false, error: 'pin' }); }
    // حماية من تجربة أرقام كتير: لو المحاولات الغلط كترت، الدخول بالرقم بيتقفل شوية (اللي داخلين بالفعل بيكملوا عادي)
    else if (fails_() >= MAX_FAILS) return out_({ ok: false, error: 'locked' });

    // كل الطلبات بتقرا من الكاش (من غير ما تفتح الشيت). الحفظ بيقفل ويكتب ويحدّث الكاش
    let st = cacheGet_() || build_();
    // edit = الموزّع · view = يشوف كله · agent = سيلز بيشوف مبيعاته هو بس
    let role = editPin && pin === editPin ? 'edit' : (viewPin && pin === viewPin ? 'view' : null), me = null;
    if (!role) { const a = st.agents.find(x => x.active && x.pin === pin); if (a) { role = 'agent'; me = a.key; } }
    if (!role) { if (!viaTok) failed_(); return out_({ ok: false, error: 'pin' }); }
    const tok = viaTok ? null : newTok_(pin);
    if (b.action === 'save' && role !== 'edit') return out_({ ok: false, error: 'viewonly' });

    if (/^vip/.test(b.action)) return out_(vip_(b, role, me, st.agents));
    if (b.action === 'events') {
      const day = String(b.day || '');
      if (me || !DAY_RE.test(day)) return out_({ ok: true, events: [], sales: [] });
      return out_({ ok: true, events: dayRows_(events_(), day), sales: dayRows_(sales_(), day), deps: dayRows_(deps_(), day) });
    }
    if (b.action === 'save') {
      const lock = LockService.getScriptLock();
      lock.waitLock(20000);
      try {
        save_(Array.isArray(b.ops) ? b.ops.slice(0, 100) : [], st.agents);
        st = build_();
        CacheService.getScriptCache().remove(VIP_KEY + '_n');
      } finally {
        lock.releaseLock();
      }
    }
    const pub = st.agents.filter(a => !me || a.key === me).map(a => ({ key: a.key, name: a.name, active: a.active, target: a.target, so: a.so }));
    if (me) return out_({ ok: true, tok: tok, role: role, me: me, agents: pub, today: st.d.today, mysales: st.ms.filter(r => r[3] === me), rank: rank_(st, me), top: top_(st), vip: vipAll_().filter(r => r[3] === me),
      // عملاء السيلز (عدد بس) آخر ٤٥ يوم: [اليوم، التصنيف، العدد]
      myleads: st.d.agg.filter(r => r[1] === me).map(r => [r[0], r[2], +r[4]]),
      // عرابين السيلز: المفتوحة (لسه ما اتحولتش لبيعة) + عددها في كل يوم آخر ٤٥ يوم
      mydeps: st.d.dopen.filter(r => r[3] === me), mydagg: st.d.dagg.filter(r => r[1] === me).map(r => [r[0], +r[4]]) });
    return out_(Object.assign({ ok: true, tok: tok, role: role, me: me, agents: pub, vip: vipAll_() }, st.d));
  } catch (err) {
    console.error(err); // التفاصيل في سجل Apps Script (Executions) بس، مش بتتبعت للموبايل
    return out_({ ok: false, error: 'unavailable' });
  }
}

/* ===================== دخول آمن ===================== */
// مفتاح الجلسة: ٣٢ حرف عشوائي، بيتحفظ هنا (مش على الموبايل) ومعاه الرقم السري، وبيخلص بعد ٦٠ يوم
// لو غيّرت رقم سري لحد، المفاتيح القديمة بتاعته بتبطل لوحدها
const TOK_RE = /^t[0-9a-f]{32}$/, TOK_DAYS = 60, MAX_FAILS = 20, FAIL_MIN = 15;
// مفتاح واحد لكل رقم سري (كل أجهزة الشخص بتاخد نفس المفتاح) — فعدد المفاتيح محدود بعدد الأرقام
function newTok_(pin) {
  const p = PropertiesService.getScriptProperties(), now = Date.now();
  const h = 'tokp_' + Utilities.base64EncodeWebSafe(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, 'afandina:' + pin)).slice(0, 22);
  const old = p.getProperty(h);
  if (old && tokPin_(old) === pin) return old;
  const t = 't' + Utilities.getUuid().replace(/-/g, '');
  if (old) p.deleteProperty('tok_' + old);
  p.setProperties({ [h]: t, ['tok_' + t]: JSON.stringify({ p: pin, x: now + TOK_DAYS * 864e5 }) });
  return t;
}
function tokPin_(t) {
  try { const v = JSON.parse(PropertiesService.getScriptProperties().getProperty('tok_' + t) || 'null'); return v && v.x > Date.now() ? String(v.p) : ''; }
  catch (e) { return ''; }
}
// عداد المحاولات الغلط في آخر ربع ساعة (على مستوى السيرفر كله)
function fails_() { return +(CacheService.getScriptCache().get('pinfail') || 0); }
function failed_() {
  const lock = LockService.getScriptLock();
  try { lock.waitLock(5000); } catch (e) {}
  const c = CacheService.getScriptCache(), n = fails_() + 1;
  c.put('pinfail', String(n), FAIL_MIN * 60);
  try { lock.releaseLock(); } catch (e) {}
  Utilities.sleep(1500); // كل محاولة غلط بتتأخر، عشان التجربة السريعة تبقى مستحيلة
  if (n === MAX_FAILS) {
    try {
      const st = settings_();
      if (st.emails.length) MailApp.sendEmail({ to: st.emails.join(','), name: 'أفندينا موتورز', subject: '⚠️ عملاء أفندينا — محاولات دخول غلط كتير',
        htmlBody: 'حصل ' + MAX_FAILS + ' محاولة دخول برقم سري غلط في أقل من ' + FAIL_MIN + ' دقيقة. الدخول بالرقم السري اتقفل ' + FAIL_MIN + ' دقيقة، واللي داخلين بالفعل شغالين عادي.<br>لو مش انتوا، غيّر الأرقام السرية من تاب "السيلز" ومن الإعدادات.' });
    } catch (e) { console.error('alert', e); }
  }
}

/* كاش على السيرفر: كل اللي الأبليكيشن محتاجه متحسب جاهز، بيتجدد مع كل حفظ أو كل ٣٠ ثانية */
const CACHE_KEY = 'state_v1', CACHE_SEC = 30, VIP_KEY = 'vip_v1';
// الكاش بيشيل لحد ١٠٠ ك للمفتاح — بنقسم البيانات الكبيرة على كذا مفتاح
function cput_(key, obj, sec) {
  try {
    const j = JSON.stringify(obj), n = Math.ceil(j.length / 90000) || 1, m = {};
    if (n > 9) return;
    for (let i = 0; i < n; i++) m[key + '_' + i] = j.slice(i * 90000, (i + 1) * 90000);
    m[key + '_n'] = String(n);
    CacheService.getScriptCache().putAll(m, sec);
  } catch (e) {}
}
function cget_(key) {
  try {
    const c = CacheService.getScriptCache(), n = +c.get(key + '_n');
    if (!n) return null;
    const ks = []; for (let i = 0; i < n; i++) ks.push(key + '_' + i);
    const m = c.getAll(ks); let j = '';
    for (const k of ks) { if (m[k] == null) return null; j += m[k]; }
    return JSON.parse(j);
  } catch (e) { return null; }
}
function cacheGet_() { return cget_(CACHE_KEY); }
/* العملاء المهمين كلهم متجهزين في الكاش — بيتحدّثوا مع أي تعديل */
function vipAll_() {
  const c = cget_(VIP_KEY);
  if (c) return c;
  const s = vipSheet_(), n = s.getLastRow() - 1;
  return vipStore_(vipPack_(n > 0 ? s.getRange(2, 1, n, VIP_HEAD.length).getValues() : []));
}
function vipStore_(v) { cput_(VIP_KEY, v, 120); return v; }
function build_() {
  const agents = agents_(), sales = sales_(), d = payload_(sales);
  // مبيعات من أول الشهر اللي فات (لشاشة السيلز)
  const from = shift_(d.today.slice(0, 8) + '01', -1).slice(0, 8) + '01', ms = [];
  sales.forEach(r => { if (r[0] && !isCanceled_(r[10])) { const day = dayStr_(r[2]); if (day >= from) ms.push(compact_(r, day)); } });
  const st = { agents: agents, d: d, ms: ms };
  cput_(CACHE_KEY, st, CACHE_SEC);
  return st;
}

/* ترتيب السيلز في مبيعات الشهر ده — بيرجع [ترتيبه، عدد السيلز] من غير أرقام حد تاني. لو محدش باع لسه: null */
function rank_(st, me) {
  const mon = st.d.today.slice(0, 7), c = {};
  st.ms.forEach(r => { if (String(r[2]).slice(0, 7) === mon) c[r[3]] = (c[r[3]] || 0) + 1; });
  const act = st.agents.filter(a => a.active), mine = c[me] || 0;
  if (!act.some(a => c[a.key])) return null;
  return [1 + act.filter(a => (c[a.key] || 0) > mine).length, act.length];
}

/* التوب سيلز الشهر ده — الاسم بس من غير أي أرقام (لو متعادلين بيرجع الأسماء كلها) */
function top_(st) {
  const mon = st.d.today.slice(0, 7), c = {};
  st.ms.forEach(r => { if (String(r[2]).slice(0, 7) === mon) c[r[3]] = (c[r[3]] || 0) + 1; });
  const mx = Math.max(0, ...st.agents.filter(a => a.active).map(a => c[a.key] || 0));
  return mx ? st.agents.filter(a => a.active && (c[a.key] || 0) === mx).map(a => a.name) : [];
}

function out_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

/* ===================== sheets ===================== */
function head_(s, cols) {
  s.setFrozenRows(1);
  s.getRange(1, 1, 1, cols).setFontWeight('bold').setBackground('#c1121f').setFontColor('#ffffff');
  s.setRightToLeft(true);
}

function vipSheet_() {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(VIP_SHEET);
  if (!s) {
    s = ss.insertSheet(VIP_SHEET);
    s.appendRow(VIP_HEAD);
    s.getRange('C:C').setNumberFormat('@'); s.getRange('G:G').setNumberFormat('@');
    head_(s, VIP_HEAD.length);
    s.hideColumns(1); s.hideColumns(4);
    s.setColumnWidth(6, 160); s.setColumnWidth(7, 140); s.setColumnWidth(8, 180); s.setColumnWidth(9, 220); s.setColumnWidth(10, 220);
  }
  if (String(s.getRange(1, 12).getValue()).trim() !== VIP_HEAD[11]) {
    s.getRange(1, 12, 1, 3).setValues([VIP_HEAD.slice(11)]);
    s.getRange('M:M').setNumberFormat('@');
    head_(s, VIP_HEAD.length);
  }
  return s;
}

/* أي نص بيبدأ بـ + أو = أو - الشيت بيفهمه معادلة ويطلع #ERROR! — الـ ' في الأول بتخليه نص زي ما هو (ومش بتظهر) */
const safe_ = v => { v = String(v == null ? '' : v); return /^[=+\-@]/.test(v) ? "'" + v : v; };
const waFromLink_ = v => { const m = String(v || '').match(/wa\.me\/(\d{8,15})/); return m ? m[1] : ''; };

/* رقم واتساب دولي من الرقم اللي السيلز كتبه (مصر / السعودية / أي رقم بكود الدولة) */
function waNum_(raw) {
  let d = String(raw || '').replace(/[٠-٩]/g, c => '٠١٢٣٤٥٦٧٨٩'.indexOf(c)).replace(/[۰-۹]/g, c => '۰۱۲۳۴۵۶۷۸۹'.indexOf(c));
  const plus = /^\s*(\+|00)/.test(d);
  d = d.replace(/\D/g, '');
  if (plus) d = d.replace(/^00/, '');
  else if (/^01[0125]\d{8}$/.test(d)) d = '2' + d;          // مصر 01xxxxxxxxx
  else if (/^1[0125]\d{8}$/.test(d)) d = '20' + d;          // مصر من غير الصفر
  else if (/^05\d{8}$/.test(d)) d = '966' + d.slice(1);     // السعودية 05xxxxxxxx
  else if (/^5\d{8}$/.test(d)) d = '966' + d;               // السعودية من غير الصفر
  return /^\d{8,15}$/.test(d) ? d : '';
}

// [id, وقت الإضافة, اليوم, agent, الاسم, الرقم, العربية, ملاحظات, واتساب, الحالة, معاد المتابعة, آخر تحديث]
function vipPack_(rows) {
  const ms = v => v instanceof Date ? v.getTime() : +v || 0;
  return rows.filter(r => r[0] && !isCanceled_(r[10]))
    .map(r => { const wa = waNum_(r[6]) || waFromLink_(r[9]), ph = waNum_(r[6]) ? String(r[6]) : (wa ? '+' + wa : String(r[6]));
      return [String(r[0]), ms(r[1]), dayStr_(r[2]), String(r[3]), String(r[5]), ph, String(r[7]), String(r[8]), wa,
        vstKey_(r[11]), r[12] ? dayStr_(r[12]) : '', ms(r[13]) || ms(r[1])]; })
    .sort((x, y) => y[1] - x[1]).slice(0, 1500);
}

/* العملاء المهمين: السيلز بيضيف ويمسح بتوعه — الإدارة (edit/view) بتشوف الكل */
function vip_(b, role, me, agents) {
  const s = vipSheet_();
  const read = () => { const n = s.getLastRow() - 1; return n > 0 ? s.getRange(2, 1, n, VIP_HEAD.length).getValues() : []; };
  const mine = v => me ? v.filter(r => r[3] === me) : v;
  const pack = rows => mine(vipStore_(vipPack_(rows)));
  if (b.action === 'vip') return { ok: true, vip: mine(vipAll_()) };
  if (b.action === 'vipadd' && role !== 'agent') return { ok: false, error: 'viewonly' };
  if ((b.action === 'vipdel' || b.action === 'vipupd') && role !== 'agent' && role !== 'edit') return { ok: false, error: 'viewonly' };
  if (['vipadd', 'vipdel', 'vipupd'].indexOf(b.action) < 0) return { ok: false, error: 'bad_action' };
  const fuOk = v => v === '' || (DAY_RE.test(v) && v >= '2024-01-01' && v <= '2099-12-31');
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const rows = read();
    if (b.action === 'vipadd') {
      const cid = String(b.cid || ''), phone = String(b.phone || '').trim().slice(0, 30), wa = waNum_(phone);
      if (!/^[A-Za-z0-9_-]{6,40}$/.test(cid)) return { ok: false, error: 'bad' };
      if (!wa) return { ok: false, error: 'phone' };
      const fu = String(b.fu || '');
      if (!rows.some(r => String(r[0]) === cid)) {
        // الرقم ده متسجل قبل كده؟ (عنده هو = مايتضافش تاني، عند سيلز تاني = تنبيه، ويقدر يضيفه برضه)
        const dup = rows.find(r => r[0] && !isCanceled_(r[10]) && (waNum_(r[6]) || waFromLink_(r[9])) === wa);
        if (dup) {
          if (String(dup[3]) === me) return { ok: false, error: 'dup', mine: true, day: dayStr_(dup[2]), name: String(dup[5]) };
          if (!b.force) { const da = agents.find(a => a.key === String(dup[3])); return { ok: false, error: 'dup', who: da ? da.name : String(dup[4]), day: dayStr_(dup[2]) }; }
        }
        const ag = agents.find(a => a.key === me), now = new Date();
        s.appendRow([cid, now, today_(), me, ag ? ag.name : me, safe_(String(b.name || '').trim().slice(0, 60)), safe_(phone),
          safe_(String(b.car || '').trim().slice(0, 80)), safe_(String(b.note || '').trim().slice(0, 200)), 'https://wa.me/' + wa, '',
          VST.new, fuOk(fu) ? fu : '', now]);
        rows.push(s.getRange(s.getLastRow(), 1, 1, VIP_HEAD.length).getValues()[0]);
      }
    } else if (b.action === 'vipupd') {
      const id = String(b.id || ''), i = rows.findIndex(r => String(r[0]) === id && !isCanceled_(r[10]));
      if (i < 0 || (role !== 'edit' && String(rows[i][3]) !== me)) return { ok: false, error: 'bad' };
      const r = rows[i];
      if (b.st !== undefined) { if (!VST[b.st]) return { ok: false, error: 'bad' }; r[11] = VST[b.st]; }
      if (b.fu !== undefined) { const fu = String(b.fu || ''); if (!fuOk(fu)) return { ok: false, error: 'bad' }; r[12] = fu; }
      r[13] = new Date();
      s.getRange(i + 2, 12, 1, 3).setValues([[r[11] || VST.new, r[12] || '', r[13]]]);
    } else {
      const id = String(b.id || ''), i = rows.findIndex(r => String(r[0]) === id && !isCanceled_(r[10]));
      if (i >= 0 && (role === 'edit' || String(rows[i][3]) === me)) {
        const v = 'اتمسح ' + Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd HH:mm');
        s.getRange(i + 2, 11).setValue(v); rows[i][10] = v;
      }
    }
    return { ok: true, vip: pack(rows) };
  } finally {
    lock.releaseLock();
  }
}

function evSheet_() { return logSheet_(EV_SHEET, EV_HEAD, 0); }
function saleSheet_() {
  const s = logSheet_(SALE_SHEET, SALE_HEAD, 1);
  if (String(s.getRange(1, 14).getValue()).trim() !== SALE_HEAD[13]) {
    s.getRange(1, 12, 1, 3).setValues([SALE_HEAD.slice(11)]);
    head_(s, SALE_HEAD.length); s.setColumnWidth(12, 220); s.hideColumns(13); s.hideColumns(14);
  }
  return s;
}
function depSheet_() {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(DEP_SHEET);
  if (!s) { s = logSheet_(DEP_SHEET, DEP_HEAD, 2); s.hideColumns(13); s.setColumnWidth(12, 220); s.setColumnWidth(14, 200); }
  return s;
}
function logSheet_(name, headRow, pos) {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(name);
  if (!s) {
    s = ss.insertSheet(name, pos);
    s.appendRow(headRow);
    s.getRange('C:C').setNumberFormat('@');
    head_(s, headRow.length);
    s.hideColumns(1); s.hideColumns(4); s.hideColumns(7); s.hideColumns(9);
  }
  return s;
}

function agentsSheet_() {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(AG_SHEET);
  if (!s) {
    s = ss.insertSheet(AG_SHEET);
    s.appendRow(['الكود (بيتملى لوحده)', 'الاسم', 'مخفي؟', TARGET_HEAD, PIN_HEAD]);
    SEED.forEach(([k, n]) => s.appendRow([k, n, false, '', '']));
    s.getRange(2, 3, 49, 1).insertCheckboxes();
    s.setColumnWidth(1, 160); s.setColumnWidth(2, 200); s.setColumnWidth(4, 190);
  }
  const h4 = String(s.getRange(1, 4).getValue()).trim();
  if (h4 !== TARGET_HEAD) s.getRange(1, 4).setValue(TARGET_HEAD);
  if (String(s.getRange(1, 5).getValue()).trim() !== PIN_HEAD) { s.getRange(1, 5).setValue(PIN_HEAD); s.getRange('E:E').setNumberFormat('@'); s.setColumnWidth(5, 210); }
  if (String(s.getRange(1, 6).getValue()).trim() !== SO_HEAD) { s.getRange(1, 6).setValue(SO_HEAD); s.getRange(2, 6, 49, 1).insertCheckboxes(); s.setColumnWidth(6, 230); }
  head_(s, 6);
  return s;
}

function absSheet_() {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(ABS_SHEET);
  if (!s) {
    s = ss.insertSheet(ABS_SHEET);
    s.appendRow(['اليوم', 'agent', 'السيلز']);
    s.getRange('A:A').setNumberFormat('@');
    head_(s, 3);
  }
  return s;
}

function setSheet_() {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(SET_SHEET);
  if (!s) {
    s = ss.insertSheet(SET_SHEET);
    s.appendRow(['الإعداد', 'القيمة']);
    s.appendRow(['إيميلات تقرير آخر اليوم (افصل بينهم بفاصلة)', Session.getEffectiveUser().getEmail()]);
    s.appendRow(['ساعة التقرير (من 0 لـ 23 — 22 يعني 10 بالليل)', 22]);
    s.appendRow(['ابعت التقرير؟', true]);
    s.getRange(4, 2).insertCheckboxes();
    s.setColumnWidth(1, 330); s.setColumnWidth(2, 300);
    head_(s, 2);
  }
  if (!String(s.getRange(5, 1).getValue()).trim()) {
    s.getRange(5, 1, 1, 2).setValues([['ابعت تقرير أسبوعي (الجمعة) وشهري (آخر يوم في الشهر)؟', true]]);
    s.getRange(5, 2).insertCheckboxes();
  }
  return s;
}

function settings_() {
  const v = setSheet_().getRange(2, 2, 4, 1).getValues(), yes = x => x === true || String(x).toUpperCase() === 'TRUE';
  return {
    emails: String(v[0][0] || '').split(/[,،;\s]+/).map(x => x.trim()).filter(x => /@/.test(x)),
    hour: Math.max(0, Math.min(23, parseInt(v[1][0], 10) || 22)),
    on: yes(v[2][0]),
    periodic: yes(v[3][0])
  };
}

// كل السيلز، وبيدي كود ورقم سري (٦ أرقام) لأي اسم جديد ملوش
function agents_() {
  const s = agentsSheet_();
  const n = s.getLastRow() - 1;
  if (n < 1) return [];
  const v = s.getRange(2, 1, n, 6).getValues();
  const pp = PropertiesService.getScriptProperties();
  const taken = new Set([pp.getProperty('EDIT_PIN'), pp.getProperty('VIEW_PIN')].filter(Boolean));
  const pinOk = x => /^\d{6}$/.test(x);
  const valid = k => /^[a-z0-9]{1,20}$/.test(k);
  const used = new Set(v.map(r => String(r[0]).trim().toLowerCase()).filter(valid));
  const seen = new Set(), out = [];
  v.forEach((r, i) => {
    const name = String(r[1]).trim();
    if (!name) return;
    let key = String(r[0]).trim().toLowerCase();
    if (!valid(key) || seen.has(key)) {
      let j = 1;
      while (used.has('s' + j)) j++;
      key = 's' + j;
      used.add(key);
      s.getRange(i + 2, 1).setValue(key);
    }
    seen.add(key);
    const hidden = r[2] === true || String(r[2]).toUpperCase() === 'TRUE';
    let pin = String(r[4]).trim();
    if (!pinOk(pin) || taken.has(pin)) {
      do { pin = String(100000 + Math.floor(Math.random() * 900000)); } while (taken.has(pin));
      s.getRange(i + 2, 5).setNumberFormat('@').setValue(pin);
    }
    taken.add(pin);
    out.push({ key: key, name: name, active: !hidden, target: Math.max(0, parseInt(r[3], 10) || 0), pin: pin, so: r[5] === true || String(r[5]).toUpperCase() === 'TRUE' });
  });
  return out;
}

/* ===================== data ===================== */
const today_ = () => Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd');
function shift_(day, n) {
  const [y, m, d] = day.split('-').map(Number);
  const x = new Date(Date.UTC(y, m - 1, d + n));
  return Utilities.formatDate(x, 'UTC', 'yyyy-MM-dd');
}
const dayStr_ = v => v instanceof Date ? Utilities.formatDate(v, TZ, 'yyyy-MM-dd') : String(v);
const isCanceled_ = v => v === true || (v !== '' && v !== false && v !== null && String(v).toUpperCase() !== 'FALSE');

function events_() { return rows_(evSheet_()); }
function sales_() { return rows_(saleSheet_(), SALE_HEAD.length); }
function deps_() { return rows_(depSheet_(), DEP_HEAD.length); }
function rows_(s, w) {
  const n = s.getLastRow() - 1;
  return n > 0 ? s.getRange(2, 1, n, w || EV_HEAD.length).getValues() : [];
}
const compact_ = (r, day) => [String(r[0]), r[1] instanceof Date ? r[1].getTime() : +r[1] || 0, day, String(r[3]), String(r[6]), String(r[8]), String(r[9] || ''), String(r[11] || '')];

function summarize_(rows, from, recentFrom) {
  const aggM = {}, recent = [];
  rows.forEach(r => {
    if (!r[0] || isCanceled_(r[10])) return;
    const day = dayStr_(r[2]);
    if (day < from) return;
    const k = day + '|' + r[3] + '|' + r[6] + '|' + r[8];
    aggM[k] = (aggM[k] || 0) + 1;
    if (day >= recentFrom) recent.push(compact_(r, day));
  });
  return { agg: Object.keys(aggM).map(k => k.split('|').concat([aggM[k]])), recent: recent };
}

function payload_(sales) {
  const t = today_(), from = shift_(t, -WINDOW_DAYS), recentFrom = shift_(t, -2);
  const L = summarize_(events_(), from, recentFrom), S = summarize_(sales || sales_(), from, recentFrom);
  const dr = deps_(), D = summarize_(dr, from, recentFrom);
  // العرابين المفتوحة: [id, وقت, اليوم, agent, cat, العربية, العميل المهم, vid]
  const dopen = dr.filter(r => r[0] && !isCanceled_(r[10]) && !r[13])
    .map(r => [String(r[0]), r[1] instanceof Date ? r[1].getTime() : +r[1] || 0, dayStr_(r[2]), String(r[3]), String(r[6]), String(r[9] || ''), String(r[11] || ''), String(r[12] || '')]).slice(-500);
  const s = absSheet_(), n = s.getLastRow() - 1;
  const absent = (n > 0 ? s.getRange(2, 1, n, 2).getValues() : [])
    .map(r => [dayStr_(r[0]), String(r[1])]).filter(r => r[0] >= shift_(t, -7));
  return { today: t, agg: L.agg, recent: L.recent, sagg: S.agg, srecent: S.recent, dagg: D.agg, drecent: D.recent, dopen: dopen, absent: absent };
}

function dayRows_(rows, day) {
  return rows.filter(r => r[0] && !isCanceled_(r[10]) && dayStr_(r[2]) === day).map(r => compact_(r, day));
}

/**
 * ops:
 *  {t:'add', cid, day, agent, cat, src, country}  عميل جديد (cid بيمنع التكرار لو الطلب اتبعت مرتين)
 *  {t:'undo', day, agent, cat}                     يلغي آخر عميل اتسجل للسيلز ده في التصنيف ده في اليوم ده
 *  {t:'absent', day, agent, on}                    غايب / رجع
 *  {t:'sale', cid, day, agent, cat, src, car, vid} عربية اتباعت (vid = العميل المهم اللي اشترى، اختياري)
 *  {t:'unsale', day, agent}                        يلغي آخر عربية اتسجلت للسيلز ده في اليوم ده
 *  {t:'dep', cid, day, agent, cat, car, vid}       عميل دفع عربون
 *  {t:'undep', day, agent}                         يلغي آخر عربون اتسجل للسيلز ده في اليوم ده (لو لسه ما اتحولش لبيعة)
 *  sale فيها did = العربون اللي اتحوّل للبيعة دي
 */
function save_(ops, agents) {
  const names = {};
  agents.forEach(a => { names[a.key] = a.name; });
  const s = evSheet_();
  const data = events_();
  const ids = new Set(data.map(r => String(r[0])));
  const added = [], canceled = [];
  const ss = saleSheet_(), sdata = sales_(), sadded = [], scanceled = [];
  sdata.forEach(r => ids.add(String(r[0])));
  const ds = depSheet_(), ddata = deps_(), dadded = [], dchg = {};
  ddata.forEach(r => ids.add(String(r[0])));
  const now = new Date();
  const okDay = d => DAY_RE.test(d) && d <= shift_(today_(), 1) && d >= '2024-01-01';
  let vs = null, vrows = null; const vchg = {};
  const vipRows = () => { if (!vrows) { vs = vipSheet_(); const n = vs.getLastRow() - 1; vrows = n > 0 ? vs.getRange(2, 1, n, VIP_HEAD.length).getValues() : []; } return vrows; };
  const vipSet = (id, agent, st) => { const v = vipRows(), i = v.findIndex(r => String(r[0]) === id && !isCanceled_(r[10]) && String(r[3]) === agent);
    if (i < 0) return null; v[i][11] = VST[st]; v[i][13] = now; vchg[i] = 1; return v[i]; };

  ops.forEach(o => {
    if (!o || names[o.agent] === undefined || !okDay(String(o.day))) return;
    const day = String(o.day);
    if (o.t === 'add') {
      const cid = String(o.cid || '');
      if (!/^[A-Za-z0-9_-]{6,40}$/.test(cid) || ids.has(cid) || !CATS[o.cat]) return;
      const src = SRCS[o.src] ? o.src : ''; // المصدر اختياري
      const row = [cid, now, day, o.agent, names[o.agent], CATS[o.cat], o.cat, SRCS[src] || '', src,
        o.cat === 'other' ? safe_(String(o.country || '').trim().slice(0, 60)) : '', ''];
      data.push(row); added.push(row); ids.add(cid);
    } else if (o.t === 'undo') {
      if (!CATS[o.cat]) return;
      for (let i = data.length - 1; i >= 0; i--) {
        const r = data[i];
        if (r[0] && !isCanceled_(r[10]) && dayStr_(r[2]) === day && String(r[3]) === o.agent && String(r[6]) === o.cat) {
          r[10] = 'ملغي ' + Utilities.formatDate(now, TZ, 'yyyy-MM-dd HH:mm');
          if (added.indexOf(r) < 0) canceled.push(i);
          break;
        }
      }
    } else if (o.t === 'sale') {
      const cid = String(o.cid || '');
      if (!/^[A-Za-z0-9_-]{6,40}$/.test(cid) || ids.has(cid) || !CATS[o.cat]) return;
      const src = SRCS[o.src] ? o.src : ''; // المصدر اختياري
      // لو البيعة دي عربون اتكمل: نعلّم العربون إنه اتحوّل، وناخد العميل المهم بتاعه لو مفيش
      const did = String(o.did || ''), di = did ? ddata.findIndex(r => String(r[0]) === did && String(r[3]) === o.agent && !isCanceled_(r[10]) && !r[13]) : -1;
      if (di >= 0) { ddata[di][13] = cid; if (dadded.indexOf(ddata[di]) < 0) dchg[di] = 1; }
      const vid = String(o.vid || (di >= 0 ? ddata[di][12] : '') || ''), v = vid ? vipSet(vid, o.agent, 'sold') : null;
      const row = [cid, now, day, o.agent, names[o.agent], CATS[o.cat], o.cat, SRCS[src] || '', src, safe_(String(o.car || '').trim().slice(0, 80)), '',
        v ? safe_([String(v[5]), String(v[6])].filter(Boolean).join(' · ')) : safe_(String(o.cname || (di >= 0 ? ddata[di][11] : '') || '').trim().slice(0, 60)), v ? vid : '', di >= 0 ? did : ''];
      sdata.push(row); sadded.push(row); ids.add(cid);
    } else if (o.t === 'dep') {
      const cid = String(o.cid || '');
      if (!/^[A-Za-z0-9_-]{6,40}$/.test(cid) || ids.has(cid) || !CATS[o.cat]) return;
      const vid = String(o.vid || ''), v = vid ? vipSet(vid, o.agent, 'dep') : null;
      const row = [cid, now, day, o.agent, names[o.agent], CATS[o.cat], o.cat, '', '', safe_(String(o.car || '').trim().slice(0, 80)), '',
        v ? safe_([String(v[5]), String(v[6])].filter(Boolean).join(' · ')) : safe_(String(o.cname || '').trim().slice(0, 60)), v ? vid : '', ''];
      ddata.push(row); dadded.push(row); ids.add(cid);
    } else if (o.t === 'undep') {
      for (let i = ddata.length - 1; i >= 0; i--) {
        const r = ddata[i];
        if (r[0] && !isCanceled_(r[10]) && !r[13] && dayStr_(r[2]) === day && String(r[3]) === o.agent) {
          r[10] = 'ملغي ' + Utilities.formatDate(now, TZ, 'yyyy-MM-dd HH:mm');
          if (dadded.indexOf(r) < 0) dchg[i] = 1;
          if (r[12]) vipSet(String(r[12]), o.agent, 'visit');
          break;
        }
      }
    } else if (o.t === 'unsale') {
      for (let i = sdata.length - 1; i >= 0; i--) {
        const r = sdata[i];
        if (r[0] && !isCanceled_(r[10]) && dayStr_(r[2]) === day && String(r[3]) === o.agent) {
          r[10] = 'ملغي ' + Utilities.formatDate(now, TZ, 'yyyy-MM-dd HH:mm');
          if (sadded.indexOf(r) < 0) scanceled.push(i);
          // البيعة اتلغت: لو كانت من عربون، العربون يرجع مفتوح والعميل "دفع عربون" — وإلا العميل يرجع "جاي يعاين"
          const di = r[13] ? ddata.findIndex(x => String(x[0]) === String(r[13])) : -1;
          if (di >= 0) { ddata[di][13] = ''; if (dadded.indexOf(ddata[di]) < 0) dchg[di] = 1; }
          if (r[12]) vipSet(String(r[12]), o.agent, di >= 0 ? 'dep' : 'visit');
          break;
        }
      }
    } else if (o.t === 'absent') {
      const a = absSheet_(), n = a.getLastRow() - 1;
      const v = n > 0 ? a.getRange(2, 1, n, 2).getValues() : [];
      const i = v.findIndex(r => dayStr_(r[0]) === day && String(r[1]) === o.agent);
      if (o.on && i < 0) a.appendRow([day, o.agent, names[o.agent]]);
      if (!o.on && i >= 0) a.deleteRow(i + 2);
    }
  });

  canceled.forEach(i => s.getRange(i + 2, 11).setValue(data[i][10]));
  if (added.length) s.getRange(s.getLastRow() + 1, 1, added.length, EV_HEAD.length).setValues(added);
  scanceled.forEach(i => ss.getRange(i + 2, 11).setValue(sdata[i][10]));
  if (sadded.length) ss.getRange(ss.getLastRow() + 1, 1, sadded.length, SALE_HEAD.length).setValues(sadded);
  Object.keys(dchg).forEach(i => ds.getRange(+i + 2, 11, 1, 4).setValues([[ddata[i][10], ddata[i][11], ddata[i][12], ddata[i][13]]]));
  if (dadded.length) ds.getRange(ds.getLastRow() + 1, 1, dadded.length, DEP_HEAD.length).setValues(dadded);
  Object.keys(vchg).forEach(i => vs.getRange(+i + 2, 12, 1, 3).setValues([[vrows[i][11], vrows[i][12] || '', vrows[i][13]]]));
}

/* ===================== تقرير آخر اليوم ===================== */
// بيشتغل كل ساعة، وبيبعت مرة واحدة في اليوم في الساعة اللي في تاب "الإعدادات"
function reportTick() {
  const day = today_(), p = PropertiesService.getScriptProperties();
  // نسخة احتياطية من الشيت كل ٧ أيام
  const lb = p.getProperty('lastBackup');
  if (!lb || day >= shift_(lb, 7)) { try { backupNow(); } catch (e) { console.error('backup', e); } }
  const st = settings_();
  if (!st.emails.length) return;
  if (+Utilities.formatDate(new Date(), TZ, 'H') !== st.hour) return;
  if (st.on && p.getProperty('lastReport') !== day) { sendReport_(day, st.emails); p.setProperty('lastReport', day); }
  if (!st.periodic) return;
  // أسبوعي: يوم الجمعة (من السبت للجمعة) · شهري: آخر يوم في الشهر
  if (+Utilities.formatDate(new Date(), TZ, 'u') === 5 && p.getProperty('lastWeekly') !== day) {
    sendPeriod_(shift_(day, -6), day, 'week', st.emails); p.setProperty('lastWeekly', day);
  }
  if (shift_(day, 1).slice(8) === '01' && p.getProperty('lastMonthly') !== day.slice(0, 7)) {
    sendPeriod_(day.slice(0, 8) + '01', day, 'month', st.emails); p.setProperty('lastMonthly', day.slice(0, 7));
  }
}

// شغّلهم من فوق لو عايز التقرير دلوقتي
function sendWeeklyNow() { const t = today_(); sendPeriod_(shift_(t, -6), t, 'week', mustEmails_()); }
function sendMonthlyNow() { const t = today_(); sendPeriod_(t.slice(0, 8) + '01', t, 'month', mustEmails_()); }
function mustEmails_() { const st = settings_(); if (!st.emails.length) throw new Error('اكتب إيميل في تاب الإعدادات الأول.'); return st.emails; }

/* نسخة احتياطية: بتنسخ كل تابات الشيت لملف تاني على الدرايف بتاعك، وبتحتفظ بآخر ٨ نسخ (الأقدم بيتكتب عليه) */
function backupNow() {
  const ss = SpreadsheetApp.getActive(), p = PropertiesService.getScriptProperties(), day = today_();
  const name = 'نسخة احتياطية — ' + ss.getName() + ' — ' + day;
  const ids = JSON.parse(p.getProperty('backupIds') || '[]');
  let bk = null;
  if (ids.length >= BACKUP_KEEP) { const id = ids.shift(); try { bk = SpreadsheetApp.openById(id); bk.rename(name); } catch (e) { bk = null; } }
  if (!bk) bk = SpreadsheetApp.create(name);
  const old = bk.getSheets(), tmp = bk.insertSheet('_' + Date.now());
  old.forEach(x => bk.deleteSheet(x));
  ss.getSheets().forEach(x => x.copyTo(bk).setName(x.getName()));
  bk.deleteSheet(tmp);
  ids.push(bk.getId());
  p.setProperty('backupIds', JSON.stringify(ids)); p.setProperty('lastBackup', day);
  setSheet_().getRange(6, 1, 1, 2).setValues([['آخر نسخة احتياطية (بتتعمل لوحدها كل أسبوع — ' + day + ')', bk.getUrl()]]);
  return bk.getUrl();
}

/* تقرير أسبوعي / شهري: عملاء ومبيعات ونسبة تحويل لكل سيلز + متابعة العملاء المهمين */
function sendPeriod_(from, to, kind, emails) {
  const agents = agents_(), sales = sales_(), events = events_();
  const AR = n => String(n).replace(/\d/g, d => '٠١٢٣٤٥٦٧٨٩'[d]);
  const MO = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  const dl = k => AR(+k.slice(8)) + ' ' + MO[+k.slice(5, 7) - 1];
  const len = Math.round((Date.UTC(+to.slice(0, 4), +to.slice(5, 7) - 1, +to.slice(8)) - Date.UTC(+from.slice(0, 4), +from.slice(5, 7) - 1, +from.slice(8))) / 864e5) + 1;
  const pf = kind === 'month' ? shift_(from.slice(0, 8) + '01', -1).slice(0, 8) + '01' : shift_(from, -len), pt = shift_(from, -1);
  const L = {}, S = {}, SC = zc_(), LC = zc_(), DP = {}, DOP = {};
  let dT = 0, dO = 0;
  deps_().forEach(r => { if (!r[0] || isCanceled_(r[10])) return; const d = dayStr_(r[2]), a = String(r[3]);
    if (d >= from && d <= to) { dT++; DP[a] = (DP[a] || 0) + 1; } if (!r[13]) { dO++; DOP[a] = (DOP[a] || 0) + 1; } });
  let lT = 0, sT = 0, lP = 0, sP = 0;
  events.forEach(r => { if (!r[0] || isCanceled_(r[10])) return; const d = dayStr_(r[2]);
    if (d >= from && d <= to) { lT++; L[r[3]] = (L[r[3]] || 0) + 1; if (r[6] in LC) LC[r[6]]++; } else if (d >= pf && d <= pt) lP++; });
  sales.forEach(r => { if (!r[0] || isCanceled_(r[10])) return; const d = dayStr_(r[2]);
    if (d >= from && d <= to) { sT++; S[r[3]] = (S[r[3]] || 0) + 1; if (r[6] in SC) SC[r[6]]++; } else if (d >= pf && d <= pt) sP++; });
  // العملاء المهمين
  const vs = vipSheet_(), vn = vs.getLastRow() - 1, today = today_(), staleBefore = new Date(Date.now() - STALE_DAYS * 864e5);
  const VA = {}, VS = {}, VO = {};
  (vn > 0 ? vs.getRange(2, 1, vn, VIP_HEAD.length).getValues() : []).forEach(r => {
    if (!r[0] || isCanceled_(r[10])) return; const a = String(r[3]), k = vstKey_(r[11]), d = dayStr_(r[2]);
    if (d >= from && d <= to) VA[a] = (VA[a] || 0) + 1;
    const up = r[13] instanceof Date ? r[13] : (r[1] instanceof Date ? r[1] : new Date(+r[13] || +r[1] || 0));
    if (k === 'sold' && up >= new Date(from + 'T00:00:00')) VS[a] = (VS[a] || 0) + 1;
    const fu = r[12] ? dayStr_(r[12]) : '';
    if (VST_OPEN[k] && (fu ? fu < today : up < staleBefore)) VO[a] = (VO[a] || 0) + 1;
  });
  const pct = (s, l) => l ? AR(Math.round(s / l * 100)) + '٪' : '—';
  const cmp = (n, p) => n === p ? 'نفس الفترة اللي قبلها' : (n > p ? '▲ ' + AR(n - p) : '▼ ' + AR(p - n)) + ' عن الفترة اللي قبلها';
  const title = kind === 'month' ? 'التقرير الشهري — ' + MO[+to.slice(5, 7) - 1] + ' ' + AR(to.slice(0, 4)) : 'التقرير الأسبوعي — من ' + dl(from) + ' لـ ' + dl(to);
  const th = 'style="padding:6px 8px;border-bottom:1px solid #ddd;text-align:right;color:#666;font-weight:600"';
  const td = 'style="padding:6px 8px;border-bottom:1px solid #eee;text-align:right"';
  const list = agents.filter(a => a.active || L[a.key] || S[a.key] || DP[a.key] || DOP[a.key]).sort((x, y) => (S[y.key] || 0) - (S[x.key] || 0) || (L[y.key] || 0) - (L[x.key] || 0));
  let h = '<div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;color:#1b1a1c;max-width:680px">';
  h += '<div style="background:#1b1a1c;color:#fff;padding:16px 18px;border-radius:12px 12px 0 0"><div style="font-size:14px">أفندينا موتورز — ' + title + '</div>'
    + '<div style="display:flex;gap:28px;flex-wrap:wrap;margin-top:6px">'
    + '<div><div style="font-size:38px;font-weight:800;line-height:1.2">' + AR(sT) + ' 🚗</div><div style="font-size:13px">عربية اتباعت · ' + cmp(sT, sP) + '</div></div>'
    + '<div><div style="font-size:38px;font-weight:800;line-height:1.2">' + AR(lT) + '</div><div style="font-size:13px">عميل اتوزع · ' + cmp(lT, lP) + '</div></div>'
    + '<div><div style="font-size:38px;font-weight:800;line-height:1.2">' + pct(sT, lT) + '</div><div style="font-size:13px">نسبة التحويل (الفترة اللي قبلها ' + pct(sP, lP) + ')</div></div>'
    + '<div><div style="font-size:38px;font-weight:800;line-height:1.2">' + AR(dT) + ' 💰</div><div style="font-size:13px">عربون في الفترة · ' + AR(dO) + ' مفتوحين دلوقتي</div></div></div></div>';
  h += '<div style="border:1px solid #eee;border-top:0;padding:14px 18px;border-radius:0 0 12px 12px">';
  h += '<h3 style="margin:6px 0">السيلز</h3><table style="border-collapse:collapse;width:100%;font-size:13px"><tr><th ' + th + '>السيلز</th><th ' + th + '>عملاء</th><th ' + th + '>🚗 اتباع</th><th ' + th + '>💰 عربون</th>'
    + (kind === 'month' ? '<th ' + th + '>التارجت</th>' : '') + '<th ' + th + '>⭐ مهمين</th></tr>';
  list.forEach(a => {
    const l = L[a.key] || 0, sv = S[a.key] || 0, o = VO[a.key] || 0;
    const sub = t => '<div style="font-size:11px;color:#888;margin-top:2px">' + t + '</div>';
    h += '<tr><td ' + td + '><b>' + a.name + '</b></td><td ' + td + '>' + (a.so ? '—' : AR(l) + sub('تحويل ' + pct(sv, l))) + '</td><td ' + td + '><b>' + AR(sv) + '</b></td><td ' + td + '>' + AR(DP[a.key] || 0) + (DOP[a.key] ? sub(AR(DOP[a.key]) + ' مفتوح') : '') + '</td>'
      + (kind === 'month' ? '<td ' + td + '>' + (a.target ? AR(sv) + ' / ' + AR(a.target) + sub(AR(Math.round(sv / a.target * 100)) + '٪') : '—') + '</td>' : '')
      + '<td ' + td + '>' + AR(VA[a.key] || 0) + ' اتضاف' + sub(AR(VS[a.key] || 0) + ' اتباع' + (o ? ' · <span style="color:#c1121f;font-weight:700">' + AR(o) + ' متأخر</span>' : '')) + '</td></tr>';
  });
  h += '</table>';
  h += '<h3 style="margin:14px 0 6px">حسب التصنيف</h3><table style="border-collapse:collapse;width:100%;font-size:14px"><tr><th ' + th + '>التصنيف</th><th ' + th + '>عملاء</th><th ' + th + '>اتباع</th><th ' + th + '>التحويل</th></tr>'
    + Object.keys(CATS).map(c => '<tr><td ' + td + '>' + CATS[c] + '</td><td ' + td + '>' + AR(LC[c]) + '</td><td ' + td + '>' + AR(SC[c]) + '</td><td ' + td + '>' + pct(SC[c], LC[c]) + '</td></tr>').join('') + '</table>';
  h += '<p style="color:#888;font-size:12px;margin-top:14px">"متأخرين في المتابعة" = عملاء مهمين لسه مفتوحين ومعاد متابعتهم فات، أو بقالهم أكتر من ' + AR(STALE_DAYS) + ' أيام من غير تحديث. '
    + 'التقرير ده بيتبعت لوحده كل جمعة وآخر كل شهر، وتقدر تقفله من تاب "الإعدادات".</p></div></div>';
  MailApp.sendEmail({ to: emails.join(','), subject: '📈 أفندينا — ' + title + ': ' + AR(sT) + ' عربية · ' + AR(lT) + ' عميل', htmlBody: h, name: 'أفندينا موتورز' });
  return h;
}
function zc_() { return { personal: 0, expat: 0, saudi: 0, other: 0 }; }

// شغّلها من فوق لو عايز تبعت تقرير النهارده دلوقتي
function sendReportNow() {
  const st = settings_();
  if (!st.emails.length) throw new Error('اكتب إيميل في تاب الإعدادات الأول.');
  sendReport_(today_(), st.emails);
}

function sendReport_(day, emails) {
  const agents = agents_();
  const AR = n => String(n).replace(/\d/g, d => '٠١٢٣٤٥٦٧٨٩'[d]);
  const [y, m, d] = day.split('-').map(Number);
  const WD = ['الأحد', 'الاتنين', 'التلات', 'الأربع', 'الخميس', 'الجمعة', 'السبت'];
  const MO = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  const label = WD[new Date(Date.UTC(y, m - 1, d)).getUTCDay()] + ' ' + AR(d) + ' ' + MO[m - 1];
  const yest = shift_(day, -1), mStart = day.slice(0, 8) + '01';
  const T = {}, S = {}, A = {}, MT = {}, SD = {};
  let total = 0, yTotal = 0, sToday = 0, sMonth = 0;
  sales_().forEach(r => {
    if (!r[0] || isCanceled_(r[10])) return;
    const dd = dayStr_(r[2]), ag = String(r[3]);
    if (dd === day) { sToday++; SD[ag] = (SD[ag] || 0) + 1; }
    if (dd >= mStart && dd <= day) { sMonth++; MT[ag] = (MT[ag] || 0) + 1; }
  });
  const DD = {}, DO = {}; let dToday = 0, dOpen = 0;
  deps_().forEach(r => {
    if (!r[0] || isCanceled_(r[10])) return;
    const ag = String(r[3]);
    if (dayStr_(r[2]) === day) { dToday++; DD[ag] = (DD[ag] || 0) + 1; }
    if (!r[13]) { dOpen++; DO[ag] = (DO[ag] || 0) + 1; }
  });
  events_().forEach(r => {
    if (!r[0] || isCanceled_(r[10])) return;
    const dd = dayStr_(r[2]), ag = String(r[3]);
    if (dd === day) {
      total++; T[r[6]] = (T[r[6]] || 0) + 1; S[r[8]] = (S[r[8]] || 0) + 1;
      A[ag] = A[ag] || { personal: 0, expat: 0, saudi: 0, other: 0 }; A[ag][r[6]]++;
    }
    if (dd === yest) yTotal++;
  });
  const diff = total - yTotal;
  const cmp = diff === 0 ? 'نفس امبارح' : diff > 0 ? '▲ ' + AR(diff) + ' عن امبارح' : '▼ ' + AR(-diff) + ' عن امبارح';
  const th = 'style="padding:6px 8px;border-bottom:1px solid #ddd;text-align:right;color:#666;font-weight:600"';
  const td = 'style="padding:6px 8px;border-bottom:1px solid #eee;text-align:right"';
  const list = agents.filter(a => a.active || A[a.key] || MT[a.key] || SD[a.key] || DD[a.key] || DO[a.key])
    .map(a => ({ a: a, v: A[a.key] || { personal: 0, expat: 0, saudi: 0, other: 0 } }))
    .sort((p, q) => sum_(q.v) - sum_(p.v));
  const daysInMonth = new Date(Date.UTC(y, m, 0)).getUTCDate();
  let h = '<div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;color:#1b1a1c;max-width:640px">';
  h += '<div style="background:#c1121f;color:#fff;padding:16px 18px;border-radius:12px 12px 0 0"><div style="font-size:14px">تقرير عملاء أفندينا — ' + label + '</div>'
    + '<div style="font-size:40px;font-weight:800;line-height:1.2">' + AR(total) + ' عميل</div><div style="font-size:13px">' + cmp + '</div>'
    + '<div style="font-size:15px;margin-top:6px">🚗 عربيات اتباعت النهارده: <b>' + AR(sToday) + '</b> · من أول الشهر: <b>' + AR(sMonth) + '</b></div>'
    + '<div style="font-size:15px">💰 عرابين النهارده: <b>' + AR(dToday) + '</b> · عرابين مفتوحة (لسه ما كملتش): <b>' + AR(dOpen) + '</b></div></div>';
  h += '<div style="border:1px solid #eee;border-top:0;padding:14px 18px;border-radius:0 0 12px 12px">';
  h += '<h3 style="margin:6px 0">التصنيفات</h3><p style="margin:0">' + Object.keys(CATS).map(c => CATS[c] + ': <b>' + AR(T[c] || 0) + '</b>').join(' · ') + '</p>';
  if (Object.keys(SRCS).some(k => S[k])) h += '<h3 style="margin:14px 0 6px">المصادر</h3><p style="margin:0">' + (Object.keys(SRCS).filter(k => S[k]).map(k => SRCS[k] + ': <b>' + AR(S[k]) + '</b>').join(' · ') || '—') + '</p>';
  // جدول ضيق يتقري على الموبايل من غير سحب: التصنيفات تحت اسم السيلز
  h += '<h3 style="margin:14px 0 6px">السيلز</h3><table style="border-collapse:collapse;width:100%;font-size:13px"><tr><th ' + th + '>السيلز</th><th ' + th + '>عملاء</th><th ' + th + '>🚗 اتباع</th><th ' + th + '>💰 عربون</th><th ' + th + '>الشهر / التارجت</th></tr>';
  list.forEach(({ a, v }) => {
    const mt = MT[a.key] || 0;
    const tg = a.target ? AR(mt) + ' / ' + AR(a.target) : AR(mt);
    const cats = a.so ? 'مبيعات وتارجت بس' : Object.keys(CATS).filter(c => v[c]).map(c => CATS[c] + ' ' + AR(v[c])).join(' · ');
    h += '<tr><td ' + td + '><b>' + a.name + '</b>' + (cats ? '<div style="font-size:11px;color:#888;margin-top:2px">' + cats + '</div>' : '') + '</td>'
      + '<td ' + td + '><b>' + (a.so ? '—' : AR(sum_(v))) + '</b></td><td ' + td + '><b>' + AR(SD[a.key] || 0) + '</b></td><td ' + td + '>' + AR(DD[a.key] || 0) + (DO[a.key] ? ' <span style="color:#888;font-size:11px">(' + AR(DO[a.key]) + ' مفتوح)</span>' : '') + '</td><td ' + td + '>' + tg + '</td></tr>';
  });
  h += '</table><p style="color:#888;font-size:12px;margin-top:14px">التارجت محسوب لحد يوم ' + AR(d) + ' من ' + AR(daysInMonth)
    + '. التقرير ده بيتبعت لوحده كل يوم، وتقدر تغيّر الإيميلات والساعة من تاب "الإعدادات" في الشيت.</p></div></div>';
  MailApp.sendEmail({ to: emails.join(','), subject: '📊 عملاء أفندينا — ' + label + ': ' + AR(total) + ' عميل · ' + AR(sToday) + ' عربية اتباعت' + (dToday ? ' · ' + AR(dToday) + ' عربون' : ''), htmlBody: h, name: 'أفندينا موتورز' });
}

function sum_(v) { return (v.personal || 0) + (v.expat || 0) + (v.saudi || 0) + (v.other || 0); }
