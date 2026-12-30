// Sufarwee Dunyamat (SufarweeDeDev) — https://github.com/sufarwee — sufarwee@gmail.com
export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
/** ตัดบรรทัดตามวลีที่คั่นด้วยเว้นวรรค ภาษาไทยจะได้ไม่ขาดกลางวลี */
export const phrases = s => esc(s).split(" ").map(p => `<span class="ph">${p}</span>`).join(" ");
export const icon = n => `<svg class="i" aria-hidden="true"><use href="/icons.svg#${n === "warning" ? "other" : n}"/></svg>`;
export const km = n => `${n < 10 ? n.toFixed(1) : Math.round(n)} กม.`;

export function ago(ts) {
  const m = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60));
  return m < 1 ? "เมื่อสักครู่" : m < 60 ? `${m} นาทีก่อน` : m < 1440 ? `${Math.round(m / 60)} ชม. ก่อน` : `${Math.round(m / 1440)} วันก่อน`;
}

export function distance(a, b, c, d) {
  const r = Math.PI / 180, h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

export const store = {
  get(k, fallback) { try { return JSON.parse(localStorage.getItem(`fv.${k}`)) ?? fallback; } catch { return fallback; } },
  set(k, v) { try { localStorage.setItem(`fv.${k}`, JSON.stringify(v)); } catch { /* โหมดส่วนตัวหรือพื้นที่เต็ม ใช้งานต่อได้แค่ไม่จำค่า */ } },
};

// crypto.randomUUID ใช้ไม่ได้เมื่อเปิดผ่าน http ในวงแลน
export function uuid() {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128;
  const h = [...b].map(x => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

const device = store.get("device", null) || uuid();
store.set("device", device);

/** เรียก API: มี body = POST, error ที่มี .status คือเซิร์ฟเวอร์ตอบปฏิเสธ ไม่มี .status คือเน็ตหลุด */
export async function api(path, body, headers = {}) {
  const res = await fetch(path, {
    method: body ? "POST" : "GET", body: body && JSON.stringify(body), signal: AbortSignal.timeout(20000),
    headers: { "X-Device": device, ...(body && { "Content-Type": "application/json" }), ...headers },
  });
  const out = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(typeof out.detail === "string" ? out.detail : "ข้อมูลไม่ครบหรือไม่ถูกต้อง ตรวจแล้วลองใหม่"), { status: res.status });
  return out;
}

let timer;
export function toast(text) {
  document.querySelector("#toast").textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => { document.querySelector("#toast").textContent = ""; }, 5000);
}
