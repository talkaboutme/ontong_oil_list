// 서비스 워커가 주소 이동(리다이렉트)을 만났을 때 화면이 깨지지 않는지 본다.
// 페이지 이동 요청에 '리다이렉트를 따라간 응답'을 그대로 돌려주면 크롬이 ERR_FAILED를 낸다
// (2026-12-06 github.io → talkaboutme.site 이동 때 실제로 겪음).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

function loadWorker(fetchImpl) {
  const handlers = {};
  const stored = [];
  const self = {
    addEventListener: (type, fn) => { handlers[type] = fn; },
    skipWaiting: () => Promise.resolve(),
    clients: { claim: () => Promise.resolve() },
  };
  const caches = {
    open: async () => ({ put: async (req, res) => stored.push(req.url), addAll: async () => {} }),
    keys: async () => [], delete: async () => true,
    match: async () => undefined,
  };
  const ctx = { self, caches, fetch: fetchImpl, Response, URL, Promise,
    location: new URL('https://talkaboutme.site/sw.js') };
  vm.runInNewContext(readFileSync(new URL('../sw.js', import.meta.url), 'utf8'), ctx);
  return { handlers, stored };
}

async function dispatch(handlers, url, mode = 'navigate') {
  let result;
  handlers.fetch({ request: { url, method: 'GET', mode }, respondWith: (p) => { result = p; } });
  return result && await result;
}

test('리다이렉트된 응답은 진짜 리다이렉트로 바꿔 돌려주고 저장하지 않는다', async () => {
  const moved = new Response('<html>', { status: 200 });
  Object.defineProperty(moved, 'redirected', { value: true });
  Object.defineProperty(moved, 'url', { value: 'https://new.example/' });
  const { handlers, stored } = loadWorker(async () => moved);
  const res = await dispatch(handlers, 'https://talkaboutme.site/');
  assert.equal(res.status, 301);
  assert.equal(res.headers.get('location'), 'https://new.example/');
  assert.deepEqual(stored, []);
});

test('평소 응답은 그대로 돌려주고 저장해 둔다', async () => {
  const { handlers, stored } = loadWorker(async () => new Response('ok', { status: 200 }));
  const res = await dispatch(handlers, 'https://talkaboutme.site/app.js', 'no-cors');
  assert.equal(await res.text(), 'ok');
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(stored.length, 1);
});
