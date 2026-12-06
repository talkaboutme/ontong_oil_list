// 화면과 무관한 순수 로직 (node --test로 시험). 브라우저와 Node 모두에서 ES 모듈로 쓴다.

const R = 6371.0088;
const rad = (d) => (d * Math.PI) / 180;

export function distanceKm(a, b) {
  const dLat = rad(b.lat - a.lat);
  const dLng = rad(b.lng - a.lng);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

const byName = (a, b) => a.name.localeCompare(b.name, 'ko');

/** mode: 'distance' | 'gasoline' | 'diesel'. 가격이 없는 곳은 맨 뒤. 원본은 바꾸지 않는다. */
export function sortStations(list, mode, origin) {
  const rows = list.map((s) => ({ ...s, distance: origin ? distanceKm(origin, s) : null }));
  const tie = (a, b) => (a.distance != null && b.distance != null ? a.distance - b.distance : byName(a, b));
  if (mode === 'distance') {
    return rows.sort(origin ? (a, b) => a.distance - b.distance : byName);
  }
  return rows.sort((a, b) => {
    const pa = a.prices?.[mode] ?? null;
    const pb = b.prices?.[mode] ?? null;
    if (pa == null && pb == null) return tie(a, b);
    if (pa == null) return 1;
    if (pb == null) return -1;
    return pa - pb || tie(a, b);
  });
}

export function effectivePrice(price, ratePct) {
  return price == null ? null : Math.round((price * (100 - ratePct)) / 100);
}

export function formatPrice(n) {
  return n == null ? '정보 없음' : `${String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',')}원`;
}

export function formatDistance(km) {
  if (km == null) return '';
  return km < 1 ? `${Math.round(km * 1000)}m` : `${km.toFixed(1)}km`;
}

export function orNone(s) {
  const t = s == null ? '' : String(s).trim();
  return t || '없음';
}

const STORE = {
  naver: { android: 'com.nhn.android.nmap', ios: 'https://apps.apple.com/app/id311867728' },
  kakao: { android: 'net.daum.android.map', ios: null },
  tmap: { android: 'com.skt.tmap.ku', ios: 'https://apps.apple.com/app/id431589174' },
};

function intent(schemeUrl, pkg, fallback) {
  const [scheme, rest] = schemeUrl.split('://');
  return `intent://${rest}#Intent;scheme=${scheme};action=android.intent.action.VIEW;`
    + `category=android.intent.category.BROWSABLE;package=${pkg};`
    + `S.browser_fallback_url=${encodeURIComponent(fallback)};end`;
}

/**
 * 길찾기 앱 링크. primary를 먼저 열고, 앱이 없으면 fallback(웹 지도나 설치 화면)으로.
 * 안드로이드는 intent URL이 앱이 없을 때 fallback으로 알아서 넘어간다.
 */
export function navLinks(st, pageUrl, isAndroid) {
  const name = encodeURIComponent(st.name);
  const { lat, lng } = st;
  const kakaoWeb = `https://map.kakao.com/link/to/${name},${lat},${lng}`;
  const naverWeb = `https://map.naver.com/p/search/${name}`;
  const schemes = {
    naver: [`nmap://route/car?dlat=${lat}&dlng=${lng}&dname=${name}&appname=${encodeURIComponent(pageUrl)}`, naverWeb],
    kakao: [`kakaomap://route?ep=${lat},${lng}&by=CAR`, kakaoWeb],
    // 티맵 안드로이드는 goalname/goalx/goaly만 목적지로 읽는다. rGo… 는 예전 iOS 방식이라 함께 둔다
    tmap: [`tmap://route?goalname=${name}&goalx=${lng}&goaly=${lat}&rGoName=${name}&rGoX=${lng}&rGoY=${lat}`, null],
  };
  const out = {};
  for (const [app, [scheme, web]] of Object.entries(schemes)) {
    const store = isAndroid ? `https://play.google.com/store/apps/details?id=${STORE[app].android}` : STORE[app].ios;
    const fallback = web || store;
    out[app] = {
      primary: isAndroid ? intent(scheme, STORE[app].android, fallback) : scheme,
      fallback,
    };
  }
  return out;
}

const IN_APP = /KAKAOTALK|NAVER\(inapp|Instagram|FBAN|FBAV|Line\/|DaumApps|everytimeApp/i;

/** 'installed' | 'inapp' | 'ios' | 'prompt' | 'none' */
export function installMode(ua, standalone, hasPrompt) {
  if (standalone) return 'installed';
  if (IN_APP.test(ua)) return 'inapp';
  if (/iPhone|iPad|iPod/.test(ua)) return 'ios';
  if (hasPrompt) return 'prompt';
  return 'none';
}

const WEEK = 7 * 86400000;

export function shouldAsk(lastDismissMs, nowMs) {
  return !lastDismissMs || nowMs - lastDismissMs >= WEEK;
}

// 기름 종류 (지도 스위치·목록·상세 공통 순서)
export const FUELS = { gasoline: '휘발유', diesel: '경유', premium: '고급유', lpg: 'LPG' };

const LPG_NAME = /충전|LPG|가스/i;

// 고른 기름을 파는 주유소인지. 가격이 있으면 판다고 보고, 가격을 전혀 모르면 이름으로 충전소인지 가려
// 충전소는 LPG 목록에, 나머지는 휘발유·경유 목록에 '정보 없음'으로 넣는다.
export function sellsFuel(s, fuel) {
  const p = s.prices || {};
  if (p[fuel] != null) return true;
  if (Object.values(p).some((v) => v != null)) return false;
  return LPG_NAME.test(s.name || '') ? fuel === 'lpg' : fuel === 'gasoline' || fuel === 'diesel';
}

export function pinLabel(s, fuel) {
  const p = s.prices?.[fuel];
  return p == null ? s.name.slice(0, 6) : formatPrice(p).replace('원', '');
}

// 주유소를 화면 한가운데 두면서 내 위치도 보이게: 내 위치와 주유소 맞은편 점을 함께 담는 범위.
// 내 위치가 없거나 너무 멀면(maxKm 초과) points는 null — 주유소만 가운데로.
export function focusBox(st, origin, maxKm = 30) {
  const center = { lat: st.lat, lng: st.lng };
  if (!origin || distanceKm(origin, st) > maxKm) return { center, points: null };
  const mirror = { lat: 2 * st.lat - origin.lat, lng: 2 * st.lng - origin.lng };
  return { center, points: [{ lat: origin.lat, lng: origin.lng }, mirror] };
}

// 목록 칸(아래 시트)을 손가락으로 끌다 놓았을 때 멈출 높이. velocity는 위로 px/ms(+), 아래로(-).
// 천천히 놓으면 그 자리(최소~최대 안), 빠르게 튕기면 그 방향 끝까지 — 네이버 지도 목록과 같은 느낌.
export function sheetStop(h, velocity, min, max, flick = 0.5) {
  if (velocity > flick) return max;
  if (velocity < -flick) return min;
  return Math.min(max, Math.max(min, h));
}

// 설정 화면의 위치 정보 상태. off: 이 사이트 설정에서 끔 / blocked: 브라우저가 막음 / on: 허용됨 / ask: 아직 안 물음
export function locationStatus(userOff, permission) {
  if (userOff) return 'off';
  if (permission === 'denied') return 'blocked';
  if (permission === 'granted') return 'on';
  return 'ask';
}

// 설정 화면의 '홈 화면에 추가' 버튼 이름(null이면 버튼 없이 안내만)과 안내 문구
export function installHelp(mode) {
  switch (mode) {
    case 'installed': return { button: null, hint: '이미 홈 화면에 추가되어 있어요.' };
    case 'prompt': return { button: '홈 화면에 추가', hint: '아이콘을 눌러 앱처럼 바로 열 수 있어요.' };
    case 'ios': return { button: null, hint: 'Safari 아래쪽 공유 버튼을 누른 뒤 \'홈 화면에 추가\'를 선택해 주세요.' };
    case 'inapp': return { button: '브라우저로 열기', hint: '이 앱 안에서는 추가할 수 없어요. 크롬이나 삼성 인터넷 같은 브라우저로 열어 주세요.' };
    default: return { button: null, hint: '브라우저 메뉴(⋮ 또는 공유)에서 \'홈 화면에 추가\' 또는 \'앱 설치\'를 선택해 주세요.' };
  }
}

// 구글 자동 '앵커 광고'(화면 위나 아래 끝에 붙는 광고)가 떴을 때 지도·목록이 가려지지 않게 비켜 줄 높이.
// rects: 앵커 광고 요소들의 화면 위치. 닫히거나 화면 밖이면 0.
export function anchorInsets(rects, vh) {
  let top = 0;
  let bottom = 0;
  for (const r of rects) {
    if (r.height <= 0 || r.bottom <= 0 || r.top >= vh) continue;
    if (r.top <= vh / 2 - r.height / 2 && r.top < 1) top = Math.max(top, Math.round(r.bottom));
    else if (r.bottom >= vh - 1) bottom = Math.max(bottom, Math.round(vh - r.top));
  }
  return { top, bottom };
}

// 지도를 먼저 띄우고 내 위치가 늦게 도착했을 때: 지도를 이미 움직였거나 주유소를 골랐으면 화면을 옮기지 않고,
// 정렬을 직접 바꿨으면 거리순으로 바꾸지 않는다.
export function onLateLocation({ mapTouched, selected, modeTouched }) {
  return { recenter: !mapTouched && !selected, distance: !modeTouched };
}

// 내 위치 받기: 먼저 빠른 대략 위치(와이파이·기지국), 시간 초과나 위치 없음이면 정밀 위치(GPS)로 한 번 더.
// get(options)는 {lat, lng}로 풀리거나 {code}로 거절되는 함수. 결과: {pos} 또는 {error: 코드}
export async function locateWithRetry(get) {
  const tries = [ // 합쳐서 30초 (권한 창이 떠 있는 시간은 브라우저가 따로 세지 않으므로 화면 쪽에서도 30초로 끊는다)
    { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 },
    { enableHighAccuracy: true, timeout: 22000, maximumAge: 0 },
  ];
  let error = null;
  for (const opts of tries) {
    try {
      return { pos: await get(opts) };
    } catch (e) {
      error = e?.code ?? 'unknown';
      if (error === 1) break; // 권한 거부는 다시 물어도 같다
    }
  }
  return { error };
}

// 위치를 못 받았을 때 이유별 안내 (1 권한 거부, 2 위치 알 수 없음, 3 시간 초과)
export function geoErrorText(code) {
  switch (code) {
    case 1: return '위치 권한이 막혀 있어요. 주소창 왼쪽 아이콘(사이트 설정) → 위치 → 허용으로 바꾼 뒤 다시 켜 주세요. 크롬은 위치 요청 창을 여러 번 닫으면 자동으로 막기도 해요.';
    case 2: return '기기의 위치 서비스가 꺼져 있거나 위치를 알 수 없어요. 휴대폰 설정에서 위치를 켜고, 크롬 앱에 위치 권한이 있는지 확인해 주세요.';
    case 3: return '위치를 찾는 데 시간이 너무 걸렸어요. 잠시 뒤 다시 시도해 주세요.';
    case 'unsupported': return '이 브라우저는 위치 기능을 지원하지 않아요.';
    default: return '위치를 받지 못했어요. 잠시 뒤 다시 시도해 주세요.';
  }
}

// 전화번호 → 누르면 전화 앱으로 넘어가는 tel: 링크 (번호가 없으면 null)
export function telHref(phone) {
  const digits = (phone || '').replace(/[^\d+]/g, '');
  return digits.length >= 7 ? `tel:${digits}` : null;
}

// 방문자 통계(GA4)에 버튼 이벤트를 보낸다. 통계 코드가 없거나 막혀 있어도 화면은 그대로 동작해야 한다.
export function track(win, name, params) {
  try {
    if (typeof win.gtag === 'function') win.gtag('event', name, params);
  } catch (e) { /* 광고·추적 차단기 등 */ }
}
