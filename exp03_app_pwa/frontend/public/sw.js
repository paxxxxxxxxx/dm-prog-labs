/* Service Worker（public/sw.js）
 *
 * 四类请求四种策略（对应报告 五、1）：
 *   1. 导航（mode==="navigate"）        → network-first，失败回退缓存的 /index.html（应用壳）
 *   2. 带哈希的静态资源 /assets/*      → cache-first（文件名带 hash，内容不会变；命中即省一次网络）
 *   3. /api/*                          → network-only（绝不进 Cache Storage；离线时返回 503 JSON，写操作交给前端离线队列）
 *   4. 其他（manifest / icons / 扩展） → stale-while-revalidate（先用缓存，后台更新）
 *
 * 缓存名带版本号：升版本后 activate 会删掉旧缓存，这就是「升级缓存版本并刷新」的机制。
 */
const CACHE = "qisi-pwa-v2";
const PRECACHE = ["/", "/index.html", "/manifest.webmanifest", "/icons/icon-192.png", "/icons/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function networkFirst(request, fallbackUrl) {
  try {
    const resp = await fetch(request);
    if (resp && resp.ok) {
      const cache = await caches.open(CACHE);
      cache.put(request, resp.clone());
    }
    return resp;
  } catch (e) {
    const cache = await caches.open(CACHE);
    const hit = (await cache.match(request)) || (fallbackUrl && (await cache.match(fallbackUrl)));
    if (hit) return hit;
    return new Response("离线且无缓存", { status: 503, headers: { "Content-Type": "text/plain;charset=utf-8" } });
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(request);
  if (hit) return hit;
  const resp = await fetch(request);
  if (resp && resp.ok) cache.put(request, resp.clone());
  return resp;
}

async function networkOnly(request) {
  try {
    return await fetch(request);
  } catch (e) {
    return new Response(JSON.stringify({ offline: true, detail: "网络不可用（接口不缓存）" }), {
      status: 503,
      headers: { "Content-Type": "application/json;charset=utf-8" },
    });
  }
}

async function staleWhileRevalidate(request) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(request);
  const fetchAndUpdate = fetch(request)
    .then((resp) => {
      if (resp && resp.ok) cache.put(request, resp.clone());
      return resp;
    })
    .catch(() => hit);
  return hit || fetchAndUpdate;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;                 // 写操作直接放行（由页面走离线队列）
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  if (req.mode === "navigate") {
    event.respondWith(networkFirst(req, "/index.html"));
  } else if (url.pathname.startsWith("/assets/")) {
    event.respondWith(cacheFirst(req));
  } else if (url.pathname.startsWith("/api/")) {
    event.respondWith(networkOnly(req));
  } else {
    event.respondWith(staleWhileRevalidate(req));
  }
});
