/**
 * sw.js — TERMINAL ARCADE 离线壳 Service Worker。
 *
 * 职责边界：只缓存启动所需应用壳与静态资源，不承载游戏规则。
 * 策略：应用壳 install 预缓存；同源 GET 静态资源 cache-first，未命中再联网并回写缓存；
 * 导航请求离线时回退到 arcade.html。旧版本缓存激活时清理。
 */
const CACHE_NAME = "arcade-shell-v1";
// 保留上一版壳缓存用于回滚；发版 bumped CACHE_NAME 后，旧名在此白名单内不被清掉。
const PREV_CACHE = CACHE_NAME + "-prev";

const APP_SHELL = [
  "./arcade.html",
  "./offline.html",
  "./catalog.json",
  "./latest.json",
  "./manifest.webmanifest",
  "./css/theme-crt.css",
  "./js/arcade-core.js",
  "./js/arcade-app.js",
  "./img/icon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== CACHE_NAME && k !== PREV_CACHE).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // 导航请求：优先网络，失败回退本地壳，再不行给离线提示页。
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .catch(() => caches.match("./arcade.html"))
        .catch(() => caches.match("./offline.html"))
    );
    return;
  }

  // 静态资源：cache-first，未命中联网后回写。
  event.respondWith(
    caches.match(request).then((cached) => {
      if (cached) return cached;
      return fetch(request).then((response) => {
        if (response && response.ok && url.origin === self.location.origin) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      });
    })
  );
});
