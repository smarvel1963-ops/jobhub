/* SAVE AS: sw.js · LOCATION: C:/MarvelApps/jobhub/sw.js
 * Job Hub's own offline worker (scope /jobhub/) - installable, opens offline (your resume, pipeline and saved jobs work with no
 * signal), shows interview and follow-up reminders. The app code is the shared Hub engine in ../dayhub/, cached here too. NETWORK
 * FIRST (same rule as every Hub): online = always the newest files and today's jobs, the cache is only the offline fallback. Updates
 * are announced by ../dayhub/version.json - this file rarely changes. It clears ONLY its own old caches (never another Hub's offline
 * copy), reads its own copy first when offline, and never stores the update check. The job detail shards (jobs/detail_NN.json) are
 * cached as they are opened, not up front.
 * 12/13 (the matching plan, Scott 12/12): a job shared in from another app arrives in the address; this worker moves it behind the "#",
 * which a browser never sends anywhere, so the site never gets what was shared; and the morning alert: an empty message arrives, the matching runs here on the
 * phone (jmAlertRun in ../dayhub/jobmatch.js, the same rules as the app), one line is shown. */
const CACHE = "jobhub-v3";
try { importScripts("../dayhub/jobmatch.js"); } catch (e) { /* not there yet: the alert then just says the list is ready */ }
const SHELL = ["./", "index.html", "manifest.json", "icon-192.png", "icon-512.png", "icon-180.png",
  "../dayhub/styles.css", "../dayhub/jobtiles.css", "../dayhub/jobmatch.css", "../dayhub/features.js", "../dayhub/app.js", "../dayhub/scenes.js", "../dayhub/cruise.js", "../dayhub/shell.js", "../dayhub/trip.js", "../dayhub/ships.js",
  "../dayhub/jobmatch.js", "../dayhub/job.js", "../dayhub/jobkit.js", "../dayhub/jobalert.js", "../dayhub/jobdone.js", "../dayhub/basics.js", "../dayhub/ui.js", "privacy.html", "../dayhub/terms.html"];
self.addEventListener("install", e => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)));
});
self.addEventListener("activate", e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("jobhub-") && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (u.pathname.endsWith("/version.json") && e.request.method === "GET") return;   // the update check is always live and never piles up in the cache
  if (e.request.cache === "reload" && e.request.destination === "") return;   // applyUpdate's fresh fetch: a failure must really fail
  if (u.origin !== location.origin || e.request.method !== "GET") return;   // outside services: always live
  if (e.request.mode === "navigate" && [...u.searchParams.keys()].some(k => /^sh_\w+$/.test(k))) {   // a shared job: nothing after the "?" leaves the phone (jkShareTake in jobkit.js reads it)
    const p = new URLSearchParams(); u.searchParams.forEach((v, k) => { if (/^sh_(title|text|url)$/.test(k)) p.set(k, v.slice(0, 60000)); });
    e.respondWith(Response.redirect(new URL("./#" + ([...p.keys()].length ? p : "sh_text="), self.registration.scope).href, 302));
    return;
  }
  if (e.request.mode === "navigate" && u.searchParams.has("alerts")) {   // the morning alert tapped: the plain page, also with no signal
    e.respondWith(fetch("./").then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r; }).catch(() => caches.open(CACHE).then(c => c.match("./"))));
    return;
  }
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }   // never cache an error page
    return r;
  }).catch(() => caches.open(CACHE).then(c => c.match(e.request, { ignoreSearch: true })).then(r => r || caches.match(e.request, { ignoreSearch: true }))));
});
// The morning alert. The message is empty; whatever goes wrong, one line is always shown (phones require it).
self.addEventListener("push", e => {
  const show = (title, o) => self.registration.showNotification(title, o);
  e.waitUntil(typeof jmAlertRun === "function"
    ? jmAlertRun(self.registration.scope, show).then(w => w && w.off ? self.registration.pushManager.getSubscription().then(s => s && s.unsubscribe()) : null).catch(() => {})
    : show("Today's job list is ready", { body: "Tap to see what fits you.", tag: "jobhub-morning", icon: "icon-192.png", data: { jh: "alerts" } }));
});
// Tapping a reminder opens Job Hub (or brings the open one to the front); tapping the morning alert opens Smart Alerts.
self.addEventListener("notificationclick", e => {
  e.notification.close(); const al = !!(e.notification.data && e.notification.data.jh === "alerts");
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(cs => {
    for (const c of cs) if ("focus" in c && /\/jobhub\/(index\.html)?$/.test(new URL(c.url).pathname)) { if (al) c.postMessage({ jh: "alerts" }); return c.focus(); }
    return self.clients.openWindow(al ? "./?alerts=1" : "./");
  }));
});
