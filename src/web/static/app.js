// Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps
// https://github.com/sufarwee — sufarwee@gmail.com
import { esc, phrases, icon, ago, km, distance, store, api, toast, uuid } from "/lib.js";

const $ = (s, el = document) => el.querySelector(s);
const panel = $("#panel");
const RANK = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3 };
const SEV = { CRITICAL: "อันตรายมาก", HIGH: "อันตราย", MEDIUM: "ควรระวัง", LOW: "ทราบไว้" };
const ADVICE = {
  flood: "เลี่ยงริมน้ำและถนนต่ำ ย้ายของและปลั๊กไฟขึ้นที่สูง",
  wave: "งดลงเล่นน้ำ เรือเล็กอย่าเพิ่งออกจากฝั่ง",
  fire: "อยู่เหนือลม ปิดหน้าต่าง และเปิดทางให้รถดับเพลิง",
  crash: "เลี่ยงเส้นทางนี้ ถ้าผ่านให้ชะลอและเปิดทางให้รถพยาบาล",
  storm: "อยู่ในอาคาร ห่างต้นไม้ ป้าย และเสาไฟ",
  landslide: "ออกจากเชิงเขาและร่องน้ำ อย่าขับผ่านดินที่ยังไหล",
  road: "ใช้เส้นทางอื่นถ้าทำได้",
  other: "อยู่ห่างจุดเกิดเหตุและรอฟังเจ้าหน้าที่",
  quake: "อยู่ห่างอาคารร้าวและเตรียมรับอาฟเตอร์ช็อก",
  air: "ใส่หน้ากาก N95 และลดเวลาอยู่กลางแจ้ง",
};
const TABS = [["map", "map", "แผนที่"], ["alerts", "pin", "แจ้งเตือน"], ["report", "report", "แจ้งเหตุ"], ["call", "phone", "โทรด่วน"], ["points", "ticket", "แต้ม"]];
const NEEDS = ["เรือพาย/เรือท้องแบน", "น้ำดื่ม", "อาหารแห้ง/ข้าวกล่อง", "ยารักษาโรค/ยาประจำตัว", "นมผงเด็ก/ของใช้เด็กอ่อน", "อพยพผู้ป่วยติดเตียง/คนชรา", "รถพยาบาล"];
const NUMBERS = [["1784", "ภัยพิบัติ ปภ."], ["1669", "คนเจ็บ ป่วยฉุกเฉิน"], ["199", "ไฟไหม้"], ["191", "ตำรวจ เหตุร้าย"], ["1196", "อุบัติเหตุทางน้ำ"],
  ["1193", "ตำรวจทางหลวง"], ["1586", "กรมทางหลวง"], ["1146", "ทางหลวงชนบท"], ["1129", "ไฟฟ้าต่างจังหวัด"], ["1130", "ไฟฟ้ากรุงเทพฯ นนทบุรี สมุทรปราการ"]];

let config = null, data = null, offline = false, filter = "", draft = null, selected = null, pickMap = null, me = null, places = store.get("places", []), at = store.get("at", 0);
let radius = store.get("radius", 10), water = store.get("water", { gauges: [], dams: [] }), hospitals = [];
const here = () => places[at] || null;

// ---------- แผนที่ ----------
const map = L.map("map", { zoomControl: false, preferCanvas: true }).setView([13.2, 101], 6);
const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/";
// ภาพดาวเทียมนอกเมืองมีถึงซูม 18 เกินนั้นขยายจากภาพเดิม
const LAYERS = {
  street: () => [L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, className: "street", attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' })],
  sat: () => [L.tileLayer(`${ESRI}World_Imagery/MapServer/tile/{z}/{y}/{x}`, { maxZoom: 19, maxNativeZoom: 18, attribution: "ภาพดาวเทียม © Esri, Maxar, Earthstar Geographics" }),
    ...["World_Transportation", "World_Boundaries_and_Places"].map(n => L.tileLayer(`${ESRI}Reference/${n}/MapServer/tile/{z}/{y}/{x}`, { maxZoom: 19, maxNativeZoom: 18 }))],
};
/** แผนที่พื้นหลัง ปุ่มสลับดาวเทียม และปุ่มซูม ใช้เหมือนกันทั้งแผนที่หลักและแผนที่ปักหมุด */
function dressMap(m, position) {
  const base = L.layerGroup().addTo(m), button = L.DomUtil.create("button", "basemap");
  button.type = "button";
  const show = () => {
    const sat = store.get("sat", false);
    base.clearLayers(); LAYERS[sat ? "sat" : "street"]().forEach(l => base.addLayer(l));
    button.innerHTML = `${icon("map")}${sat ? "แผนที่ถนน" : "ดาวเทียม"}`;
  };
  L.DomEvent.disableClickPropagation(button);
  button.onclick = () => { store.set("sat", !store.get("sat", false)); show(); };
  const swap = L.control({ position }); swap.onAdd = () => button;
  const zoom = L.control.zoom({ position, zoomInTitle: "ซูมเข้า", zoomOutTitle: "ซูมออก" });
  // Leaflet วางปุ่มมุมล่างจากล่างขึ้นบน
  (position.startsWith("bottom") ? [zoom, swap] : [swap, zoom]).forEach(c => c.addTo(m));
  show();
}
dressMap(map, "bottomright");
map.attributionControl.setPrefix(false);
const layer = L.layerGroup().addTo(map);
const color = h => getComputedStyle(document.documentElement).getPropertyValue(`--${h}`).trim();

// จุดเล็ก: จุดความร้อนมีหลายร้อยจุดและฝุ่นมีเกือบทุกจังหวัด ต้องไม่บังเหตุสำคัญ
/** ชั้นข้อมูลเสริมบนแผนที่ แสดงแทนเหตุเมื่อเลือกจากแถบด้านบน */
const EXTRA = { "@water": ["wave", "ระดับน้ำและเขื่อน"], "@hospital": ["hospital", "โรงพยาบาล"] };
const trend = g => g.rise == null ? "" : g.rise >= 5 ? ` น้ำขึ้น ${g.rise} ซม. ใน 3 ชม.` : g.rise <= -5 ? ` น้ำลง ${-g.rise} ซม. ใน 3 ชม.` : " น้ำทรงตัว";
const bank = g => `${g.over ? "สูงกว่า" : "ต่ำกว่า"}ตลิ่ง ${Math.abs(g.gap).toFixed(1)} ม.`;
const route = (lat, lon) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
// บนมือถือ แผ่นข้อมูลบังครึ่งล่างของแผนที่ กล่องข้อความต้องเลื่อนพ้น
const clear = () => ({ autoPanPaddingTopLeft: [10, 110], autoPanPaddingBottomRight: [10, innerWidth < 900 ? panel.offsetHeight + 10 : 10] });
const popup = (title, ...lines) => `<b>${esc(title)}</b>${lines.filter(Boolean).map(l => `<br>${esc(l)}`).join("")}`;
function drawExtra() {
  if (filter === "@water") {
    for (const g of water.gauges) L.circleMarker([g.lat, g.lon], { radius: g.over || g.near ? 10 : 7, weight: 2, color: "#fff", fillColor: g.over ? "#c5001a" : g.near ? "#ffc400" : g.rise >= 10 ? "#7a3fc2" : "#1668e3", fillOpacity: 1 })
      .bindPopup(popup(g.name, bank(g) + trend(g), g.area, `วัดเมื่อ ${ago(g.at)}`), clear()).addTo(layer);
    for (const d of water.dams) L.marker([d.lat, d.lon], { title: `เขื่อน${d.name}`, icon: L.divIcon({ className: `dam${d.pct >= 100 ? " full" : ""}`, iconSize: null, html: `${d.pct}%` }) })
      .bindPopup(popup(`เขื่อน${d.name}`, `มีน้ำ ${d.pct}% ของความจุ${d.pct >= 100 ? " เต็มแล้ว" : ""}`, d.inflow != null && `น้ำเข้า ${d.inflow} ล้าน ลบ.ม. ต่อวัน`, d.released != null && `ระบายออก ${d.released} ล้าน ลบ.ม. ต่อวัน`, `ข้อมูลวันที่ ${date(new Date(d.at * 1000 + 7 * 3600e3).toISOString().slice(0, 10))}`), clear()).addTo(layer);
  } else for (const [name, lat, lon] of hospitals) L.circleMarker([lat, lon], { radius: 7, weight: 2, color: "#fff", fillColor: "#c5001a", fillOpacity: 1 })
    .bindPopup(`${popup(name)}<br><a target="_blank" rel="noopener" href="${route(lat, lon)}">นำทาง</a>`, clear()).addTo(layer);
}

const isDot = e => e.kind === "sensor" && (e.level === "LOW" || (e.hazard === "air" && filter !== "air"));
/** ซูมไกล: รวมเหตุชนิดเดียวกันที่อยู่ใกล้กันบนจอเป็นหมุดเดียวพร้อมจำนวน คนแจ้งเหตุเข้ามาไม่ถูกรวม */
function grouped(events) {
  const z = map.getZoom(), out = new Map();
  for (const e of events) {
    const q = map.project([e.lat, e.lon], z), size = isDot(e) ? 90 : 64;
    const key = z > 10 || e.kind !== "sensor" ? e.id : `${e.hazard}|${isDot(e)}|${Math.floor(q.x / size)}|${Math.floor(q.y / size)}`;
    out.set(key, [...(out.get(key) || []), e]);
  }
  return [...out.values()];
}

function drawMap() {
  layer.clearLayers();
  if (EXTRA[filter]) drawExtra();
  else for (const g of grouped((data?.events || []).filter(e => !filter || e.hazard === filter))) {
    const e = g.reduce((a, b) => RANK[b.level] < RANK[a.level] ? b : a), many = g.length > 1, dot = isDot(e);
    const spot = many ? [g.reduce((n, x) => n + x.lat, 0) / g.length, g.reduce((n, x) => n + x.lon, 0) / g.length] : [e.lat, e.lon];
    const title = many ? `${config?.hazards[e.hazard]?.label || ""} ${g.length} จุด แตะเพื่อซูมเข้า` : e.title;
    const m = dot && !many
      ? L.circleMarker(spot, { radius: 5, weight: 1, color: "#fff", fillColor: color(e.hazard), fillOpacity: .9 })
      : L.marker(spot, {
        title, alt: title, zIndexOffset: dot ? -1000 : (3 - RANK[e.level]) * 500,
        icon: L.divIcon({ className: `pin h-${e.hazard}${dot ? " few" : ""}${e.need_help ? " help" : ""}`, iconSize: dot ? [28, 28] : [40, 40], html: dot ? g.length : icon(e.need_help ? "help" : e.hazard) + (many ? `<em>${g.length}</em>` : "") }),
      });
    m.on("click", () => many ? map.fitBounds(L.latLngBounds(g.map(x => [x.lat, x.lon])), { padding: [70, 70], maxZoom: 13 }) : openEvent(e.id)).addTo(layer);
  }
  for (const p of places) L.marker([p.lat, p.lon], { interactive: false, zIndexOffset: 5000, icon: L.divIcon({ className: "me", iconSize: [22, 22] }) })
    .bindTooltip(esc(p.name), { permanent: true, direction: "right", offset: [12, 0], className: "home" }).addTo(layer);
}

map.on("zoomend", () => { if (!EXTRA[filter]) drawMap(); });  // ชั้นเสริมไม่รวมหมุด วาดใหม่จะปิดกล่องข้อมูลที่เปิดอยู่

function focusPlace() {
  if (!here()) return;
  map.fitBounds(L.latLng(here().lat, here().lon).toBounds(radius * 2000), { paddingBottomRight: [0, view() === "map" && innerWidth < 900 ? panel.offsetHeight : 0], paddingTopLeft: [0, 50], animate: false });
}

function drawFilters() {
  const kinds = [...new Set((data?.events || []).map(e => e.hazard))].sort((a, b) => Object.keys(config.hazards).indexOf(a) - Object.keys(config.hazards).indexOf(b));
  $("#filters").innerHTML = `<button data-filter="" aria-pressed="${!filter}">ทั้งหมด</button>` +
    kinds.map(k => `<button data-filter="${k}" aria-pressed="${filter === k}">${icon(k)}${esc(config.hazards[k].label)}</button>`).join("") +
    Object.entries(EXTRA).map(([k, [ic, t]]) => `<button data-filter="${k}" aria-pressed="${filter === k}">${icon(ic)}${t}</button>`).join("");
  $("#legend").hidden = filter !== "@water";
}

// ---------- เหตุรอบสถานที่ ----------
function nearby(place) {
  if (!place || !data) return [];
  const list = data.events.map(e => ({ ...e, km: distance(place.lat, place.lon, e.lat, e.lon) }));
  // ฝุ่นเป็นค่าเฉลี่ยทั้งจังหวัด จึงใช้จังหวัดที่ใกล้ที่สุดค่าเดียว ไม่ใช้รัศมี
  const air = list.filter(e => e.hazard === "air" && e.km < 60).sort((a, b) => a.km - b.km)[0];
  // แผ่นดินไหวรู้สึกได้ไกลกว่ารัศมีที่ตั้งไว้มาก
  return list.filter(e => e === air || (e.hazard === "quake" ? e.km < 300 : e.hazard !== "air" && e.km <= radius))
    .sort((a, b) => RANK[a.level] - RANK[b.level] || a.km - b.km);
}

// คาดการณ์ใช้จุดพยากรณ์ที่ใกล้บ้านที่สุด บอกในแอพอย่างเดียว ไม่เด้งเตือน เพราะสัญญาณราวครึ่งหนึ่งไม่เกิดจริง
function outlook(place) {
  const all = data?.outlook || [];
  if (!place || !all.length || Date.now() / 1000 - data.now > 12 * 3600) return null;
  const p = all.reduce((a, b) => distance(place.lat, place.lon, a.lat, a.lon) <= distance(place.lat, place.lon, b.lat, b.lon) ? a : b);
  const say = [], strong = l => l === "HIGH" ? "หนักผิดปกติมาก" : "หนักกว่าปกติ";
  if (p.soon?.level) say.push(`ฝนอาจ${strong(p.soon.level)}ภายใน 3 วัน รวมราว ${p.soon.mm} มม.`);
  else if (p.later?.level) say.push(`ฝนอาจ${strong(p.later.level)}ในอีก 4 ถึง 7 วัน รวมราว ${p.later.mm} มม.`);
  if (p.tide?.level) say.push(`น้ำทะเลหนุนสูง${p.tide.level === "HIGH" ? "มาก" : ""} ${new Date(p.tide.at * 1000).toLocaleString("th-TH", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })} น. ถ้าบ้านอยู่ริมทะเลหรือปากแม่น้ำให้เตรียมตัว`);
  return { province: p.name, say, known: !!p.soon };
}
const aheadHtml = place => {
  const o = outlook(place);
  if (!o || !o.known && !o.say.length) return "";
  return `<h2>7 วันข้างหน้า</h2><div class="pad ahead">${o.say.length ? o.say.map(s => `<p><b>${esc(s)}</b></p>`).join("") : "<p>ยังไม่เห็นสัญญาณฝนหนักผิดปกติ แต่ไม่ได้แปลว่าปลอดภัย</p>"}
    <p class="small">พยากรณ์จากแบบจำลองแถว${esc(o.province)} เทียบกับสถิติของพื้นที่เอง คำเตือนฝนราวครึ่งหนึ่งไม่เกิดจริง ใช้เพื่อเตรียมตัว</p></div>`;
};

function verdict(place) {
  const list = nearby(place), bad = list.filter(e => RANK[e.level] < 2), warn = list.filter(e => e.level === "MEDIUM");
  if (bad.length) return { calm: false, list, title: bad[0].title, away: `ห่าง ${km(bad[0].km)}`, sub: `ห่าง ${km(bad[0].km)}${bad.length > 1 ? ` มีเหตุอันตรายอีก ${bad.length - 1} จุด` : warn.length ? ` มีเรื่องควรระวังอีก ${warn.length} เรื่อง` : ""}`, advice: ADVICE[bad[0].hazard] };
  if (warn.length) return { calm: false, list, brief: warn.length > 1 ? `${warn[0].title} และอีก ${warn.length - 1} เรื่อง` : warn[0].title, title: `ควรระวัง ${warn.length} เรื่องในระยะ ${radius} กม.`, sub: `ใกล้สุด: ${[...warn].sort((a, b) => a.km - b.km)[0].title}`, advice: ADVICE[warn[0].hazard] };
  return { calm: true, list, title: `ไม่พบเหตุอันตรายในระยะ ${radius} กม.`, sub: "จากเครื่องวัดและคนในพื้นที่ ถ้าเห็นอะไรผิดปกติช่วยแจ้งให้คนอื่นรู้", advice: "" };
}

const rowHtml = e => `<li><button class="row" data-open="${esc(e.id)}"><i class="h-${e.hazard}">${icon(e.need_help ? "help" : e.hazard)}</i>
  <span><b>${esc(e.title)}</b>${e.detail ? `<small>${esc(e.detail)}</small>` : ""}<span class="sev ${e.level}">${SEV[e.level]}</span><small>${esc(e.source.split(" (")[0])} ${ago(e.at)}${e.still ? ` มีคนยืนยัน ${e.still} คน` : ""}</small></span>
  <span class="km">${e.km == null ? "" : e.hazard === "air" ? "ทั้งจังหวัด" : km(e.km)}</span></button></li>`;

// จุดเด่นของแอพ: เห็นทุกบ้านพร้อมกัน เช่น ทำงานกรุงเทพฯ แต่ห่วงบ้านแม่ที่เชียงราย
const homesHtml = () => places.length < 2 ? "" : `<h2>บ้านที่ฉันเป็นห่วง</h2><ul class="list">${places.map((p, i) => {
  const o = verdict(p), soon = outlook(p)?.say[0];
  return `<li><button class="row" data-place="${i}" ${i === at ? 'aria-current="true"' : ""}><i class="${o.calm ? "h-other" : o.brief ? "warn" : "h-fire"}">${icon(o.calm ? "ok" : "warning")}</i><span><b>${esc(p.name)}</b><small>${esc(o.brief || [o.title, o.away].filter(Boolean).join(" "))}</small>${soon ? `<small class="soon">${esc(soon)}</small>` : ""}</span><span>${icon("next")}</span></button></li>`;
}).join("")}</ul>`;
const closest = (list, place, n, max) => list.map(x => ({ x, km: distance(place.lat, place.lon, x.lat ?? x[1], x.lon ?? x[2]) })).filter(o => o.km <= max).sort((a, b) => a.km - b.km).slice(0, n);
/** น้ำกับโรงพยาบาลใกล้บ้าน รู้ไว้ก่อนเกิดเหตุ */
function readyHtml(place) {
  const [w] = closest(water.gauges, place, 1, 30), hs = closest(hospitals, place, 2, 60);
  return (w ? `<h2>ระดับน้ำใกล้${esc(place.name)}</h2><ul class="list"><li><button class="row" data-spot="${w.x.id}"><i class="${w.x.over ? "h-fire" : w.x.near ? "warn" : "h-flood"}">${icon("wave")}</i><span><b>${esc(w.x.name)}</b><small>${phrases(bank(w.x) + trend(w.x))}</small><small>${esc(w.x.area)} ${ago(w.x.at)}</small></span><span class="km">${km(w.km)}</span></button></li></ul><p class="note">สถานีวัดที่ใกล้ที่สุด อาจเป็นคนละสายน้ำกับที่ผ่านบ้าน</p>` : "") +
    (hs.length ? `<h2>โรงพยาบาลใกล้${esc(place.name)}</h2><ul class="list">${hs.map(({ x, km: k }) => `<li><a class="row" target="_blank" rel="noopener" href="${route(x[1], x[2])}"><i class="h-other">${icon("hospital")}</i><span><b>${esc(x[0])}</b><small>แตะเพื่อนำทาง</small></span><span class="km">${km(k)}</span></a></li>`).join("")}</ul><p class="note">ระยะเป็นเส้นตรง เจ็บป่วยฉุกเฉินให้โทร 1669 ก่อนเดินทางเอง</p>` : "");
}
const alertBar = () => alerts.push || alerts.email_ok ? `<button class="place pad" data-go="notify">${icon("ok")}<span>เปิดเตือนทุกบ้านอยู่</span><u>ตั้งค่า</u></button>`
  : `<div class="pad"><button class="btn dark wide" data-go="notify">${icon("report")}เตือนฉันเมื่อมีเหตุใกล้บ้าน</button></div>`;

const placeBar = () => `<button class="place" data-go="places">${icon("pin")}<span>${esc(here().name)} ระยะ ${radius} กม.</span><u>เปลี่ยน</u></button>`;

function freshness() {
  if (!data) return "";
  const down = data.sources.filter(s => s.error || !s.ok_at).map(s => s.name);
  return (offline ? `<p class="do">${icon("warning")}ไม่มีเน็ต กำลังแสดงข้อมูลเมื่อ ${ago(data.now)}</p>` : "") +
    (down.length ? `<p class="note">ตอนนี้ดึงข้อมูลไม่ได้: ${esc(down.join(", "))} จึงอาจมีเหตุที่ไม่แสดง</p>` : "");
}

// ---------- หน้าจอ ----------
const views = {
  map() {
    if (selected) return eventHtml();
    if (!here()) return welcome();
    const v = verdict(here());
    return `<div class="verdict ${v.calm ? "calm" : ""}">${placeBar()}<h1>${esc(v.title)}</h1><p>${phrases(v.sub)}</p></div>${freshness()}${homesHtml()}${places.length > 1 && v.list.length ? "<h2>รอบ" + esc(here().name) + "</h2>" : ""}
      <ul class="list">${v.list.slice(0, 2).map(rowHtml).join("")}</ul>${v.list.length > 2 ? `<div class="pad"><button class="btn wide" data-go="alerts">ดูทั้งหมด ${v.list.length} เรื่อง</button></div>` : ""}`;
  },
  alerts() {
    if (selected) return eventHtml();
    if (!here()) return welcome();
    const v = verdict(here());
    return `<div class="verdict ${v.calm ? "calm" : ""}">${placeBar()}<h1>${esc(v.title)}</h1><p>${phrases(v.sub)}</p></div>
      ${v.advice ? `<p class="do">${icon("go")}<span>${phrases(v.advice)}</span></p>` : ""}${freshness()}${homesHtml()}${alertBar()}${places.length > 1 && v.list.length ? `<h2>รอบ${esc(here().name)}</h2>` : ""}
      <ul class="list">${v.list.map(rowHtml).join("")}</ul>${readyHtml(here())}${aheadHtml(here())}
      <div class="pad"><button class="btn wide" data-go="places">${icon("home")}เพิ่มบ้านหรือที่ที่คุณเป็นห่วง</button></div>
      <p class="note">ข้อมูลจากคลังข้อมูลน้ำแห่งชาติ Longdo Traffic/iTIC NASA FIRMS GISTDA Open-Meteo USGS และคนในพื้นที่ ไม่ใช่ประกาศทางการ ให้ฟังเจ้าหน้าที่ในพื้นที่เป็นหลัก</p>`;
  },
  notify() {
    const ios = /iPhone|iPad/.test(navigator.userAgent) && !navigator.standalone;
    return `<div class="bar"><button data-go="alerts" aria-label="กลับ">${icon("back")}</button>เตือนเหตุใกล้บ้าน</div>
      <div class="form"><p style="padding-top:14px">เตือนเมื่อมีน้ำล้นตลิ่ง ฝนหนักมาก คลื่นสูง ไฟไหม้ พายุ ดินถล่ม แผ่นดินไหวแรง หรือฝุ่นอันตราย ในระยะ ${radius} กม. จากทุกบ้านที่ปักไว้ ส่วนรถชนและถนนดูได้ในแอพ ไม่เด้งเตือน</p>
      <p><b>${places.length ? places.map(p => esc(p.name)).join(", ") : "ยังไม่ได้ปักบ้านไหนเลย"}</b></p><button class="link" data-go="places">แก้ไขบ้าน</button>
      <span class="lab">มือถือหรือเบราว์เซอร์เครื่องนี้</span>
      ${ios ? `<p>บน iPhone ให้กดปุ่มแชร์ของ Safari เลือก "เพิ่มไปยังหน้าจอโฮม" แล้วเปิดแอพจากไอคอนนั้น ปุ่มเปิดเตือนจะใช้ได้</p>`
        : !canPush ? `<p>เบราว์เซอร์นี้รับแจ้งเตือนไม่ได้ ต้องเปิดเว็บผ่าน https ด้วย Chrome, Edge, Firefox หรือ Safari</p>`
        : alerts.push ? `<p>เปิดอยู่ เตือนได้แม้ปิดหน้าเว็บ</p><button class="btn wide" style="margin-top:10px" data-pushtest>ลองส่งแจ้งเตือนหาฉัน</button>`
        : `<button class="btn dark wide" data-pushon ${places.length ? "" : "disabled"}>เปิดเตือนเครื่องนี้</button>`}
      <span class="lab">อีเมล</span>
      ${!config.email_on ? `<p>ผู้ดูแลเว็บยังไม่ได้เปิดแจ้งเตือนทางอีเมล</p>` : `<form id="mail">${alerts.email ? `<p style="padding-bottom:8px">${esc(alerts.email)} ${alerts.email_ok ? "รับแจ้งเตือนอยู่" : "รอกดยืนยันจากลิงก์ในอีเมล"}</p>` : ""}
        <input type="email" id="email" aria-label="อีเมล" autocomplete="email" required placeholder="you@example.com"><button class="btn wide" style="margin-top:10px" ${places.length ? "" : "disabled"}>ส่งลิงก์ยืนยัน</button></form>`}
      ${alerts.push || alerts.email ? `<button class="btn wide" style="margin-top:22px" data-alertsoff>ปิดแจ้งเตือนทั้งหมด</button>` : ""}
      <p class="note" style="padding-inline:0">เมื่อเปิดเตือน ชื่อและพิกัดบ้านที่ปักไว้จะเก็บบนเซิร์ฟเวอร์เพื่อใช้เทียบกับเหตุ ปิดเตือนแล้วลบทันที ระบบตรวจทุก 10 นาที อาจช้าหรือไม่ถึงได้ จึงใช้แทนประกาศทางการไม่ได้</p></div>`;
  },
  places() {
    return `<div class="bar"><button data-go="alerts" aria-label="กลับ">${icon("back")}</button>สถานที่ของฉัน</div>
      <div class="form"><span class="lab">เตือนเหตุในระยะ</span><div class="seg four">${[5, 10, 30, 50].map(r => `<button class="chip" data-radius="${r}" aria-pressed="${r === radius}">${r} กม.</button>`).join("")}</div>
      ${places.length ? `<span class="lab">บันทึกไว้แล้ว</span>${places.map((p, i) => `<div class="item"><button data-place="${i}"><b>${esc(p.name)}</b>${i === at ? "กำลังดูที่นี่" : "แตะเพื่อดูเหตุรอบที่นี่"}</button><button class="chip" data-drop="${i}">ลบ</button></div>`).join("")}` : ""}
      <form id="addplace"><label class="lab" for="pname">เพิ่มสถานที่</label><div class="seg" style="padding-bottom:10px">${["บ้านฉัน", "บ้านแม่", "บ้านพ่อ", "บ้านแฟน", "บ้านน้า", "ที่ทำงาน", "โรงเรียนลูก"].filter(n => !places.some(p => p.name === n)).map(n => `<button type="button" class="chip" data-name="${n}">${n}</button>`).join("")}</div><input type="text" id="pname" maxlength="40" placeholder="หรือตั้งชื่อเอง">
      <label class="lab" for="pprov">อยู่จังหวัดไหน</label>${provinceSelect()}
      <span class="lab">เลื่อนแผนที่ให้หมุดตรงจุด</span><div class="pick"><div id="pick"></div>${icon("pin")}</div>
      <div class="two" style="margin-top:12px"><button type="button" class="btn" data-locate="pick">${icon("locate")}ตรงที่ฉันอยู่</button><button class="btn dark">บันทึกสถานที่</button></div></form>
      <p class="note" style="padding-inline:0">${alerts.push || alerts.email ? "เปิดเตือนอยู่ บ้านที่ปักจึงเก็บบนเซิร์ฟเวอร์ด้วย ปิดเตือนเมื่อไรลบทันที" : "สถานที่เก็บไว้ในเครื่องนี้เท่านั้น จนกว่าคุณจะเปิดแจ้งเตือน"}</p></div>`;
  },
  report() {
    if (!draft) return `<h1 class="ask">เห็นแล้ว อย่าเฉย</h1><p style="padding:2px 20px 0">เกิดอะไรขึ้นตรงนี้ พูดหรือพิมพ์สั้นๆ หรือแตะเลือกด้านล่าง</p>
      <form class="say" id="say"><input id="saytext" maxlength="500" aria-label="เล่าเหตุ" placeholder="เช่น รถชนหน้าตลาด" autocomplete="off">${Speech ? `<button type="button" id="mic" aria-label="พูด">${icon("mic")}</button>` : ""}<button class="go">ต่อไป</button></form>
      <div class="grid">${config.reportable.map(h => `<button class="h-${h}" data-hazard="${h}">${esc(config.hazards[h].label)}${icon(h)}</button>`).join("")}</div>`;
    if (draft.done) return doneHtml();
    const h = config.hazards[draft.hazard];
    return `<div class="bar"><button data-reset aria-label="กลับไปเลือกชนิดเหตุ">${icon("back")}</button>แจ้ง${esc(h.label)}</div>
      ${callNow(draft.hazard)}
      <form class="form" id="send"><fieldset><legend>ตอนนี้เป็นยังไง</legend><div class="seg">${Object.entries(h.levels).map(([k, t]) => `<button type="button" class="chip" data-level="${k}" aria-pressed="${draft.level === k}">${esc(t)}</button>`).join("")}</div></fieldset>
      <span class="lab">จุดเกิดเหตุ เลื่อนแผนที่ให้หมุดตรงจุด</span><div class="pick"><div id="pick"></div>${icon("pin")}</div>
      <button type="button" class="btn wide" style="margin-top:10px" data-locate="pick">${icon("locate")}ใช้ตำแหน่งที่ฉันอยู่</button>
      ${here() && !draft.placed ? `<p class="note" id="pinnote" style="padding:8px 0 0">ตอนนี้หมุดอยู่ที่ ${esc(here().name)} ถ้าเหตุอยู่ที่อื่นให้เลื่อนก่อนส่ง</p>` : ""}
      <label class="lab" for="place">จุดสังเกต (ไม่บังคับ)</label><input type="text" id="place" maxlength="200" value="${esc(draft.place)}" placeholder="เช่น หน้าตลาด ปากซอย 5">
      <label class="lab" for="detail">เล่าเพิ่ม (ไม่บังคับ)</label><textarea id="detail" maxlength="1000">${esc(draft.detail)}</textarea>
      <p class="note" style="padding:4px 0 0">ข้อความนี้ทุกคนเห็น อย่าใส่ชื่อหรือเบอร์โทร ยกเว้นเมื่อขอทีมช่วยด้านล่าง</p>
      <label class="toggle"><input type="checkbox" id="help" ${draft.need_help ? "checked" : ""}>ฉันหรือคนตรงนี้ต้องการให้ทีมมาช่วย</label>
      <div id="helpbox" ${draft.need_help ? "" : "hidden"}><span class="lab">ต้องการอะไร</span><div class="seg">${[...new Set([...NEEDS, ...draft.needs])].map(n => `<button type="button" class="chip" data-need="${esc(n)}" aria-pressed="${draft.needs.includes(n)}">${esc(n)}</button>`).join("")}</div>
      <label class="lab" for="headcount">มีกี่คน มีเด็กหรือผู้ป่วยไหม</label><input type="text" id="headcount" maxlength="100" value="${esc(draft.headcount)}">
      <label class="lab" for="contact">เบอร์ติดต่อกลับ</label><input type="tel" id="contact" maxlength="100" value="${esc(draft.contact)}" autocomplete="tel">
      <p class="note" style="padding:8px 0 0">เบอร์และรายละเอียดเห็นเฉพาะทีมกู้ภัยที่ดูแลเว็บนี้ คนทั่วไปเห็นแค่ตำแหน่งโดยประมาณ การส่งที่นี่ไม่แทนการโทร 1784 หรือ 1669</p></div>
      <p class="err" id="err" role="alert"></p><button class="btn main wide" id="submit" style="margin-top:14px">${icon("report")}ส่งแจ้งเหตุ</button></form>`;
  },
  call() {
    return `<h1 class="ask">โทรด่วน</h1><p class="pad" style="padding-top:4px">แตะเพื่อโทร เปิดหน้านี้ได้แม้ไม่มีเน็ต</p>
      <div class="list">${NUMBERS.map(([n, t]) => `<a class="tel" href="tel:${n}"><b>${n}</b><span>${t}</span>${icon("phone")}</a>`).join("")}</div>
      ${here() ? `<h2>บอกตำแหน่งให้เจ้าหน้าที่</h2><p class="pad" style="padding-top:0">${esc(here().name)}<br><b>${here().lat.toFixed(5)}, ${here().lon.toFixed(5)}</b></p><div class="pad" style="padding-top:0"><button class="btn wide" data-sharehere>${icon("share")}ส่งตำแหน่งนี้ให้คนอื่น</button></div>` : ""}
      <p class="note">เป็นทีมกู้ภัยหรือผู้ดูแล <a href="/staff.html">เข้าหน้าทีม</a></p>`;
  },
  points() {
    if (!me) { loadMe(); return `<p class="pad">กำลังโหลดแต้ม</p>`; }
    if (me.error) return `<p class="pad err">${esc(me.error)}</p><div class="pad"><button class="btn wide" data-reload>ลองใหม่</button></div>`;
    const state = r => r.status === "REJECTED" ? "ทีมตรวจแล้วไม่พบเหตุ" : r.verified ? "ยืนยันแล้ว ได้ 10 แต้ม" : r.status === "RESOLVED" ? "เหตุจบแล้ว" : "รอทีมยืนยัน";
    return `<div class="points">แต้มของฉัน<b>${me.points}</b>แจ้งเหตุที่ทีมยืนยันว่าจริงได้ 10 แต้ม ช่วยกดยืนยันเหตุจริงได้ 2 แต้ม</div>
      ${me.mine.length ? `<h2>คูปองของฉัน</h2><div class="list">${me.mine.map(c => `<div class="item"><span><b>${esc(c.title)}</b>${esc(c.provider)} ใช้ได้ถึง ${date(c.expires_on)}<br>${esc(c.how_to_use)}<br><span class="code">${esc(c.code)}</span></span></div>`).join("")}</div>` : ""}
      <h2>แลกคูปอง</h2><div class="list">${me.coupons.length ? me.coupons.map(c => {
        const got = me.mine.some(m => m.id === c.id), no = c.remaining < 1 || me.points < c.cost;
        return `<div class="item"><span><b>${esc(c.title)}</b>${esc(c.provider)} ใช้ได้ถึง ${date(c.expires_on)}<br>${c.remaining ? `เหลือ ${c.remaining} สิทธิ์` : "หมดแล้ว"}</span><button class="btn ${no || got ? "" : "dark"}" data-redeem="${c.id}" ${no || got ? "disabled" : ""}>${got ? "แลกแล้ว" : `${c.cost} แต้ม`}</button></div>`;
      }).join("") : `<p style="padding:8px 0">ตอนนี้ยังไม่มีคูปองให้แลก แต้มที่สะสมไว้ไม่หาย</p>`}</div>
      <h2>สิทธิที่คุณอาจมีอยู่แล้ว</h2><div class="list" id="perks"></div>
      <h2>เหตุที่ฉันแจ้ง</h2><div class="list">${me.reports.length ? me.reports.map(r => `<div class="item"><span><b>${esc(r.title)}</b>${ago(r.at)}${r.team ? ` ทีมที่ดูแล: ${esc(r.team)}` : ""}</span><span class="sev">${state(r)}</span></div>`).join("") : `<p style="padding:8px 0">ยังไม่เคยแจ้ง เห็นเหตุเมื่อไรกดปุ่มแจ้งเหตุสีแดงได้เลย</p>`}</div>
      <p class="note">แต้มผูกกับเครื่องและเบราว์เซอร์นี้ ถ้าล้างข้อมูลเบราว์เซอร์แต้มจะหาย</p>`;
  },
};

const date = d => new Date(d + "T00:00:00").toLocaleDateString("th-TH", { day: "numeric", month: "short", year: "numeric" });
const provinceSelect = () => `<select id="pprov"><option value="">เลือกจังหวัด</option>${Object.keys(config.provinces).map(p => `<option>${esc(p)}</option>`).join("")}</select>`;
const callNow = h => `<div class="callnow"><b>มีคนอยู่ในอันตราย ให้โทรก่อน</b><div>${config.hazards[h].call.map(([n, t]) => `<a href="tel:${n}">${icon("phone")}${n} ${esc(t)}</a>`).join("")}</div></div>`;

const welcome = () => `<div class="pad"><p class="brand">${icon("pin")}<b>CarePin</b><span>เพราะเราไม่เฉย</span></p><h1 style="font-size:25px">ปักหมุดคนที่รัก เตือนภัยคนรอบตัว</h1><p style="padding:4px 0 14px">อยู่ไกลแค่ไหนก็รู้เหตุที่บ้าน ปักบ้านฉัน บ้านแม่ บ้านแฟน แล้วให้เตือนเมื่อมีน้ำท่วม ไฟไหม้ พายุ หรือคลื่นสูงใกล้บ้านไหนก็ได้ ไม่ต้องสมัคร</p>
  <button class="btn dark wide" data-go="places">${icon("home")}ปักบ้านแรก</button><button class="btn wide" style="margin-top:10px" data-locate="here">${icon("locate")}ดูรอบตัวฉันตอนนี้</button>
  <label class="lab" for="pprov">หรือดูทั้งจังหวัด</label>${provinceSelect().replace("<select", '<select data-start style="width:100%;min-height:50px;border:2px solid #7b828e;border-radius:8px;padding:0 12px;background:#fff"')}</div>`;

function eventHtml() {
  const e = data.events.find(x => x.id === selected);
  if (!e) { selected = null; return `<p class="pad">เหตุนี้จบไปแล้ว</p><div class="pad"><button class="btn wide" data-close>กลับ</button></div>`; }
  const dist = here() ? distance(here().lat, here().lon, e.lat, e.lon) : null;
  const voted = store.get("votes", {})[e.id];
  return `<div class="bar"><button data-close aria-label="ปิด">${icon("close")}</button>${esc(config.hazards[e.hazard].label)}</div>
    <div class="pad"><h1 style="font-size:24px">${esc(e.title)}</h1>${e.detail ? `<p>${esc(e.detail)}</p>` : ""}
    <p><span class="sev ${e.level}">${SEV[e.level]}</span>${dist == null || e.hazard === "air" ? "" : ` ห่างจาก${esc(here().name)} ${km(dist)}`}</p>
    <p>${e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.source)}</a>` : esc(e.source)} ${ago(e.at)}${e.verified ? " ทีมกู้ภัยยืนยันแล้ว" : ""}${e.status === "IN_PROGRESS" ? " มีทีมกำลังไป" : ""}</p>
    ${e.kind === "report" && !e.verified && !e.still ? `<p>ยังไม่มีใครยืนยัน ฟังไว้ก่อนอย่าเพิ่งแชร์ต่อ</p>` : ""}</div>
    ${e.kind === "report" ? `<div class="pad" style="padding-top:0"><b>${voted ? "ขอบคุณที่ช่วยยืนยัน" : e.need_help ? "คุณอยู่แถวนั้นและยังเห็นเหตุอยู่ไหม" : "คุณอยู่แถวนั้นไหม ตอนนี้เป็นยังไง"}</b><div class="two" style="margin-top:8px"><button class="btn" data-vote="still" aria-pressed="${voted === "still"}">ยังมีอยู่ (${e.still})</button><button class="btn" data-vote="gone" aria-pressed="${voted === "gone"}">จบแล้ว (${e.gone})</button></div></div>` : ""}
    <div class="pad two" style="padding-top:0"><button class="btn dark" data-share>${icon("share")}ส่งต่อ</button><a class="btn" target="_blank" rel="noopener" href="https://www.google.com/maps?q=${e.lat},${e.lon}">${icon("map")}เปิดแผนที่</a></div>
    ${ADVICE[e.hazard] ? `<p class="do">${icon("go")}<span>${phrases(ADVICE[e.hazard])}</span></p>` : ""}`;
}

function doneHtml() {
  const d = draft.done;
  const head = d === "queued" ? ["เก็บไว้ในเครื่องแล้ว", "ตอนนี้ไม่มีเน็ต จะส่งให้เองเมื่อเน็ตกลับมาและเปิดหน้านี้อยู่ ถ้าอันตรายให้โทรทันที"]
    : d.merged ? ["มีคนแจ้งจุดนี้แล้ว", "เรานับคุณเป็นคนยืนยันเหตุ ช่วยให้ทีมเชื่อถือได้เร็วขึ้น"]
    : draft.need_help ? ["ส่งคำขอความช่วยเหลือแล้ว", "คำขอขึ้นที่หน้าทีมกู้ภัยแล้ว แต่ยังไม่มีทีมรับจนกว่าจะเห็นสถานะในหน้าแต้ม โทรเบอร์ด้านล่างไปด้วย"]
    : ["ขอบคุณที่ไม่เฉย", "แจ้งเหตุแล้ว คนแถวนั้นเห็นบนแผนที่แล้ว ถ้าทีมยืนยันว่าจริงคุณจะได้ 10 แต้ม"];
  return `<div class="pad"><h1 style="font-size:29px;padding-top:14px">${head[0]}</h1><p>${head[1]}</p></div>${callNow(draft.hazard)}
    <div class="pad two"><button class="btn dark" data-sharedraft>${icon("share")}ส่งให้คนอื่น</button><button class="btn" data-finish>ดูบนแผนที่</button></div>`;
}

// ---------- นำทาง ----------
const view = () => { const v = location.hash.slice(1); return views[v] ? v : innerWidth < 900 ? "map" : "alerts"; };
const go = v => { selected = null; if (view() === v) render(); else location.hash = v; };

function render(keepScroll = false) {
  if (!config) return;
  const v = view(), top = panel.scrollTop;
  document.body.dataset.view = v;
  const n = here() ? nearby(here()).filter(e => RANK[e.level] < 2).length : 0;
  $("#nav").innerHTML = TABS.map(([id, ic, t]) => `<button class="tab-${id} ${id === "report" ? "report" : ""}" data-go="${id}" ${v === id || (["places", "notify"].includes(v) && id === "alerts") ? 'aria-current="page"' : ""}>${icon(ic)}${t}${id === "alerts" && n ? `<em aria-label="${n} เหตุอันตราย">${n}</em>` : ""}</button>`).join("");
  $("#filters").hidden = v !== "map" && innerWidth < 900;
  pickMap?.remove(); pickMap = null;
  panel.innerHTML = views[v]();
  panel.scrollTop = keepScroll ? top : 0;
  fitHeadline();
  if ($("#pick")) setupPick(v);
  if (v === "points" && me && !me.error) showPerks();
  document.documentElement.style.setProperty("--sheet", `${v === "map" ? panel.offsetHeight : 0}px`);
  if (v === "map" || innerWidth >= 900) map.invalidateSize();
}

// หัวข้อเหตุอยู่บรรทัดเดียว: ย่อตัวอักษรให้พอดี ต่ำสุด 20px ถ้ายังไม่พอค่อยขึ้นบรรทัดใหม่ตามวลี
function fitHeadline() {
  const h = $(".verdict h1"); if (!h) return;
  h.style.cssText = "white-space:nowrap";
  const max = parseFloat(getComputedStyle(h).fontSize), size = Math.min(max, Math.floor(max * h.clientWidth / h.scrollWidth));
  h.style.fontSize = `${Math.max(20, size)}px`;
  if (size < 20) { h.style.whiteSpace = ""; h.innerHTML = phrases(h.textContent); }
}

function setupPick(v) {
  const p = (v === "report" && draft.lat ? draft : here()) || { lat: 13.75, lon: 100.5 };
  pickMap = L.map("pick", { zoomControl: false, attributionControl: true }).setView([p.lat, p.lon], v === "report" ? 16 : 13);
  dressMap(pickMap, "topright");
  pickMap.attributionControl.setPrefix(false);
  if (v === "report") pickMap.on("moveend", () => { const c = pickMap.getCenter(); draft.lat = c.lat; draft.lon = c.lng; draft.placed = true; $("#pinnote")?.remove(); });
  if (v === "report" && !draft.placed && !draft.guessed) autoLocate();
}

async function showPerks() {
  try {
    const list = await (await fetch("/perks.json")).json();
    if ($("#perks")) $("#perks").innerHTML = list.map(p => `<a class="item" style="color:inherit;text-decoration:none" target="_blank" rel="noopener" href="${esc(p.url)}"><span><b>${esc(p.title)}</b>${esc(p.detail)}</span>${icon("next")}</a>`).join("");
  } catch { $("#perks")?.previousElementSibling.remove(); }
}

async function loadMe() {
  try { me = await api("/api/me"); } catch (e) { me = { error: e.message }; }
  if (view() === "points") render();
}

function openEvent(id) {
  selected = id;
  const v = view();
  if (v !== "map" && v !== "alerts") location.hash = innerWidth < 900 ? "map" : "alerts"; else render();
  const e = data.events.find(x => x.id === id);
  if (e && (view() === "map" || innerWidth >= 900)) {
    map.setView([e.lat, e.lon], Math.max(map.getZoom(), 13), { animate: false });
    if (innerWidth < 900) map.panBy([0, panel.offsetHeight / 2 - 20], { animate: false });
  }
}

// ถ้าเคยอนุญาตตำแหน่งแล้ว ย้ายหมุดไปที่ปัจจุบันให้เอง เพราะสถานที่ที่บันทึกไว้อาจเก่า
async function autoLocate() {
  try { if ((await navigator.permissions.query({ name: "geolocation" })).state === "granted") locate("pick"); } catch { /* เบราว์เซอร์เก่า ให้กดปุ่มเอง */ }
}

function locate(target) {
  const fail = msg => toast(msg);
  if (!navigator.geolocation || !isSecureContext) return fail("เครื่องนี้หาตำแหน่งไม่ได้ เลือกจังหวัดหรือเลื่อนหมุดแทน");
  toast("กำลังหาตำแหน่ง");
  navigator.geolocation.getCurrentPosition(({ coords: c }) => {
    toast("");
    if (target === "pick") return pickMap?.setView([c.latitude, c.longitude], 17);
    savePlace({ name: "ที่ฉันอยู่", lat: c.latitude, lon: c.longitude });
  }, e => fail(e.code === 1 ? "ยังไม่ได้อนุญาตตำแหน่ง เลือกจังหวัดหรือเลื่อนหมุดแทนได้" : "หาตำแหน่งไม่เจอ ลองใหม่หรือเลื่อนหมุดแทน"), { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
}

function savePlace(p) {
  const i = places.findIndex(x => x.name === p.name);
  if (i >= 0) { places[i] = p; at = i; } else { places.push(p); at = places.length - 1; }
  store.set("places", places); store.set("at", at);
  homesChanged();
  drawMap();
  go(view() === "places" ? "alerts" : view());
  requestAnimationFrame(focusPlace);
}

// ---------- แจ้งเตือน ----------
const canPush = isSecureContext && "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
let alerts = store.get("alerts", { push: false, email: "", email_ok: false });
const setAlerts = a => { alerts = a; store.set("alerts", a); };
const syncAlerts = extra => api("/api/alerts", { places, radius, ...extra }).then(setAlerts);
// แก้บ้านหรือระยะแล้วต้องบอกเซิร์ฟเวอร์ ไม่อย่างนั้นจะเตือนบ้านเก่า
const homesChanged = () => { if (alerts.push || alerts.email) syncAlerts().catch(() => toast("บันทึกบ้านสำหรับแจ้งเตือนไม่สำเร็จ เปิดหน้านี้ใหม่ตอนมีเน็ต")); };

async function pushOn() {
  if (await Notification.requestPermission() !== "granted") return toast("เบราว์เซอร์ปิดแจ้งเตือนไว้ เปิดในการตั้งค่าของเว็บนี้ก่อน");
  const reg = await navigator.serviceWorker.ready;
  await (await reg.pushManager.getSubscription())?.unsubscribe();
  const raw = atob(config.push_key.replace(/-/g, "+").replace(/_/g, "/"));
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Uint8Array.from(raw, c => c.charCodeAt(0)) });
  const { endpoint, keys } = sub.toJSON();
  await syncAlerts({ push: { endpoint, keys } });
  await api("/api/alerts/test", {});
}

// ---------- แจ้งเหตุ ----------
const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
const newDraft = o => { draft = { id: uuid(), hazard: "other", level: "MEDIUM", detail: "", place: "", need_help: false, needs: [], headcount: "", contact: "", lat: here()?.lat, lon: here()?.lon, ...o }; };

async function understand(text) {
  if (text.trim().length < 3) return toast("เล่าสั้นๆ ว่าเกิดอะไรขึ้น หรือแตะเลือกชนิดเหตุ");
  try {
    const r = await api("/api/parse", { text });
    const c = r.province && config.provinces[r.province];
    // ถ้าขอความช่วยเหลือ ข้อความเต็มไปถึงทีมเท่านั้น จึงเก็บไว้ทั้งประโยค
    newDraft({ hazard: r.hazard, level: r.level, need_help: r.need_help, needs: r.needs, headcount: r.headcount, contact: r.contact, detail: text });
    if (c && (!here() || distance(here().lat, here().lon, c[0], c[1]) > 80)) { draft.lat = c[0]; draft.lon = c[1]; draft.guessed = true; }
  } catch { newDraft({ detail: text }); toast("แยกชนิดเหตุให้ไม่ได้ ตรวจและเลือกเองด้านล่าง"); }
  render();
}

function listen() {
  const r = new Speech(), mic = $("#mic");
  r.lang = "th-TH"; r.interimResults = true;
  let text = "";
  r.onstart = () => { mic.classList.add("on"); toast("พูดได้เลย"); };
  r.onresult = e => { text = [...e.results].map(x => x[0].transcript).join(""); if ($("#saytext")) $("#saytext").value = text; };
  r.onerror = e => { if (e.error !== "aborted") toast(e.error === "not-allowed" ? "ยังไม่ได้อนุญาตไมโครโฟน พิมพ์แทนได้" : "ฟังไม่ชัด ลองพูดใหม่หรือพิมพ์แทน"); };
  r.onend = () => { mic.classList.remove("on"); if (text) { toast(""); understand(text); } };
  r.start();
}

function readForm() {
  for (const k of ["place", "detail", "headcount", "contact"]) if ($(`#${k}`)) draft[k] = $(`#${k}`).value;
  if ($("#help")) draft.need_help = $("#help").checked;
}

const payload = d => ({ hazard: d.hazard, level: d.level, lat: d.lat, lon: d.lon, detail: d.detail, place: d.place, need_help: d.need_help, client_id: d.id,
  needs: d.need_help ? d.needs : [], headcount: d.need_help ? d.headcount : "", contact: d.need_help ? d.contact : "" });

async function send() {
  readForm();
  const err = t => { $("#err").textContent = t; $("#err").scrollIntoView({ block: "center" }); };
  // ไม่มีสถานที่และยังไม่ได้ขยับหมุด = หมุดอยู่ค่าเริ่มต้นที่กรุงเทพฯ ส่งไปจะพาทีมไปผิดที่
  if (!here() && !draft.placed) return err("ยังไม่ได้บอกจุดเกิดเหตุ กดใช้ตำแหน่งที่ฉันอยู่ หรือเลื่อนแผนที่ให้หมุดตรงจุด");
  if (draft.need_help && !draft.contact.trim()) return err("ใส่เบอร์ติดต่อกลับ ทีมจะได้โทรหาคุณได้");
  const c = pickMap.getCenter(); draft.lat = c.lat; draft.lon = c.lng;
  $("#submit").disabled = true; $("#submit").textContent = "กำลังส่ง";
  try {
    draft.done = await api("/api/reports", payload(draft));
  } catch (e) {
    if (e.status) { $("#submit").disabled = false; $("#submit").innerHTML = icon("report") + "ส่งแจ้งเหตุ"; return err(e.message); }
    store.set("queue", [...store.get("queue", []).filter(q => q.client_id !== draft.id), payload(draft)]);
    draft.done = "queued";
  }
  me = null;
  render();
  refresh();
}

let flushing = false;
async function flushQueue() {
  if (flushing) return;
  flushing = true;
  for (const q of store.get("queue", [])) {
    try { await api("/api/reports", q); toast("ส่งเหตุที่ค้างไว้แล้ว"); }
    catch (e) {
      if (!e.status || e.status === 429 || e.status >= 500) break;  // ลองใหม่รอบหน้า ห้ามทิ้งรายงาน
      toast(`เหตุที่ค้างไว้ส่งไม่ได้: ${e.message}`);
    }
    store.set("queue", store.get("queue", []).filter(x => x.client_id !== q.client_id));
  }
  flushing = false;
}

async function share(text, url) {
  try {
    if (navigator.share) await navigator.share({ text, url });
    else { await navigator.clipboard.writeText(`${text}\n${url}`); toast("คัดลอกข้อความแล้ว วางใน LINE ได้เลย"); }
  } catch (e) { if (e.name !== "AbortError") toast("ส่งต่อไม่ได้ ลองถ่ายหน้าจอแทน"); }
}
const mapLink = (lat, lon) => `https://www.google.com/maps?q=${lat.toFixed(5)},${lon.toFixed(5)}`;

// ---------- ข้อมูล ----------
let waterAt = 0;
async function loadExtra() {
  if (!hospitals.length) try { hospitals = await (await fetch("/hospitals.json")).json(); } catch { /* ไม่มีเน็ต ลองใหม่รอบหน้า */ }
  if (Date.now() - waterAt > 600000) try { water = await api("/api/water"); waterAt = Date.now(); store.set("water", water); } catch { /* ใช้ค่าเดิม มีเวลาวัดกำกับ */ }
  water.gauges = water.gauges.filter(g => Date.now() / 1000 - g.at < 6 * 3600);
}
async function refresh() {
  try {
    data = await api("/api/events"); offline = false; store.set("last", data);
    flushQueue();
  } catch { data = data || store.get("last", null); offline = true; }
  await loadExtra();
  drawFilters(); drawMap();
  // อย่าวาดทับตอนคนกำลังกรอกฟอร์ม
  if (["map", "alerts"].includes(view())) render(true);
}

document.addEventListener("click", async ev => {
  const b = ev.target.closest("button,a"); if (!b) return;
  const d = b.dataset;
  if ("go" in d) { if (d.go === "report" && draft?.done) draft = null; if (d.go === "points") me = null; go(d.go); }
  else if ("filter" in d) { filter = d.filter; map.closePopup(); drawFilters(); drawMap(); }
  else if ("open" in d) openEvent(d.open);
  else if ("spot" in d) {
    const g = water.gauges.find(x => x.id === +d.spot); filter = "@water"; drawFilters(); drawMap();
    if (innerWidth < 900) { location.hash = "map"; render(); }
    map.setView([g.lat, g.lon], 12, { animate: false });
    if (innerWidth < 900) map.panBy([0, panel.offsetHeight / 2 - 90], { animate: false });
    L.popup({ autoPan: false }).setLatLng([g.lat, g.lon]).setContent(popup(g.name, bank(g) + trend(g), g.area, `วัดเมื่อ ${ago(g.at)}`)).openOn(map);
  }
  else if ("close" in d) { selected = null; render(); }
  else if ("locate" in d) locate(d.locate);
  else if ("place" in d) { at = +d.place; store.set("at", at); drawMap(); focusPlace(); go("alerts"); }
  else if ("drop" in d) { places.splice(+d.drop, 1); at = Math.max(0, at - (+d.drop <= at ? 1 : 0)); store.set("places", places); store.set("at", at); homesChanged(); drawMap(); render(); }
  else if ("pushon" in d || "pushtest" in d || "alertsoff" in d) {
    b.disabled = true;
    try {
      if ("pushon" in d) await pushOn();
      else if ("pushtest" in d) { await api("/api/alerts/test", {}); toast("ส่งแล้ว ดูที่แถบแจ้งเตือนของเครื่อง"); }
      else {
        setAlerts(await api("/api/alerts/off", {}));
        if (canPush) await (await (await navigator.serviceWorker.getRegistration())?.pushManager.getSubscription())?.unsubscribe();
        toast("ปิดแจ้งเตือนและลบข้อมูลบ้านบนเซิร์ฟเวอร์แล้ว");
      }
    } catch (e) { toast(e.status ? e.message : "ทำไม่สำเร็จ เช็กเน็ตแล้วลองใหม่"); }
    render();
  }
  else if ("name" in d) { $("#pname").value = d.name; b.parentNode.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); }
  else if ("radius" in d) { radius = +d.radius; store.set("radius", radius); homesChanged(); focusPlace(); render(true); }
  else if ("hazard" in d) { newDraft({ hazard: d.hazard }); render(); }
  else if ("reset" in d) { draft = null; render(); }
  else if ("level" in d) { draft.level = d.level; b.parentNode.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); }
  else if ("need" in d) { const on = !draft.needs.includes(d.need); draft.needs = on ? [...draft.needs, d.need] : draft.needs.filter(n => n !== d.need); b.setAttribute("aria-pressed", on); }
  else if (b.id === "mic") listen();
  else if ("finish" in d) { const id = draft.done.case?.id; draft = null; if (id && data?.events.some(e => e.id === id)) { selected = id; location.hash = innerWidth < 900 ? "map" : "alerts"; openEvent(id); } else go("map"); }
  else if ("share" in d) { const e = data.events.find(x => x.id === selected); share(`${e.title}${e.detail ? ` ${e.detail}` : ""} (${e.source} ${ago(e.at)})`, mapLink(e.lat, e.lon)); }
  else if ("sharedraft" in d) share(`แจ้ง${config.hazards[draft.hazard].label}: ${config.hazards[draft.hazard].levels[draft.level]}${draft.place ? ` ที่ ${draft.place}` : ""}`, mapLink(draft.lat, draft.lon));
  else if ("sharehere" in d) share(`ตำแหน่งของฉัน: ${here().name}`, mapLink(here().lat, here().lon));
  else if ("reload" in d) { me = null; render(); }
  else if ("vote" in d) {
    try {
      await api(`/api/reports/${data.events.find(e => e.id === selected).case_id}/vote`, { vote: d.vote });
      store.set("votes", { ...store.get("votes", {}), [selected]: d.vote }); await refresh();
    } catch (e) { toast(e.message); }
  }
  else if ("redeem" in d) {
    b.disabled = true;
    try { await api(`/api/coupons/${d.redeem}/redeem`, {}); toast("แลกแล้ว ดูโค้ดด้านบน"); } catch (e) { toast(e.message); }
    me = null; render();
  }
});
document.addEventListener("submit", ev => {
  ev.preventDefault();
  if (ev.target.id === "say") understand($("#saytext").value);
  if (ev.target.id === "send") send();
  if (ev.target.id === "mail") syncAlerts({ email: $("#email").value.trim() }).then(() => { toast("ส่งลิงก์ไปที่อีเมลแล้ว กดยืนยันเพื่อเริ่มรับ"); render(); }).catch(e => toast(e.message));
  if (ev.target.id === "addplace") {
    const name = $("#pname").value.trim() || $("#pprov").value;
    if (!name) { toast("ตั้งชื่อสถานที่ก่อน"); return $("#pname").focus(); }
    const c = pickMap.getCenter(); savePlace({ name, lat: c.lat, lon: c.lng });
  }
});
document.addEventListener("change", ev => {
  if (ev.target.id === "help") { draft.need_help = ev.target.checked; $("#helpbox").hidden = !draft.need_help; }
  if (ev.target.id === "pprov" && ev.target.value) {
    const [lat, lon] = config.provinces[ev.target.value];
    if ("start" in ev.target.dataset) { radius = 30; store.set("radius", 30); savePlace({ name: ev.target.value, lat, lon }); } else pickMap.setView([lat, lon], 12);
  }
});
addEventListener("hashchange", () => render());
addEventListener("online", refresh);
matchMedia("(min-width:900px)").addEventListener("change", () => render());
addEventListener("resize", fitHeadline);
document.fonts.ready.then(fitHeadline);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });

try { config = await api("/api/config"); store.set("config", config); } catch { config = store.get("config", null); }
if (config) {
  await refresh();
  render(); focusPlace();
  api("/api/alerts").then(a => { setAlerts(a); if (view() === "alerts") render(true); }).catch(() => {});
  setInterval(() => { if (!document.hidden) refresh(); }, 60000);
} else panel.innerHTML = `<div class="pad"><h1>เปิดข้อมูลไม่ได้</h1><p>เช็กเน็ตแล้วเปิดใหม่ ถ้ามีเหตุด่วนโทร <a href="tel:1784">1784</a> หรือ <a href="tel:1669">1669</a></p></div>`;
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
