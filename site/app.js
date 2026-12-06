import {
  track, sortStations, effectivePrice, formatPrice, formatDistance, orNone, navLinks, installMode, shouldAsk,
  pinLabel, focusBox, sellsFuel, FUELS, telHref, sheetStop, locationStatus, installHelp, anchorInsets, onLateLocation, locateWithRetry, geoErrorText,
} from './lib.js';

const CITY_HALL = { lat: 36.3504, lng: 127.3845 };
const PAGE_URL = location.origin + location.pathname.replace(/index\.html$/, '');
const IS_ANDROID = /Android/i.test(navigator.userAgent);
const $ = (id) => document.getElementById(id);
let pinTapAt = 0;

// 마지막으로 고른 기름 종류를 기억 (경유차면 다음에도 경유로)
function savedFuel() {
  try {
    const f = localStorage.getItem('fuel');
    return ['gasoline', 'diesel', 'premium', 'lpg'].includes(f) ? f : 'gasoline';
  } catch {
    return 'gasoline';
  }
}

const state = {
  stations: [], meta: {}, origin: null, mode: 'price', fuel: savedFuel(),
  map: null, pins: new Map(), items: new Map(), selected: null, me: null,
  mapTouched: false, modeTouched: false, geoError: null,
};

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
// 결과: {pos: {lat, lng}} 또는 {error: 1 권한 거부 | 2 위치 알 수 없음 | 3 시간 초과 | 'unsupported'}
// 30초 안에 못 찾으면 기다리지 않고 '시간 초과'로 돌려준다. 그 뒤에라도 위치가 오면(권한 창을 늦게 눌렀을 때 등) onLate로 알려 준다.
const GEO_DEADLINE = 30000;
async function locate(onLate) {
  if (!navigator.geolocation) return { error: 'unsupported' };
  geoStatus(true);
  const search = locateWithRetry((opts) => new Promise((ok, no) => navigator.geolocation.getCurrentPosition(
    (p) => ok({ lat: p.coords.latitude, lng: p.coords.longitude }),
    (e) => no({ code: e.code }),
    opts,
  )));
  let timedOut = false;
  const timer = new Promise((ok) => setTimeout(() => { timedOut = true; ok({ error: 3 }); }, GEO_DEADLINE));
  const r = await Promise.race([search, timer]);
  geoStatus(false);
  if (timedOut && onLate) search.then((late) => { if (late.pos) { state.geoError = null; onLate(late.pos); } });
  state.geoError = r.pos ? null : r.error;
  return r;
}

// 내 위치 버튼 옆 '내 위치 찾는 중…' (화면을 막지 않는 안내)
function geoStatus(on) {
  $('geo-status').hidden = !on;
  $('locate').classList.toggle('on', on);
}

const GEO_SHORT = { 1: '위치 권한이 막혀 있어', 2: '기기 위치 서비스가 꺼져 있어', 3: '위치를 찾지 못해' };

// ---------- 지도 ----------
function loadingText(text) {
  $('map-loading-text').textContent = text;
}

function loadingDone() {
  $('map-loading').classList.add('done');
}

function initMap(center) {
  if (!window.kakao?.maps) {
    $('map').innerHTML = '<p class="empty">지도를 불러오지 못했어요. 목록은 그대로 쓸 수 있어요.</p>';
    loadingDone();
    return;
  }
  const { maps } = window.kakao;
  loadingText('지도를 그리는 중…');
  const start = state.origin || center; // 위치가 지도보다 먼저 왔으면 내 위치에서 시작
  state.map = new maps.Map($('map'), { center: new maps.LatLng(start.lat, start.lng), level: state.origin ? 6 : 7 });
  maps.event.addListener(state.map, 'tilesloaded', loadingDone); // 지도 그림이 다 그려지면 로딩 표시를 걷는다
  setTimeout(loadingDone, 6000); // 혹시 신호가 안 와도 6초 뒤에는 걷는다
  showMe();
  // 지도 빈 곳을 누르면 목록 칸을 가장 작게 (네이버 지도처럼 지도를 넓게 보기).
  // 지도 라이브러리의 click은 터치·마우스 환경에 따라 안 오기도 해서 화면 요소의 눌림을 직접 본다. 끌어서 옮긴 건 제외
  const mapEl = $('map');
  let down = null;
  mapEl.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; state.mapTouched = true; });
  mapEl.addEventListener('click', (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 8) return;
    if (e.target.closest?.('.pin, .me') || performance.now() - pinTapAt < 400) return;
    if (sheetH > SHEET_MIN) animateSheet(SHEET_MIN);
  });
  for (const s of state.stations) {
    const el = document.createElement('div');
    el.className = 'pin';
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      pinTapAt = performance.now();
      select(s, 'map');
    });
    // 핀 글자·크기가 나중에 바뀌어도 어긋나지 않게 기준점은 왼쪽 위(0,0)로 두고 CSS로 가운데를 맞춘다
    const ov = new maps.CustomOverlay({ position: new maps.LatLng(s.lat, s.lng), content: el, xAnchor: 0, yAnchor: 0, zIndex: 1 });
    ov.setMap(state.map);
    state.pins.set(s.id, { el, ov });
  }
  refreshPins();
  const picked = state.stations.find((s) => s.id === state.selected);
  if (picked) focusMap(picked);
  else if (!state.origin && state.stations.length && maps.LatLngBounds) {  // 내 위치를 모르면 대전 전체가 보이게
    const bounds = new maps.LatLngBounds();
    for (const s of state.stations) bounds.extend(new maps.LatLng(s.lat, s.lng));
    state.map.setBounds(bounds);
  }
}

function showMe() {
  if (!state.map || !state.origin) return;
  const { maps } = window.kakao;
  const pos = new maps.LatLng(state.origin.lat, state.origin.lng);
  if (state.me) return state.me.setPosition(pos);
  const el = document.createElement('div');
  el.className = 'me';
  state.me = new maps.CustomOverlay({ position: pos, content: el, zIndex: 3 });
  state.me.setMap(state.map);
}

function applyOrigin(o) {
  const first = !state.origin;
  state.origin = o;
  $('notice').hidden = true;
  showMe();
  if (first) setMode('distance');
  else render();
}

function dropOrigin() {
  state.origin = null;
  if (state.me) state.me.setMap(null);
  state.me = null;
  showNotice();
  if (state.mode === 'distance') setMode('price');
  else render();
}

function showNotice() {
  $('notice').textContent = locOff()
    ? '위치 사용이 꺼져 있어 대전시청 기준으로 보여 드려요. 오른쪽 위 설정(⚙)에서 켤 수 있어요.'
    : `${GEO_SHORT[state.geoError] || '내 위치를 받지 못해'} 대전시청 기준으로 보여 드려요. 오른쪽 위 설정(⚙)에서 이유와 해결 방법을 볼 수 있어요.`;
  $('notice').hidden = false;
}

// 내 위치 버튼: 누르는 것 자체가 위치를 쓰겠다는 뜻이므로 꺼 두었어도 다시 켜고, 지도를 내 위치로
async function goToMe() {
  store.set(LOC_OFF, 0);
  const { pos: o, error } = await locate(centerOnMe);
  if (!o) {
    showNotice();
    return toast(geoErrorText(error));
  }
  centerOnMe(o);
}

function centerOnMe(o) {
  applyOrigin(o);
  if (state.map) {
    const { maps } = window.kakao;
    const c = new maps.LatLng(o.lat, o.lng);
    state.map.setCenter(c);
    if (state.map.getLevel() > 5) state.map.setLevel(5, { anchor: c });
  }
}

function refreshPins() {
  for (const s of state.stations) {
    const pin = state.pins.get(s.id);
    if (!pin) continue;
    const on = state.selected === s.id;
    pin.el.style.display = sellsFuel(s, state.fuel) || on ? '' : 'none'; // 고른 기름을 파는 곳만
    pin.el.textContent = pinLabel(s, state.fuel);
    pin.el.classList.toggle('none', s.prices?.[state.fuel] == null);
    pin.el.classList.toggle('on', on);
    pin.ov.setZIndex(on ? 10 : 1);
  }
}

// 고른 주유소를 지도 한가운데로. 내 위치가 있으면 둘 다 보이게 축척을 맞춘다.
function focusMap(s) {
  if (!state.map) return;
  const { maps } = window.kakao;
  const { center, points } = focusBox(s, state.origin);
  const c = new maps.LatLng(center.lat, center.lng);
  if (points) {
    const bounds = new maps.LatLngBounds();
    for (const p of points) bounds.extend(new maps.LatLng(p.lat, p.lng));
    state.map.setBounds(bounds, 48, 48, 48, 48);
  }
  state.map.setCenter(c);
  const level = state.map.getLevel();
  if (points && level < 4) state.map.setLevel(4, { anchor: c });  // 너무 가까우면 조금 넓게
  else if (!points && level > 6) state.map.setLevel(6, { anchor: c });  // 너무 멀리서 보고 있었으면 가까이
  // 축척 변경이 한 박자 늦게 끝나는 경우가 있어 다음 프레임에 한 번 더 가운데로
  requestAnimationFrame(() => state.map.setCenter(c));
}

// ---------- 목록 ----------
function priceLine(s) {
  const rate = state.meta.cashback_rate ?? 0;
  const f = state.fuel;
  const p = s.prices?.[f];
  const main = p == null
    ? `<span class="meta">${FUELS[f]} 가격 정보 없음</span>`
    : `<span class="meta">${FUELS[f]} <span class="price">${formatPrice(p)}</span>`
      + ` <span class="cb">→ 캐시백 ${rate}% 적용 <b>${formatPrice(effectivePrice(p, rate))}</b></span></span>`;
  const others = Object.keys(FUELS).filter((k) => k !== f && s.prices?.[k] != null)
    .map((k) => `${FUELS[k]} ${formatPrice(s.prices[k])}`).join(' · ');
  return main + (others ? `<span class="meta other">${others}</span>` : '');
}

function render() {
  const selling = state.stations.filter((s) => sellsFuel(s, state.fuel)); // 고른 기름을 파는 곳만
  const rows = sortStations(selling, state.mode === 'price' ? state.fuel : 'distance', state.origin);
  const list = $('list');
  list.textContent = '';
  state.items.clear();
  if (!rows.length) {
    list.innerHTML = `<li class="empty">${FUELS[state.fuel]} 가격이 있는 캐시백 주유소가 아직 없어요. 다음 기름값 갱신 때 채워져요.</li>`;
    return;
  }
  for (const s of rows) {
    const li = document.createElement('li');
    li.className = 'item';
    li.tabIndex = 0;
    li.innerHTML = `<span class="name"></span><span class="dist">${formatDistance(s.distance)}</span>${priceLine(s)}`;
    li.querySelector('.name').textContent = s.name;
    li.addEventListener('click', () => select(s, 'list'));
    li.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target === li) select(s, 'list'); });
    if (state.selected === s.id) {
      li.classList.add('on');
      li.appendChild(detailEl(s));
    }
    list.appendChild(li);
    state.items.set(s.id, { li, s });
  }
}

function syncControls() {
  for (const b of document.querySelectorAll('.chips button')) b.setAttribute('aria-pressed', String(b.dataset.mode === state.mode));
  for (const b of document.querySelectorAll('.fuel button')) b.setAttribute('aria-pressed', String(b.dataset.fuel === state.fuel));
  $('price-chip').textContent = `${FUELS[state.fuel]} 최저가`;
}

function setMode(mode) {
  state.mode = mode;
  syncControls();
  render();
  refreshPins();
  $('panel').scrollTop = 0;
}

// 지도 위 기름 종류 스위치: 핀 가격, 목록(그 기름을 파는 곳만), 최저가 정렬 기준이 함께 바뀐다
function setFuel(fuel) {
  state.fuel = fuel;
  try { localStorage.setItem('fuel', fuel); } catch { /* 저장 못 해도 이번 화면에선 동작 */ }
  const picked = state.stations.find((s) => s.id === state.selected);
  if (picked && !sellsFuel(picked, fuel)) state.selected = null; // 그 기름을 안 파는 곳을 골라 두었으면 풀기
  syncControls();
  render();
  refreshPins();
  $('panel').scrollTop = 0;
}

// ---------- 고르기 (지도·목록 어느 쪽에서든 같은 주유소가 함께 선택) ----------
function select(s, from) {
  if (from === 'list' && state.selected === s.id) return deselect(); // 펼친 항목을 다시 누르면 접기
  const prev = state.items.get(state.selected);
  if (prev) {
    prev.li.classList.remove('on');
    prev.li.querySelector('.detail')?.remove();
  }
  state.selected = s.id;
  refreshPins();
  setSheet(sheetMax());  // 상세가 보이게 목록 칸을 절반까지 올린 뒤
  focusMap(s);           // 남은 지도 한가운데에 주유소
  const cur = state.items.get(s.id);
  if (cur) {
    cur.li.classList.add('on');
    cur.li.appendChild(detailEl(s));
    cur.li.scrollIntoView({ block: from === 'map' ? 'start' : 'nearest', behavior: 'smooth' });
  }
}

function deselect() {
  const prev = state.items.get(state.selected);
  if (prev) {
    prev.li.classList.remove('on');
    prev.li.querySelector('.detail')?.remove();
  }
  state.selected = null;
  refreshPins();
}

function detailEl(s) {
  const rate = state.meta.cashback_rate ?? 0;
  const box = document.createElement('div');
  box.className = 'detail';
  box.addEventListener('click', (e) => e.stopPropagation());
  let rows = Object.entries(FUELS).filter(([k]) => s.prices?.[k] != null).map(([k, label]) => [label, s.prices[k]]);
  if (!rows.length) rows = [[FUELS[state.fuel], null]];
  box.innerHTML = `<table class="prices"><tr><th></th><td>판매가</td><td class="cb">캐시백 ${rate}% 적용</td></tr>`
    + rows.map(([k, p]) => `<tr><th>${k}</th><td>${formatPrice(p)}</td><td class="cb">${p == null ? '-' : formatPrice(effectivePrice(p, rate))}</td></tr>`).join('')
    + '</table><dl class="info"><dt>주소</dt><dd class="addr"></dd><dt>전화</dt><dd class="tel"></dd></dl>'
    + '<p class="nav-label">길안내 앱으로 보내기</p><div class="nav">'
    + '<a class="nav-btn naver" data-app="naver" href="#">네이버지도</a>'
    + '<a class="nav-btn kakao" data-app="kakao" href="#">카카오맵</a>'
    + '<a class="nav-btn tmap" data-app="tmap" href="#">티맵</a></div>';
  // 주소: 주소를 누르거나 옆 '복사'를 누르면 복사 (길안내 앱에 붙여 넣기용)
  const addr = box.querySelector('.addr');
  if (s.address) {
    const text = document.createElement('button');
    text.type = 'button';
    text.className = 'addr-text';
    text.textContent = s.address;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'copy-btn';
    btn.textContent = '복사';
    const copy = async () => {
      track(window, 'copy_address');
      const ok = await copyText(s.address);
      toast(ok ? '주소를 복사했어요. 길안내 앱 검색창에 붙여 넣으세요.' : '복사하지 못했어요. 주소를 길게 눌러 복사해 주세요.');
    };
    text.addEventListener('click', copy);
    btn.addEventListener('click', copy);
    addr.append(text, btn);
  } else addr.textContent = '없음';
  // 전화: 누르면 전화 앱으로
  const tel = box.querySelector('.tel');
  const href = telHref(s.phone);
  if (href) {
    const a = document.createElement('a');
    a.className = 'call-btn';
    a.href = href;
    a.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1L6.6 10.8Z"/></svg>';
    a.append(` ${s.phone} 전화 걸기`);
    a.addEventListener('click', () => track(window, 'call'));
    tel.appendChild(a);
  } else tel.textContent = '없음';
  const links = navLinks(s, PAGE_URL, IS_ANDROID);
  for (const a of box.querySelectorAll('.nav-btn')) {
    const link = links[a.dataset.app];
    a.href = link.primary;
    a.addEventListener('click', (e) => {
      track(window, 'navigate', { app: a.dataset.app });
      if (IS_ANDROID) return; // intent URL이 앱이 없을 때 알아서 대체 주소로 간다
      e.preventDefault();
      openWithFallback(link.primary, link.fallback);
    });
  }
  return box;
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch { /* 권한·구형 브라우저면 아래 방법으로 */ }
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  ta.remove();
  return ok;
}

function openWithFallback(appUrl, fallback) {
  const started = Date.now();
  const timer = setTimeout(() => {
    if (!document.hidden && Date.now() - started < 2500 && fallback) location.href = fallback;
  }, 1500);
  document.addEventListener('visibilitychange', () => clearTimeout(timer), { once: true });
  location.href = appUrl;
}

// ---------- 목록 칸(아래 시트): 끌어서 크기 조절, 화면 절반까지 ----------
const SHEET_MIN = 150;
const sheetMax = () => Math.max(SHEET_MIN + 60, Math.round(window.innerHeight * 0.5));
let sheetH = 0;

function setSheet(h) {
  const next = Math.round(Math.min(sheetMax(), Math.max(SHEET_MIN, h)));
  if (next === sheetH) return;
  sheetH = next;
  const center = state.map?.getCenter();
  $('main').style.setProperty('--sheet-h', `${sheetH}px`);
  if (state.map) {  // 지도 칸이 줄거나 늘어도 보던 곳이 가운데 그대로
    state.map.relayout();
    state.map.setCenter(center);
  }
}

function animateSheet(to) {
  const from = sheetH;
  const t0 = performance.now();
  const step = (t) => {
    const k = Math.min(1, (t - t0) / 220);
    setSheet(from + (to - from) * (1 - (1 - k) ** 3));
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function initSheet() {
  setSheet(Math.round(window.innerHeight * 0.34));
  const head = $('sheet-head');
  let drag = null;
  let lastDragEnd = 0;
  const move = (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    if (!drag.moved && Math.abs(e.clientY - drag.y) < 6) return;
    drag.moved = true;
    drag.samples.push([e.clientY, e.timeStamp]);
    if (drag.samples.length > 5) drag.samples.shift();
    setSheet(drag.h + (drag.y - e.clientY));
  };
  const end = (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const d = drag;
    drag = null;
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', end);
    window.removeEventListener('pointercancel', end);
    if (!d.moved) return; // 칩이나 손잡이를 누른 것
    lastDragEnd = performance.now();
    const [y0, t0] = d.samples[0];
    const v = (y0 - e.clientY) / Math.max(1, e.timeStamp - t0); // 위로 +
    animateSheet(sheetStop(sheetH, v, SHEET_MIN, sheetMax()));
  };
  // 목록 칸 머리(손잡이·정렬 칩 줄)를 끌어 크기 조절. 손가락이 머리 밖으로 나가도 계속 따라가게 window에서 받는다
  head.addEventListener('pointerdown', (e) => {
    drag = { id: e.pointerId, y: e.clientY, h: sheetH, moved: false, samples: [[e.clientY, e.timeStamp]] };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
  });
  // 손잡이를 톡 누르면 최소 ↔ 절반
  $('grip').addEventListener('click', () => {
    if (performance.now() - lastDragEnd < 300) return; // 끌기를 마친 손을 뗀 것
    animateSheet(sheetH < (SHEET_MIN + sheetMax()) / 2 ? sheetMax() : SHEET_MIN);
  });
  window.addEventListener('resize', () => setSheet(sheetH));
  initPullDown();
}

// 목록을 맨 위까지 올린 상태에서 아래로 당기면 목록 칸이 내려간다 (터치 화면)
function initPullDown() {
  const panel = $('panel');
  let t = null;
  panel.addEventListener('touchstart', (e) => {
    if (e.touches.length !== 1) return;
    const y = e.touches[0].clientY;
    t = { y, h: sheetH, active: false, samples: [[y, e.timeStamp]] };
  }, { passive: true });
  panel.addEventListener('touchmove', (e) => {
    if (!t) return;
    const y = e.touches[0].clientY;
    if (!t.active) {
      const dy = y - t.y;
      if (panel.scrollTop <= 0 && dy > 6) Object.assign(t, { active: true, y, h: sheetH, samples: [[y, e.timeStamp]] });
      else if (Math.abs(dy) > 6) { t = null; return; } // 보통 스크롤
      else return;
    }
    e.preventDefault();
    t.samples.push([y, e.timeStamp]);
    if (t.samples.length > 5) t.samples.shift();
    setSheet(t.h - (y - t.y));
  }, { passive: false });
  const end = (e) => {
    if (!t) return;
    const d = t;
    t = null;
    if (!d.active) return;
    const [y0, t0] = d.samples[0];
    const y = e.changedTouches[0]?.clientY ?? y0;
    const v = (y0 - y) / Math.max(1, e.timeStamp - t0);
    animateSheet(sheetStop(sheetH, v, SHEET_MIN, sheetMax()));
  };
  panel.addEventListener('touchend', end);
  panel.addEventListener('touchcancel', end);
}

// ---------- 구글 자동 앵커 광고: 위나 아래 끝에 뜨면 지도·목록을 그만큼 비켜 준다 ----------
function watchAnchorAds() {
  if (!document.querySelector('script[src*="adsbygoogle"]')) return;
  let queued = false;
  let last = '';
  const update = () => {
    queued = false;
    const rects = [...document.querySelectorAll('ins.adsbygoogle')]
      .filter((el) => getComputedStyle(el).position === 'fixed')
      .map((el) => el.getBoundingClientRect());
    const { top, bottom } = anchorInsets(rects, window.innerHeight);
    const key = `${top}/${bottom}`;
    if (key === last) return;
    last = key;
    document.documentElement.style.setProperty('--anchor-top', `${top}px`);
    document.documentElement.style.setProperty('--anchor-bottom', `${bottom}px`);
    const keep = sheetH;
    sheetH = 0;
    setSheet(keep); // 지도 칸 크기 다시 맞추기
  };
  const queue = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
  new MutationObserver(queue).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'data-anchor-status'] });
  window.addEventListener('resize', queue);
}

// ---------- 공유 ----------
async function share() {
  track(window, 'share');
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

const LOC_OFF = 'locationOff';
const locOff = () => store.get(LOC_OFF) === 1;

function currentInstallMode() {
  const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  return installMode(navigator.userAgent, standalone, !!deferredPrompt);
}

// 홈 화면에 추가 실행 (첫 화면 안내와 설정에서 같이 씀)
async function doInstall(mode) {
  track(window, 'install_click', { mode });
  if (mode === 'prompt' && deferredPrompt) {
    deferredPrompt.prompt();
    await deferredPrompt.userChoice.catch(() => null);
    deferredPrompt = null;
  } else if (mode === 'inapp') {
    if (/KAKAOTALK/i.test(navigator.userAgent)) location.href = `kakaotalk://web/openExternal?url=${encodeURIComponent(PAGE_URL)}`;
    else toast('오른쪽 위 메뉴에서 \'다른 브라우저로 열기\'를 눌러 주세요.');
  }
}

function showInstall() {
  const mode = currentInstallMode();
  if (mode === 'installed' || mode === 'none' || !shouldAsk(store.get('installDismissed'), Date.now())) return;
  const help = installHelp(mode);
  $('install-hint').textContent = help.hint;
  const ok = $('install-ok');
  ok.textContent = help.button || '알겠어요';
  ok.onclick = async () => {
    await doInstall(mode);
    $('install').hidden = true;
  };
  $('install-later').onclick = () => {
    store.set('installDismissed', Date.now());
    $('install').hidden = true;
  };
  $('install').hidden = false;
}

// ---------- 설정 ----------
async function permissionState() {
  try {
    return (await navigator.permissions.query({ name: 'geolocation' })).state;
  } catch {
    return undefined;
  }
}

const LOC_TEXT = {
  on: ['허용됨 — 거리순으로 볼 수 있어요.', false],
  off: ['꺼져 있어요. 켜면 위치 권한을 물어봐요.', false],
  ask: ['아직 허용하지 않았어요. 켜면 위치 권한을 물어봐요.', false],
  blocked: ['브라우저에서 위치 권한이 막혀 있어요. 주소창의 자물쇠(사이트 정보) 또는 브라우저 설정 > 사이트 설정 > 위치에서 이 사이트를 허용으로 바꿔 주세요.', true],
};

async function refreshSettings() {
  const status = locationStatus(locOff(), await permissionState());
  const on = status === 'on' || (!locOff() && !!state.origin);
  $('loc-toggle').setAttribute('aria-checked', String(on));
  let [text, warn] = LOC_TEXT[on ? 'on' : status];
  if (!on && !locOff() && state.geoError) [text, warn] = [geoErrorText(state.geoError), true]; // 실제로 실패한 이유를 그대로
  $('loc-status').textContent = text;
  $('loc-status').classList.toggle('warn', warn);
  const help = installHelp(currentInstallMode());
  $('inst-hint').textContent = help.hint;
  $('inst-btn').hidden = !help.button;
  $('inst-btn').textContent = help.button || '';
}

async function toggleLocation() {
  const turnOn = $('loc-toggle').getAttribute('aria-checked') !== 'true';
  if (!turnOn) {
    store.set(LOC_OFF, 1);
    dropOrigin();
    toast('위치 사용을 껐어요.');
    return refreshSettings();
  }
  store.set(LOC_OFF, 0);
  $('loc-toggle').setAttribute('aria-checked', 'true');
  $('loc-status').textContent = '내 위치를 찾는 중…';
  $('loc-status').classList.remove('warn');
  const { pos: o, error } = await locate((late) => { applyOrigin(late); refreshSettings(); });
  if (o) {
    applyOrigin(o);
    toast('위치 사용을 켰어요. 가까운 순으로 보여 드려요.');
  } else {
    showNotice();
    toast(geoErrorText(error));
  }
  refreshSettings();
}

function openSettings() {
  refreshSettings();
  $('settings').hidden = false;
  $('settings-close').focus();
}

function closeSettings() {
  $('settings').hidden = true;
}

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredPrompt = e;
  showInstall();
  if (!$('settings').hidden) refreshSettings();
});
window.addEventListener('appinstalled', () => {
  $('install').hidden = true;
  toast('홈 화면에 추가했어요.');
  if (!$('settings').hidden) refreshSettings();
});

// ---------- 시작 ----------
// 처음 들어올 때 받은 내 위치 반영: 사용자가 이미 지도를 움직였거나 정렬을 바꿨으면 그 선택을 존중
function applyStartLocation(o) {
  const first = !state.origin;
  state.origin = o;
  $('notice').hidden = true;
  showMe();
  const follow = onLateLocation(state);
  if (first && follow.distance) setMode('distance');
  else render();
  if (follow.recenter && state.map) {
    const c = new window.kakao.maps.LatLng(o.lat, o.lng);
    state.map.setCenter(c);
    state.map.setLevel(6, { anchor: c });
  }
}

async function start() {
  for (const b of document.querySelectorAll('.chips button')) b.addEventListener('click', () => { state.modeTouched = true; setMode(b.dataset.mode); });
  $('share').addEventListener('click', share);
  for (const b of document.querySelectorAll('.fuel button')) b.addEventListener('click', () => { track(window, 'fuel_switch', { fuel: b.dataset.fuel }); setFuel(b.dataset.fuel); });
  $('locate').addEventListener('click', goToMe);
  initSheet();
  watchAnchorAds();
  $('settings-btn').addEventListener('click', openSettings);
  $('settings-close').addEventListener('click', closeSettings);
  $('settings').addEventListener('click', (e) => { if (e.target === $('settings')) closeSettings(); });
  $('loc-toggle').addEventListener('click', toggleLocation);
  $('inst-btn').addEventListener('click', async () => { await doInstall(currentInstallMode()); refreshSettings(); });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (!$('settings').hidden) closeSettings();
    else deselect();
  });

  // 지도는 내 위치를 기다리지 않고 바로 띄운다 (위치 응답은 몇 초~권한 창을 누를 때까지 걸릴 수 있음)
  // 지도·목록은 위치와 상관없이 바로 쓴다. 위치는 최대 30초 찾고, 못 찾으면 대전시청 기준으로 (늦게 오면 그때 반영)
  const locating = locOff() ? Promise.resolve({}) : locate(applyStartLocation);
  loadingText('주유소 정보를 불러오는 중…');
  await loadData().catch((e) => {
    $('list').innerHTML = `<li class="empty">주유소 정보를 불러오지 못했어요. (${e.message})</li>`;
  });
  setMode('price');
  if (window.kakao?.maps?.load) window.kakao.maps.load(() => initMap(CITY_HALL));
  else initMap(CITY_HALL);

  locating.then(({ pos: o }) => (o ? applyStartLocation(o) : showNotice()));
  setTimeout(showInstall, 1200);

  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
}

start();
