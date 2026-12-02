// 화면 틀은 미리 저장해 두고(오프라인), 우리 사이트 파일은 늘 서버에 새 판인지 물어 받는다.
// GitHub Pages는 10분 캐시를 걸어 두므로 cache: 'no-cache'로 확인해야 배포 직후 옛 app.js가 섞이지 않는다.
const VERSION = 'v11';
const SHELL = ['./', 'index.html', 'app.js', 'lib.js', 'style.css', 'manifest.webmanifest',
  'icons/icon-192.png', 'icons/icon-512.png', 'about.html', 'privacy.html'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return; // 지도·광고는 그대로
  if (url.pathname.endsWith('/data/stations.json')) {
    e.respondWith(fetch(e.request.url, { cache: 'no-cache' }).then((res) => {
      const copy = res.clone();
      caches.open(VERSION).then((c) => c.put(e.request, copy));
      return res;
    }).catch(() => caches.match(e.request)));
    return;
  }
  e.respondWith(fetch(e.request.url, { cache: 'no-cache' }).then((res) => {
    const copy = res.clone();
    caches.open(VERSION).then((c) => c.put(e.request, copy));
    return res;
  }).catch(() => caches.match(e.request).then((r) => r || caches.match('index.html'))));
});
