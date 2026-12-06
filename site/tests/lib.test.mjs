import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  distanceKm, sortStations, effectivePrice, formatPrice, formatDistance, orNone,
  track, navLinks, installMode, shouldAsk, pinLabel, focusBox, sellsFuel, FUELS, telHref, sheetStop, locationStatus, installHelp, anchorInsets, onLateLocation, locateWithRetry, geoErrorText,
} from '../lib.js';

const CITY_HALL = { lat: 36.3504, lng: 127.3845 };
const STATION = { lat: 36.3324, lng: 127.4343 }; // 대전역 부근

test('distanceKm: 대전시청–대전역 약 5km', () => {
  const d = distanceKm(CITY_HALL, STATION);
  assert.ok(d > 4.5 && d < 5.5, String(d));
});

const list = [
  { name: '다', lat: 36.36, lng: 127.38, prices: { gasoline: 1700, diesel: null } },
  { name: '가', lat: 36.40, lng: 127.40, prices: { gasoline: null, diesel: 1500 } },
  { name: '나', lat: 36.351, lng: 127.385, prices: { gasoline: 1650, diesel: 1550 } },
];

test('sortStations: 거리순', () => {
  assert.deepEqual(sortStations(list, 'distance', CITY_HALL).map((s) => s.name), ['나', '다', '가']);
});

test('sortStations: 위치 없으면 거리순은 이름순, 거리 값 없음', () => {
  const out = sortStations(list, 'distance', null);
  assert.deepEqual(out.map((s) => s.name), ['가', '나', '다']);
  assert.equal(out[0].distance, null);
});

test('sortStations: 가격 없는 곳은 최저가 정렬에서 맨 뒤', () => {
  assert.deepEqual(sortStations(list, 'gasoline', CITY_HALL).map((s) => s.name), ['나', '다', '가']);
  assert.deepEqual(sortStations(list, 'diesel', CITY_HALL).map((s) => s.name), ['가', '나', '다']);
});

test('sortStations: 원본을 바꾸지 않음', () => {
  const copy = JSON.stringify(list);
  sortStations(list, 'gasoline', CITY_HALL);
  assert.equal(JSON.stringify(list), copy);
});

test('effectivePrice / formatPrice / formatDistance / orNone', () => {
  assert.equal(effectivePrice(1650, 13), 1436);
  assert.equal(effectivePrice(null, 13), null);
  assert.equal(formatPrice(1650), '1,650원');
  assert.equal(formatPrice(null), '정보 없음');
  assert.equal(formatDistance(0.42), '420m');
  assert.equal(formatDistance(3.456), '3.5km');
  assert.equal(formatDistance(null), '');
  assert.equal(orNone(''), '없음');
  assert.equal(orNone(null), '없음');
  assert.equal(orNone(' 042-1 '), '042-1');
});

const st = { name: '가수원 주유소', lat: 36.30123, lng: 127.35456 };
const page = 'https://talkaboutme.github.io/ontong_oil_list/';

test('navLinks: 아이폰 등 — 앱 스킴 + 대체 주소', () => {
  const l = navLinks(st, page, false);
  assert.match(l.naver.primary, /^nmap:\/\/route\/car\?/);
  assert.match(l.naver.primary, /dlat=36\.30123/);
  assert.match(l.naver.primary, /dlng=127\.35456/);
  assert.match(l.naver.primary, /appname=https%3A%2F%2Ftalkaboutme/);
  assert.equal(l.kakao.fallback, `https://map.kakao.com/link/to/${encodeURIComponent(st.name)},36.30123,127.35456`);
  assert.match(l.kakao.primary, /^kakaomap:\/\/route\?ep=36\.30123,127\.35456&by=CAR$/);
  // 티맵: 안드로이드는 goalname/goalx/goaly만 목적지로 받는다 (rGo… 는 iOS 옛 방식이라 함께 둔다)
  assert.match(l.tmap.primary, /^tmap:\/\/route\?goalname=/);
  assert.match(l.tmap.primary, /goalx=127\.35456/);
  assert.match(l.tmap.primary, /goaly=36\.30123/);
  assert.match(l.tmap.primary, /rGoX=127\.35456/);
  assert.match(l.tmap.fallback, /apps\.apple\.com/);
});

test('navLinks: 안드로이드 — intent URL에 패키지와 대체 주소', () => {
  const l = navLinks(st, page, true);
  assert.match(l.naver.primary, /^intent:\/\/route\/car\?.*#Intent;scheme=nmap;.*package=com\.nhn\.android\.nmap;S\.browser_fallback_url=.*;end$/);
  assert.match(l.kakao.primary, /package=net\.daum\.android\.map/);
  assert.match(l.tmap.primary, /package=com\.skt\.tmap\.ku/);
  assert.match(l.tmap.primary, /^intent:\/\/route\?goalname=.*goalx=127\.35456.*goaly=36\.30123/);
  assert.match(l.tmap.fallback, /play\.google\.com/);
});

test('installMode', () => {
  assert.equal(installMode('Mozilla/5.0 (Linux; Android 14) KAKAOTALK 10.0', false, false), 'inapp');
  assert.equal(installMode('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Version/17.0 Mobile/15E148 Safari/604.1', false, false), 'ios');
  assert.equal(installMode('Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile Safari/537.36', false, true), 'prompt');
  assert.equal(installMode('Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile Safari/537.36', true, true), 'installed');
  assert.equal(installMode('Mozilla/5.0 (X11; Linux x86_64) Chrome/130', false, false), 'none');
});

test('shouldAsk: 거절 후 7일 동안 묻지 않음', () => {
  const day = 86400000;
  const now = 1_800_000_000_000;
  assert.equal(shouldAsk(null, now), true);
  assert.equal(shouldAsk(now - 6 * day, now), false);
  assert.equal(shouldAsk(now - 8 * day, now), true);
});

test('sellsFuel: 고른 기름을 파는 주유소만 (LPG·고급유는 따로)', () => {
  const gas = { name: '가수원주유소', prices: { gasoline: 1650, diesel: 1550, premium: null, lpg: null } };
  const lpg = { name: '유성학하충전소', prices: { gasoline: null, diesel: null, premium: null, lpg: 1050 } };
  const unknownGas = { name: '좌표만주유소', prices: { gasoline: null, diesel: null, premium: null, lpg: null } };
  const unknownLpg = { name: '동학사LPG충전소', prices: { gasoline: null, diesel: null, premium: null, lpg: null } };
  assert.equal(sellsFuel(gas, 'gasoline'), true);
  assert.equal(sellsFuel(gas, 'premium'), false);
  assert.equal(sellsFuel(gas, 'lpg'), false);
  assert.equal(sellsFuel(lpg, 'gasoline'), false);
  assert.equal(sellsFuel(lpg, 'lpg'), true);
  assert.equal(sellsFuel(unknownGas, 'diesel'), true);   // 가격을 모르는 주유소는 휘발유·경유 목록에 '정보 없음'으로
  assert.equal(sellsFuel(unknownGas, 'premium'), false);
  assert.equal(sellsFuel(unknownLpg, 'lpg'), true);      // 이름으로 보아 충전소면 LPG 목록에
  assert.equal(sellsFuel(unknownLpg, 'gasoline'), false);
  assert.deepEqual(Object.keys(FUELS), ['gasoline', 'diesel', 'premium', 'lpg']);
  assert.equal(FUELS.premium, '고급유');
});

test('pinLabel: 고른 연료 가격, 없으면 상호 앞 6글자', () => {
  const s = { name: '유성바이오충전소', prices: { gasoline: 1650, diesel: null, lpg: 1050 } };
  assert.equal(pinLabel(s, 'gasoline'), '1,650');
  assert.equal(pinLabel(s, 'diesel'), '유성바이오충');
});

test('focusBox: 주유소가 한가운데, 내 위치와 그 반대편 점을 함께 담는다', () => {
  const st = { lat: 36.35, lng: 127.38 };
  const me = { lat: 36.36, lng: 127.40 };
  const box = focusBox(st, me);
  assert.deepEqual(box.center, st);
  const [a, b] = box.points;
  assert.deepEqual(a, me);
  assert.ok(Math.abs(b.lat - 36.34) < 1e-9 && Math.abs(b.lng - 127.36) < 1e-9);
  assert.equal(focusBox(st, null).points, null);
  assert.equal(focusBox(st, { lat: 37.5665, lng: 126.978 }).points, null); // 서울: 너무 멀면 주유소만
});

test('sheetStop: 목록 칸은 최소~화면 절반 사이에서 놓은 자리에 멈추고, 빠르게 튕기면 끝까지', () => {
  assert.equal(sheetStop(300, 0, 150, 420), 300);       // 천천히 놓으면 그 자리
  assert.equal(sheetStop(600, 0, 150, 420), 420);       // 절반 넘게는 못 올림
  assert.equal(sheetStop(80, 0, 150, 420), 150);        // 최소보다 작게는 못 내림
  assert.equal(sheetStop(300, 0.9, 150, 420), 420);     // 위로 튕기면 절반까지
  assert.equal(sheetStop(300, -0.9, 150, 420), 150);    // 아래로 튕기면 최소로
});

test('locationStatus: 설정에서 끈 것이 먼저, 그다음 브라우저 권한', () => {
  assert.equal(locationStatus(true, 'granted'), 'off');
  assert.equal(locationStatus(false, 'denied'), 'blocked');
  assert.equal(locationStatus(false, 'granted'), 'on');
  assert.equal(locationStatus(false, 'prompt'), 'ask');
  assert.equal(locationStatus(false, undefined), 'ask');
});

test('installHelp: 기기마다 홈 화면 추가 버튼과 안내', () => {
  assert.deepEqual(installHelp('installed'), { button: null, hint: '이미 홈 화면에 추가되어 있어요.' });
  assert.equal(installHelp('prompt').button, '홈 화면에 추가');
  assert.equal(installHelp('ios').button, null);
  assert.match(installHelp('ios').hint, /공유 버튼.*홈 화면에 추가/);
  assert.equal(installHelp('inapp').button, '브라우저로 열기');
  assert.equal(installHelp('none').button, null);
  assert.match(installHelp('none').hint, /메뉴.*홈 화면에 추가/);
});

test('anchorInsets: 구글 앵커 광고가 위·아래 어디에 떴는지에 따라 비켜 줄 높이', () => {
  const vh = 800;
  assert.deepEqual(anchorInsets([], vh), { top: 0, bottom: 0 });
  assert.deepEqual(anchorInsets([{ top: 0, bottom: 60, height: 60 }], vh), { top: 60, bottom: 0 });
  assert.deepEqual(anchorInsets([{ top: 740, bottom: 800, height: 60 }], vh), { top: 0, bottom: 60 });
  assert.deepEqual(anchorInsets([{ top: 0, bottom: 0, height: 0 }], vh), { top: 0, bottom: 0 });   // 닫힘·숨김
  assert.deepEqual(anchorInsets([{ top: -60, bottom: 0, height: 60 }], vh), { top: 0, bottom: 0 }); // 화면 밖
});

test('onLateLocation: 지도가 먼저 뜬 뒤 위치가 늦게 오면, 사용자가 손대지 않았을 때만 따라간다', () => {
  assert.deepEqual(onLateLocation({ mapTouched: false, selected: null, modeTouched: false }), { recenter: true, distance: true });
  assert.deepEqual(onLateLocation({ mapTouched: true, selected: null, modeTouched: false }), { recenter: false, distance: true });
  assert.deepEqual(onLateLocation({ mapTouched: false, selected: 'A1', modeTouched: false }), { recenter: false, distance: true });
  assert.deepEqual(onLateLocation({ mapTouched: false, selected: null, modeTouched: true }), { recenter: true, distance: false });
});

test('locateWithRetry: 대략 위치가 안 되면(시간 초과·위치 없음) 정밀 위치(GPS)로 한 번 더, 권한 거부면 그만', async () => {
  const calls = [];
  const fake = (answers) => (opts) => { calls.push(opts.enableHighAccuracy); const a = answers.shift(); return a.code ? Promise.reject(a) : Promise.resolve(a); };
  let r = await locateWithRetry(fake([{ code: 3 }, { lat: 36.35, lng: 127.38 }]));
  assert.deepEqual(r, { pos: { lat: 36.35, lng: 127.38 } });
  assert.deepEqual(calls, [false, true]);
  calls.length = 0;
  r = await locateWithRetry(fake([{ code: 1 }]));
  assert.deepEqual(r, { error: 1 });
  assert.deepEqual(calls, [false]);
  calls.length = 0;
  r = await locateWithRetry(fake([{ code: 2 }, { code: 2 }]));
  assert.deepEqual(r, { error: 2 });
  assert.equal(calls.length, 2);
});

test('geoErrorText: 위치 실패 이유별 안내', () => {
  assert.match(geoErrorText(1), /권한.*사이트 설정/);
  assert.match(geoErrorText(2), /위치 서비스/);
  assert.match(geoErrorText(3), /시간/);
  assert.match(geoErrorText('unsupported'), /지원하지 않/);
});

test('telHref: 전화번호를 누르면 바로 걸 수 있는 링크로', () => {
  assert.equal(telHref('042-626-6626'), 'tel:0426266626');
  assert.equal(telHref('1588-5299'), 'tel:15885299');
  assert.equal(telHref(null), null);
  assert.equal(telHref('없음'), null);
});

test('locateWithRetry: 두 번 시도의 제한 시간을 합쳐 30초', async () => {
  const opts = [];
  await locateWithRetry((o) => { opts.push(o); return Promise.reject({ code: 3 }); });
  assert.equal(opts.length, 2);
  assert.equal(opts[0].timeout + opts[1].timeout, 30000);
});


test('track은 gtag가 있을 때만 이벤트를 보낸다', () => {
  const calls = [];
  track({ gtag: (...a) => calls.push(a) }, 'navigate', { app: 'tmap' });
  assert.deepEqual(calls, [['event', 'navigate', { app: 'tmap' }]]);
  assert.doesNotThrow(() => track({}, 'call'));
  assert.doesNotThrow(() => track({ gtag: () => { throw new Error('blocked'); } }, 'call'));
});
