/**
 * عملاء أفندينا اليومي — Backend على Google Sheets
 * 1) افتح Google Sheet جديد ← Extensions ← Apps Script ← الصق الكود ده كله.
 * 2) غيّر الأرقام السرية تحت، وشغّل الدالة setup مرة واحدة.
 * 3) Deploy ← New deployment ← Web app ← Execute as: Me ← Who has access: Anyone ← Deploy.
 * 4) انسخ لينك الـ Web app وحطه في API_URL في index.html.
 *
 * السيلز بيتداروا من تاب "السيلز" في الشيت:
 *  - سيلز جديد: اكتب اسمه في عمود "الاسم" في أول صف فاضي (الكود بيتملى لوحده).
 *  - سيلز ساب الشغل: علّم على "مخفي" — بيختفي من التوزيع، وأرقامه القديمة بتفضل في التقارير.
 *  - متمسحش الصف ومتغيرش الكود بتاع حد عنده أرقام متسجلة.
 */

// غيّر دول قبل ما تشغّل setup
const EDIT_PIN = '1234'; // رقم الموزّع: يسجّل ويعدّل
const VIEW_PIN = '0000'; // رقم المشاهدة: يشوف الأرقام بس (سيبه فاضي '' لو مش عايزه)

const SHEET = 'daily';
const AG_SHEET = 'السيلز';
const SEED = [
  ['kotb', 'محمود قطب'], ['desouky', 'مصطفى دسوقي'], ['ghobashy', 'حسين غباشي'],
  ['bahaa', 'إبراهيم بهاء'], ['mondy', 'محمود موندي'], ['hamdy', 'أحمد حمدي']
];
const CATS = ['personal', 'expat', 'saudi', 'other']; // الأعمدة E..H
const HEAD = ['id', 'اليوم', 'agent', 'السيلز', 'استيراد شخصي', 'مبادرة المغتربين', 'شحن للسعودية', 'شحن لدول تانية', 'الإجمالي', 'الدول', 'آخر تعديل'];
const TZ = 'Africa/Cairo';
const ID_RE = /^(\d{4}-\d{2}-\d{2})_([a-z0-9]{1,20})$/;

function setup() {
  if (String(EDIT_PIN) === '1234') throw new Error('غيّر EDIT_PIN لرقم سري خاص بيك قبل ما تشغّل setup.');
  if (VIEW_PIN && String(VIEW_PIN) === '0000') throw new Error('غيّر VIEW_PIN لرقم سري خاص بيك، أو خليه فاضي \'\' لو مش عايز رقم مشاهدة.');
  if (VIEW_PIN && String(VIEW_PIN) === String(EDIT_PIN)) throw new Error('رقم المشاهدة لازم يبقى مختلف عن رقم الموزّع.');
  const p = PropertiesService.getScriptProperties();
  p.setProperty('EDIT_PIN', String(EDIT_PIN));
  p.setProperty('VIEW_PIN', String(VIEW_PIN || ''));
  sheet_();
  agentsSheet_();
}

function doGet() {
  return out_({ ok: true, msg: 'Afandina leads API is running' });
}

function doPost(e) {
  try {
    const b = JSON.parse(e.postData.contents);
    const p = PropertiesService.getScriptProperties();
    const editPin = p.getProperty('EDIT_PIN'), viewPin = p.getProperty('VIEW_PIN');
    const pin = String(b.pin || '');
    const role = pin && editPin && pin === editPin ? 'edit' : (pin && viewPin && pin === viewPin ? 'view' : null);
    if (!role) return out_({ ok: false, error: 'pin' });
    if (b.action !== 'list' && b.action !== 'save') return out_({ ok: false, error: 'bad_action' });
    if (b.action === 'save' && role !== 'edit') return out_({ ok: false, error: 'viewonly' });

    const lock = LockService.getScriptLock();
    lock.waitLock(20000);
    try {
      const agents = agents_();
      if (b.action === 'list') return out_({ ok: true, role: role, agents: agents, rows: list_() });
      return out_({ ok: true, role: role, rows: save_(Array.isArray(b.ops) ? b.ops.slice(0, 200) : [], agents) });
    } finally {
      lock.releaseLock();
    }
  } catch (err) {
    return out_({ ok: false, error: 'unavailable', detail: String(err) });
  }
}

function out_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function sheet_() {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(SHEET);
  if (!s) {
    s = ss.insertSheet(SHEET);
    s.appendRow(HEAD);
    s.setFrozenRows(1);
    s.getRange('A:B').setNumberFormat('@');
    s.getRange(1, 1, 1, HEAD.length).setFontWeight('bold').setBackground('#c1121f').setFontColor('#ffffff');
    s.setRightToLeft(true);
  }
  return s;
}

function agentsSheet_() {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(AG_SHEET);
  if (!s) {
    s = ss.insertSheet(AG_SHEET);
    s.appendRow(['الكود (بيتملى لوحده)', 'الاسم', 'مخفي؟']);
    SEED.forEach(([k, n]) => s.appendRow([k, n, false]));
    s.setFrozenRows(1);
    s.getRange(1, 1, 1, 3).setFontWeight('bold').setBackground('#c1121f').setFontColor('#ffffff');
    s.getRange(2, 3, 49, 1).insertCheckboxes();
    s.setColumnWidth(1, 160); s.setColumnWidth(2, 200);
    s.setRightToLeft(true);
  }
  return s;
}

// بيرجع كل السيلز، وبيدي كود لأي اسم جديد ملوش كود
function agents_() {
  const s = agentsSheet_();
  const n = s.getLastRow() - 1;
  if (n < 1) return [];
  const v = s.getRange(2, 1, n, 3).getValues();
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
    out.push({ key: key, name: name, active: !hidden });
  });
  return out;
}

function day_(v) {
  return v instanceof Date ? Utilities.formatDate(v, TZ, 'yyyy-MM-dd') : String(v);
}

function rowObj_(r) {
  return {
    id: String(r[0]), day: day_(r[1]), agent: String(r[2]), name: String(r[3] || ''),
    personal: +r[4] || 0, expat: +r[5] || 0, saudi: +r[6] || 0, other: +r[7] || 0,
    countries: String(r[9] || ''), updatedAt: r[10] instanceof Date ? r[10].getTime() : (+r[10] || 0)
  };
}

function list_() {
  const v = sheet_().getDataRange().getValues();
  v.shift();
  return v.filter(r => r[0]).map(rowObj_).sort((a, b) => (a.day < b.day ? 1 : -1)).slice(0, 3000);
}

/**
 * ops: [{id, k, d}] زوّد/قلّل  |  [{id, k, v}] رقم مكتوب بالإيد  |  [{id, countries}]
 * الزيادة بتتحسب على الرقم اللي في الشيت دلوقتي، فمفيش دوسة بتضيع لو أكتر من جهاز بيسجل.
 */
function save_(ops, agents) {
  const names = {};
  agents.forEach(a => { names[a.key] = a.name; });
  const s = sheet_();
  const n = Math.max(s.getLastRow() - 1, 0);
  const data = n ? s.getRange(2, 1, n, HEAD.length).getValues() : [];
  const idx = {};
  data.forEach((r, i) => { if (r[0]) idx[String(r[0])] = i; });
  const int = x => parseInt(x, 10) || 0;
  const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
  const touched = new Set();

  ops.forEach(o => {
    const id = String((o && o.id) || '');
    const m = id.match(ID_RE);
    if (!m || names[m[2]] === undefined) return;
    let i = idx[id];
    if (i === undefined) {
      data.push([id, m[1], m[2], names[m[2]], 0, 0, 0, 0, 0, '', new Date()]);
      i = idx[id] = data.length - 1;
    }
    const row = data[i];
    if (o.k !== undefined) {
      const c = CATS.indexOf(String(o.k));
      if (c < 0) return;
      const col = 4 + c;
      if (o.v !== undefined) row[col] = clamp(int(o.v), 0, 999);
      else if (o.d !== undefined) row[col] = clamp((+row[col] || 0) + clamp(int(o.d), -100, 100), 0, 999);
      else return;
    } else if (o.countries !== undefined) {
      row[9] = String(o.countries).slice(0, 200);
    } else return;
    row[3] = names[m[2]];
    row[8] = (+row[4] || 0) + (+row[5] || 0) + (+row[6] || 0) + (+row[7] || 0);
    row[10] = new Date();
    touched.add(i);
  });

  touched.forEach(i => s.getRange(i + 2, 1, 1, HEAD.length).setValues([data[i]]));
  return [...touched].map(i => rowObj_(data[i]));
}
