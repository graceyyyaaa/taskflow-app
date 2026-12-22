const CACHE_NAME = "taskflow-static-v1";

const STATIC_FILES = [
  "/style.css",
  "/script.js",
  "/manifest.json",
  "/icons/taskflow-192.png",
  "/icons/taskflow-512.png",
];

// Install service worker and cache static files
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(STATIC_FILES);
    }),
  );

  self.skipWaiting();
});

// Activate service worker and remove old caches
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames
          .filter((name) => name !== CACHE_NAME)
          .map((name) => caches.delete(name)),
      );
    }),
  );

  self.clients.claim();
});

// Cache static files only
self.addEventListener("fetch", (event) => {
  const request = event.request;

  if (request.method !== "GET") {
    return;
  }

  const url = new URL(request.url);

  // Never cache API requests or authenticated pages
  if (
    url.origin !== self.location.origin ||
    url.pathname.startsWith("/api/") ||
    url.pathname.startsWith("/auth/") ||
    url.pathname === "/" ||
    url.pathname === "/logout" ||
    url.pathname === "/login" ||
    url.pathname === "/register"
  ) {
    return;
  }

  if (STATIC_FILES.includes(url.pathname)) {
    event.respondWith(
      caches.match(request).then((cachedResponse) => {
        return cachedResponse || fetch(request);
      }),
    );
  }
});
