// Sufarwee Dunyamat (SufarweeDeDev) — https://github.com/sufarwee — sufarwee@gmail.com
import { esc, icon, ago, store, api, toast } from "/lib.js";

const app = document.querySelector("#app");
const SEV = { CRITICAL: "วิกฤต", HIGH: "ด่วน", MEDIUM: "ปานกลาง", LOW: "ทั่วไป" };
const STATUS = { OPEN: "รอทีมรับ", IN_PROGRESS: "กำลังช่วย", RESOLVED: "จบแล้ว", REJECTED: "รายงานเท็จ" };
let key = sessionStorage.getItem("fv.staff") || "", cases = [], config, closed = false, only = "", tab = "cases";
const call = (path, body) => api(path, body, { "X-Staff-Key": key });

function login(msg = "") {
  app.innerHTML = `<form class="wrap login form" id="login"><h1>CarePin ทีมกู้ภัย</h1><p>ใส่รหัสที่ผู้ดูแลเว็บให้มา</p><label class="lab" for="key">รหัสทีม</label><input type="password" id="key" autocomplete="current-password" required><p class="err" role="alert">${esc(msg)}</p><button class="btn dark wide" style="margin-top:12px">เข้าดูเคส</button></form>`;
}

const phone = t => { const m = t.match(/0\d{1,2}[- ]?\d{3}[- ]?\d{3,4}/); return m ? `<a href="tel:${m[0].replace(/\D/g, "")}">${esc(t)}</a>` : esc(t); };

function caseHtml(c) {
  const h = config.hazards[c.hazard_type], live = ["OPEN", "IN_PROGRESS"].includes(c.case_status);
  const rows = [["เล่าว่า", esc(c.summary)], ["ต้องการ", esc(c.needs.join(", "))], ["จำนวนคน", c.headcount !== "ไม่ระบุ" && esc(c.headcount)], ["ติดต่อ", c.contact_info !== "ไม่ระบุ" && phone(c.contact_info)],
    ["จุดสังเกต", esc(c.landmark_detail)], ["พื้นที่", esc([c.subdistrict, c.district, c.province].filter(Boolean).join(" "))], ["ทีม", esc(c.assigned_team)], ["ยืนยัน", c.still || c.gone ? `ยังมีอยู่ ${c.still} คน จบแล้ว ${c.gone} คน` : ""]].filter(r => r[1]);
  const web = /^https?:/.test(c.source_url);
  return `<article class="case"><div><h2>${c.need_help ? "ขอความช่วยเหลือ: " : ""}${esc(h.label)} ${esc(h.levels[c.urgency_level] || "")}</h2>
    <p class="meta"><span class="tag ${c.urgency_level}">${SEV[c.urgency_level]}</span> เคส ${c.id} ${STATUS[c.case_status] || ""} ${c.created_ts ? ago(c.created_ts) : esc(c.created_at)} จาก ${esc(c.platform)}${c.verified ? " ยืนยันแล้ว" : ""}</p>
    <dl>${rows.map(r => `<dt>${r[0]}</dt><dd>${r[1]}</dd>`).join("")}</dl></div>
    <div class="acts">${c.lat != null ? `<a class="btn" target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&destination=${c.lat},${c.lon}">${icon("go")}นำทาง</a>` : web ? `<a class="btn" target="_blank" rel="noopener" href="${esc(c.source_url)}">ดูโพสต์</a>` : ""}
    ${c.case_status === "OPEN" ? `<button class="btn main" data-do="IN_PROGRESS" data-id="${c.id}">รับเคส</button>` : ""}
    ${live && !c.verified ? `<button class="btn" data-do="VERIFIED" data-id="${c.id}">เหตุจริง</button>` : ""}
    ${live ? `<button class="btn dark" data-do="RESOLVED" data-id="${c.id}">ปิดเคส</button>` : ""}
    ${live && !c.verified ? `<button class="btn" data-do="REJECTED" data-id="${c.id}">ไม่ใช่เหตุจริง</button>` : ""}</div></article>`;
}

const couponForm = () => `<form class="form" id="coupon" style="max-width:560px;padding-inline:0"><p>ใช้โค้ดจริงที่ร้านหรือหน่วยงานให้มาเท่านั้น หนึ่งโค้ดแลกได้หนึ่งคน</p>
  <label class="lab" for="title">ชื่อคูปอง</label><input type="text" id="title" maxlength="120" required placeholder="เช่น กาแฟฟรี 1 แก้ว">
  <label class="lab" for="provider">ร้านหรือหน่วยงาน</label><input type="text" id="provider" maxlength="80" required>
  <label class="lab" for="how">วิธีใช้</label><input type="text" id="how" maxlength="300" required placeholder="เช่น โชว์โค้ดที่เคาน์เตอร์">
  <div class="two"><div><label class="lab" for="cost">ใช้กี่แต้ม</label><input type="number" id="cost" min="1" max="10000" value="20" required></div><div><label class="lab" for="exp">ใช้ได้ถึงวันที่</label><input type="date" id="exp" required></div></div>
  <label class="lab" for="codes">โค้ด บรรทัดละ 1 โค้ด</label><textarea id="codes" rows="6" required></textarea><button class="btn dark wide" style="margin-top:14px">เพิ่มคูปอง</button></form>`;

function render() {
  const shown = cases.filter(c => !only || (only === "help" ? c.need_help : c.hazard_type === only));
  const kinds = [...new Set(cases.map(c => c.hazard_type))];
  app.innerHTML = `<header class="head"><div class="wrap"><h1>CarePin เคสทีมกู้ภัย</h1><label>ชื่อทีม<input id="team" maxlength="80" value="${esc(store.get("team", ""))}" placeholder="ใส่ก่อนรับเคส"></label></div></header>
    <div class="wrap"><div class="tools"><button class="chip" data-tab="cases" aria-pressed="${tab === "cases"}">เคส</button><button class="chip" data-tab="coupon" aria-pressed="${tab === "coupon"}">เพิ่มคูปอง</button></div>
    ${tab === "coupon" ? couponForm() : `<div class="tools" style="padding-top:0"><button class="chip" data-only="" aria-pressed="${!only}">ทั้งหมด ${cases.length}</button><button class="chip" data-only="help" aria-pressed="${only === "help"}">ขอความช่วยเหลือ ${cases.filter(c => c.need_help).length}</button>
      ${kinds.map(k => `<button class="chip" data-only="${k}" aria-pressed="${only === k}">${icon(k)}${esc(config.hazards[k].label)}</button>`).join("")}<button class="chip" data-closed aria-pressed="${closed}">รวมเคสที่ปิดแล้ว</button></div>
      ${shown.map(caseHtml).join("") || `<p style="padding:24px 0">ยังไม่มีเคสที่รออยู่ หน้านี้อัปเดตเองทุก 20 วินาที</p>`}`}</div>`;
}

async function load(quiet) {
  try {
    config ||= await api("/api/config");
    cases = (await call(`/api/staff/cases?closed=${closed}`)).cases;
    sessionStorage.setItem("fv.staff", key);
    // อย่าวาดทับตอนกำลังพิมพ์ชื่อทีมหรือกรอกคูปอง
    if (!quiet || (tab === "cases" && document.activeElement?.tagName !== "INPUT")) render();
  } catch (e) {
    if (e.status) { key = ""; sessionStorage.removeItem("fv.staff"); login(e.message); } else if (quiet) toast("ต่อเซิร์ฟเวอร์ไม่ได้ ข้อมูลอาจไม่ล่าสุด"); else login("ต่อเซิร์ฟเวอร์ไม่ได้ ลองใหม่อีกครั้ง");
  }
}

document.addEventListener("click", async e => {
  const b = e.target.closest("button"); if (!b) return;
  const d = b.dataset;
  if ("tab" in d) { tab = d.tab; render(); }
  else if ("only" in d) { only = d.only; render(); }
  else if ("closed" in d) { closed = !closed; load(); }
  else if ("do" in d) {
    if (d.do === "REJECTED" && !b.classList.contains("main")) { b.classList.add("main"); b.textContent = "แตะอีกครั้งเพื่อทิ้ง"; return; }
    b.disabled = true;
    try { await call(`/api/staff/cases/${d.id}/status`, { status: d.do, team: store.get("team", "") }); } catch (err) { toast(err.message); }
    load();
  }
});
document.addEventListener("input", e => { if (e.target.id === "team") store.set("team", e.target.value); });
document.addEventListener("submit", async e => {
  e.preventDefault();
  const v = id => document.querySelector(`#${id}`).value;
  if (e.target.id === "login") { key = v("key"); load(); }
  if (e.target.id === "coupon") {
    try { await call("/api/staff/coupons", { title: v("title"), provider: v("provider"), how_to_use: v("how"), cost: +v("cost"), expires_on: v("exp"), codes: v("codes").split("\n") }); toast("เพิ่มคูปองแล้ว"); e.target.reset(); }
    catch (err) { toast(err.message); }
  }
});
if (key) load(); else login();
setInterval(() => { if (key && !document.hidden) load(true); }, 20000);
