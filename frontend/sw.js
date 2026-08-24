/* ── DistriBot Service Worker ──────────────────────────────────────────────
   Estrategia: Cache-first para assets estáticos, Network-first para API.
   Permite instalación como PWA y uso offline básico (shell de la app).
────────────────────────────────────────────────────────────────────────── */

const CACHE_NAME = "distribot-v13";
const SHELL_ASSETS = [
  "/",
  "/login",
  "/static/css/base.css",
  "/static/css/app.css",
  "/static/css/dashboard.css",
  "/static/css/login.css",
  "/static/js/login.js",
  "/static/js/dashboard.js",
  "/static/manifest.json",
];

// ── Instalación: pre-cachea el shell ────────────────────────────────────────
self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(SHELL_ASSETS))
      .then(() => self.skipWaiting())
  );
});

// ── Activación: limpia caches viejos ────────────────────────────────────────
self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

// ── Fetch: Network-first para /api y /auth, Cache-first para el resto ───────
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);

  // Siempre ir a la red para API, auth y admin
  if (url.pathname.startsWith("/api") ||
      url.pathname.startsWith("/auth") ||
      url.pathname.startsWith("/admin")) {
    return; // sin interceptar → comportamiento normal del navegador
  }

  // Network-first para JS y CSS (siempre frescos); cache-first para fuentes e
  // imágenes, que no cambian. El CSS estaba en cache-first y servía la versión
  // anterior tras cada edición, incluso con el CACHE_NAME actualizado.
  if (url.pathname.endsWith(".js") || url.pathname.endsWith(".css")) {
    event.respondWith(
      fetch(event.request).then(response => {
        if (response.ok && url.origin === self.location.origin) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(c => c.put(event.request, clone));
        }
        return response;
      }).catch(() => caches.match(event.request))
    );
    return;
  }

  // Cache-first para el resto (CSS, fonts, imágenes)
  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        if (response.ok && url.origin === self.location.origin) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(c => c.put(event.request, clone));
        }
        return response;
      }).catch(() => cached);
    })
  );
});
