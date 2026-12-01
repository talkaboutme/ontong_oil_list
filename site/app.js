import {
  sortStations, effectivePrice, formatPrice, formatDistance, orNone, navLinks, installMode, shouldAsk,
} from './lib.js';

const CITY_HALL = { lat: 36.3504, lng: 127.3845 };
const PAGE_URL = location.origin + location.pathname.replace(/index\.html$/, '');
const IS_ANDROID = /Android/i.test(navigator.userAgent);
const $ = (id) => document.getElementById(id);

const state = { stations: [], meta: {}, origin: null, mode: 'distance', map: null, pins: new Map(), selected: null };

// ---------- 데이터 ----------
async function loadData() {
  const res = await fetch('data/stations.json', { cache: 'no-cache' });
  if (!res.ok) throw new Error(`데이터 ${res.status}`);
  const data = await res.json();
  state.stations = data.stations || [];
  state.meta = data.meta || {};
  const day = (iso) => (iso ? iso.slice(0, 16).replace('T', ' ') : '알 수 없음');
  $('source').textContent = `가격: ${state.meta.source_prices || '오피넷(한국석유공사)'} · ${day(state.meta.prices_at)} 기준 / `
    + `제휴 정보: ${state.meta.source_partners || '온통대전 앱'} · ${day(state.meta.partners_scanned_at)} 수집`;
}

// ---------- 위치 ----------
function locate() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(null);
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve(null),
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 },
    );
  });
}

// ---------- 지도 ----------
function priceLabel(s) {
  const p = s.prices?.[state.mode === 'diesel' ? 'diesel' : 'gasoline'];
  return p == null ? s.name.slice(0, 6) : formatPrice(p).replace('원', '');
}

function initMap(center) {
  if (!window.kakao?.maps) {
    $('map').innerHTML = '<p class="empty">지도를 불러오지 못했어요. 목록은 그대로 쓸 수 있어요.</p>';
    return;
  }
  const { maps } = window.kakao;
  state.map = new maps.Map($('map'), { center: new maps.LatLng(center.lat, center.lng), level: 7 });
  if (state.origin) {
    const me = document.createElement('div');
    me.className = 'me';
    new maps.CustomOverlay({ position: new maps.LatLng(state.origin.lat, state.origin.lng), content: me, zIndex: 3 }).setMap(state.map);
  }
  for (const s of state.stations) {
    const el = document.createElement('div');
    el.className = 'pin';
    el.addEventListener('click', () => select(s, false));
    const ov = new maps.CustomOverlay({ position: new maps.LatLng(s.lat, s.lng), content: el, yAnchor: 1 });
    ov.setMap(state.map);
    state.pins.set(s.id, el);
  }
  refreshPins();
  if (!state.origin && state.stations.length && maps.LatLngBounds) {  // 내 위치를 모르면 대전 전체가 보이게
    const bounds = new maps.LatLngBounds();
    for (const s of state.stations) bounds.extend(new maps.LatLng(s.lat, s.lng));
    state.map.setBounds(bounds);
  }
}

function refreshPins() {
  for (const s of state.stations) {
    const el = state.pins.get(s.id);
    if (!el) continue;
    el.textContent = priceLabel(s);
    const key = state.mode === 'diesel' ? 'diesel' : 'gasoline';
    el.classList.toggle('none', s.prices?.[key] == null);
    el.classList.toggle('on', state.selected === s.id);
  }
}

// ---------- 목록 ----------
function render() {
  const rate = state.meta.cashback_rate ?? 0;
  const rows = sortStations(state.stations, state.mode, state.origin);
  const list = $('list');
  list.textContent = '';
  if (!rows.length) {
    list.innerHTML = '<li class="empty">표시할 주유소가 없어요.</li>';
    return;
  }
  for (const s of rows) {
    const li = document.createElement('li');
    li.className = 'item';
    li.tabIndex = 0;
    const g = s.prices?.gasoline;
    const d = s.prices?.diesel;
    const l = s.prices?.lpg;
    const shown = [['휘발유', g], ['경유', d]].filter(([, p]) => p != null);
    if (!shown.length && l != null) shown.push(['LPG', l]);
    const prices = shown.map(([k, p]) => `${k} <span class="price">${formatPrice(p)}</span>`).join(' · ');
    const cb = shown.map(([k, p]) => `${k} ${formatPrice(effectivePrice(p, rate))}`).join(' · ');
    li.innerHTML = `<span class="name"></span><span class="dist">${formatDistance(s.distance)}</span>`
      + `<span class="meta">${prices || '가격 정보 없음'}</span>`
      + (cb ? `<span class="meta cb">캐시백 ${rate}% 적용 시 ${cb}</span>` : '');
    li.querySelector('.name').textContent = s.name;
    li.addEventListener('click', () => select(s, true));
    li.addEventListener('keydown', (e) => { if (e.key === 'Enter') select(s, true); });
    list.appendChild(li);
  }
}

function setMode(mode) {
  state.mode = mode;
  for (const b of document.querySelectorAll('.chips button')) b.setAttribute('aria-pressed', String(b.dataset.mode === mode));
  render();
  refreshPins();
}

// ---------- 상세 ----------
function select(s, pan) {
  state.selected = s.id;
  refreshPins();
  if (pan && state.map) state.map.panTo(new window.kakao.maps.LatLng(s.lat, s.lng));
  const rate = state.meta.cashback_rate ?? 0;
  $('sheet-name').textContent = s.name;
  $('sheet-badge').textContent = `온통대전 캐시백 ${rate}%`;
  const rows = [['휘발유', s.prices?.gasoline], ['경유', s.prices?.diesel]];
  if (s.prices?.lpg != null) rows.push(['LPG', s.prices.lpg]);
  $('sheet-prices').innerHTML = '<tr><th></th><td>판매가</td><td class="cb">캐시백 적용</td></tr>'
    + rows.map(([k, p]) => `<tr><th>${k}</th><td>${formatPrice(p)}</td><td class="cb">${p == null ? '-' : formatPrice(effectivePrice(p, rate))}</td></tr>`).join('');
  $('sheet-address').textContent = orNone(s.address);
  const phone = orNone(s.phone);
  $('sheet-phone').innerHTML = '';
  if (phone === '없음') $('sheet-phone').textContent = phone;
  else {
    const a = document.createElement('a');
    a.href = `tel:${phone.replace(/[^\d+]/g, '')}`;
    a.textContent = phone;
    $('sheet-phone').appendChild(a);
  }
  const links = navLinks(s, PAGE_URL, IS_ANDROID);
  for (const app of ['naver', 'kakao', 'tmap']) {
    const a = $(`nav-${app}`);
    a.href = links[app].primary;
    a.onclick = (e) => {
      if (IS_ANDROID) return; // intent URL이 앱이 없을 때 알아서 대체 주소로 간다
      e.preventDefault();
      openWithFallback(links[app].primary, links[app].fallback);
    };
  }
  $('sheet').hidden = false;
}

function openWithFallback(appUrl, fallback) {
  const started = Date.now();
  const timer = setTimeout(() => {
    if (!document.hidden && Date.now() - started < 2500 && fallback) location.href = fallback;
  }, 1500);
  document.addEventListener('visibilitychange', () => clearTimeout(timer), { once: true });
  location.href = appUrl;
}

function closeSheet() {
  $('sheet').hidden = true;
  state.selected = null;
  refreshPins();
}

// ---------- 공유 ----------
async function share() {
  const data = { title: '온통대전 캐시백 주유소', text: '온통대전 캐시백 되는 주유소를 가까운 순·최저가 순으로', url: PAGE_URL };
  try {
    if (navigator.share) return await navigator.share(data);
    await navigator.clipboard.writeText(PAGE_URL);
    toast('주소를 복사했어요. 카톡이나 문자에 붙여 넣으세요.');
  } catch (e) {
    if (e?.name !== 'AbortError') toast(PAGE_URL);
  }
}

function toast(msg) {
  const t = $('toast');
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { t.hidden = true; }, 2800);
}

// ---------- 홈 화면에 추가 ----------
let deferredPrompt = null;
const store = {
  get: (k) => { try { return Number(localStorage.getItem(k)) || null; } catch { return null; } },
  set: (k, v) => { try { localStorage.setItem(k, String(v)); } catch { /* 저장 불가 환경 */ } },
};

function showInstall() {
  const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  const mode = installMode(navigator.userAgent, standalone, !!deferredPrompt);
  if (mode === 'installed' || mode === 'none' || !shouldAsk(store.get('installDismissed'), Date.now())) return;
  const hint = $('install-hint');
  const ok = $('install-ok');
  if (mode === 'ios') {
    hint.textContent = 'Safari 아래쪽 공유 버튼을 누른 뒤 \'홈 화면에 추가\'를 선택해 주세요.';
    ok.textContent = '알겠어요';
  } else if (mode === 'inapp') {
    hint.textContent = '이 앱 안에서는 추가할 수 없어요. 크롬이나 삼성 인터넷 같은 브라우저로 열어 주세요.';
    ok.textContent = '브라우저로 열기';
  } else {
    hint.textContent = '앱처럼 아이콘으로 바로 열 수 있어요.';
    ok.textContent = '추가';
  }
  ok.onclick = async () => {
    if (mode === 'prompt' && deferredPrompt) {
      deferredPrompt.prompt();
      await deferredPrompt.userChoice.catch(() => null);
      deferredPrompt = null;
    } else if (mode === 'inapp' && /KAKAOTALK/i.test(navigator.userAgent)) {
      location.href = `kakaotalk://web/openExternal?url=${encodeURIComponent(PAGE_URL)}`;
    }
    $('install').hidden = true;
  };
  $('install-later').onclick = () => {
    store.set('installDismissed', Date.now());
    $('install').hidden = true;
  };
  $('install').hidden = false;
}

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredPrompt = e;
  showInstall();
});

// ---------- 시작 ----------
async function start() {
  for (const b of document.querySelectorAll('.chips button')) b.addEventListener('click', () => setMode(b.dataset.mode));
  $('share').addEventListener('click', share);
  $('sheet-close').addEventListener('click', closeSheet);
  $('sheet').addEventListener('click', (e) => { if (e.target === $('sheet')) closeSheet(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeSheet(); });

  const [origin] = await Promise.all([locate(), loadData().catch((e) => {
    $('list').innerHTML = `<li class="empty">주유소 정보를 불러오지 못했어요. (${e.message})</li>`;
  })]);
  state.origin = origin;
  if (!origin) {
    $('notice').textContent = '위치 권한이 없어 대전시청 기준으로 보여 드려요. 거리순을 쓰려면 위치 권한을 허용해 주세요.';
    $('notice').hidden = false;
  }
  setMode(origin ? 'distance' : 'gasoline');
  const center = origin || CITY_HALL;
  if (window.kakao?.maps?.load) window.kakao.maps.load(() => initMap(center));
  else initMap(center);
  setTimeout(showInstall, 1200);

  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
}

start();
