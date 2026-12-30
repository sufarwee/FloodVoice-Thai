// Sufarwee Dunyamat (SufarweeDeDev) — https://github.com/sufarwee — sufarwee@gmail.com
// เปิดแอพและเบอร์ฉุกเฉินได้ตอนไม่มีเน็ต: ใช้เน็ตก่อนเสมอ ถ้าไม่ได้ค่อยใช้ของที่เก็บไว้
const CACHE = "carepin-4";
const SHELL = ["/", "/app.css", "/app.js", "/lib.js", "/icons.svg", "/icon.svg", "/icon-192.png", "/perks.json", "/hospitals.json", "/manifest.webmanifest", "/vendor/leaflet.js", "/vendor/leaflet.css",
  ...["thai", "latin"].flatMap(s => [400, 600, 700].map(w => `/fonts/sarabun-${s}-${w}-normal.woff2`))];
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.startsWith("/api/")) return;
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copy = r.clone(); e.waitUntil(caches.open(CACHE).then(c => c.put(e.request, copy))); }
    return r;
  }).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
self.addEventListener("push", e => {
  const d = e.data?.json() || {};
  e.waitUntil(self.registration.showNotification(d.title || "CarePin", { body: d.body || "", icon: "/icon-192.png", badge: "/icon-192.png", lang: "th", data: "/#alerts" }));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(clients.matchAll({ type: "window" }).then(ws => ws[0] ? ws[0].focus().then(w => w.navigate(e.notification.data)) : clients.openWindow(e.notification.data)));
});
