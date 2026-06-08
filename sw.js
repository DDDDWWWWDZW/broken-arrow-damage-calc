// 断箭 载具伤害计算器 — Service Worker
// 离线缓存 + 自动更新

const CACHE_NAME = 'ba-calc-v2';
const FILES_TO_CACHE = [
  './',
  'index.html',
  'manifest.json',
  'icon-192.png',
  'icon-512.png',
];

// ── 安装：预缓存所有文件 ──
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(FILES_TO_CACHE).catch((err) => {
        // 某个文件缺失（比如图标还没生成）不阻塞安装
        console.warn('SW: cache addAll partial fail', err);
      });
    })
  );
  // 立即激活，不等待旧 SW
  self.skipWaiting();
});

// ── 激活：清理旧版本缓存 ──
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
      );
    })
  );
  // 让新 SW 立即接管所有页面
  self.clients.claim();
});

// ── 请求拦截：缓存优先，网络回退 ──
self.addEventListener('fetch', (event) => {
  event.respondWith(
    caches.match(event.request).then((cached) => {
      // 缓存命中 → 直接返回
      if (cached) return cached;

      // 未命中 → 网络请求 → 成功后加入缓存
      return fetch(event.request).then((response) => {
        if (!response || response.status !== 200 || response.type !== 'basic') {
          return response;
        }
        const clone = response.clone();
        caches.open(CACHE_NAME).then((cache) => {
          cache.put(event.request, clone);
        });
        return response;
      }).catch(() => {
        // 网络也失败 → 对于 HTML 请求返回缓存中的 index（离线回退）
        if (event.request.mode === 'navigate') {
          return caches.match('index.html');
        }
      });
    })
  );
});
