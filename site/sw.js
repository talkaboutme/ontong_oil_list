// 화면 틀은 미리 저장해 두고(오프라인), 우리 사이트 파일은 늘 서버에 새 판인지 물어 받는다.
// GitHub Pages는 10분 캐시를 걸어 두므로 cache: 'no-cache'로 확인해야 배포 직후 옛 app.js가 섞이지 않는다.
const VERSION = 'v21';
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

// 서버에서 새로 받아 저장한다. 주소가 옮겨져 리다이렉트를 따라간 응답이면 저장하지 않고
// 진짜 리다이렉트로 바꿔 돌려준다 — 페이지 이동 요청에 따라간 응답을 그대로 주면 크롬이 ERR_FAILED를 낸다.
function fresh(req) {
  return fetch(req.url, { cache: 'no-cache' }).then((res) => {
    if (res.redirected) return Response.redirect(res.url, 301);
    const copy = res.clone();
    caches.open(VERSION).then((c) => c.put(req, copy));
    return res;
  });
}

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return; // 지도·광고는 그대로
  if (url.pathname.endsWith('/data/stations.json')) {
    e.respondWith(fresh(e.request).catch(() => caches.match(e.request)));
    return;
  }
  e.respondWith(fresh(e.request).catch(() => caches.match(e.request).then((r) => r || caches.match('index.html'))));
});
