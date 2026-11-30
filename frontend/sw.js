/* ASHA Talk Service Worker: caches the app shell for offline use. */
var CACHE_NAME = "asha-talk-shell-v21";
var SHELL_URLS = [
  "/",
  "/index.html",
  "/style.css",
  "/i18n.js",
  "/commands.js",
  "/charts.js",
  "/app.js",
  "/parser.js",
  "/idb.js",
  "/manifest.json",
  "/icon.svg"
];

self.addEventListener("install", function (e) {
  e.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      return Promise.all(
        SHELL_URLS.map(function (url) {
          return fetch(new Request(url, { cache: "reload" })).then(function (resp) {
            if (resp && resp.ok) { return cache.put(url, resp); }
          });
        })
      );
    })
  );
  self.skipWaiting();
});

self.addEventListener("activate", function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(
        keys.map(function (k) {
          if (k !== CACHE_NAME) { return caches.delete(k); }
        })
      );
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener("fetch", function (e) {
  var url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.indexOf("/api/") === 0 || url.pathname === "/healthz") {
    return;
  }
  e.respondWith(
    fetch(e.request)
      .then(function (resp) {
        if (resp && resp.ok) {
          var copy = resp.clone();
          caches.open(CACHE_NAME).then(function (c) { c.put(e.request, copy); });
        }
        return resp;
      })
      .catch(function () {
        return caches.match(e.request).then(function (cached) {
          return cached || caches.match("/index.html");
        });
      })
  );
});

self.addEventListener("notificationclick", function (e) {
  e.notification.close();
  e.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (list) {
      for (var i = 0; i < list.length; i++) {
        if (list[i].focus) { return list[i].focus(); }
      }
      if (self.clients.openWindow) { return self.clients.openWindow("/"); }
    })
  );
});
