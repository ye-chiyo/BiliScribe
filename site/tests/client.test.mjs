import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';

const clientSource = await readFile(new URL('../client.js', import.meta.url), 'utf8');

function element(id) {
  return {
    id,
    innerHTML: '',
    textContent: '',
    value: '',
    className: '',
    disabled: false,
    style: {},
    dataset: {},
    classList: { add() {}, remove() {}, contains() { return false; } },
    addEventListener() {},
    focus() {},
  };
}

async function loadClient(status) {
  const elements = new Map();
  const calls = [];
  const getElement = id => {
    if (!elements.has(id)) elements.set(id, element(id));
    return elements.get(id);
  };
  const context = {
    console,
    URL,
    setTimeout,
    clearTimeout,
    setInterval() { return 1; },
    clearInterval() {},
    fetch: async url => {
      calls.push(String(url));
      return { ok: true, json: async () => status };
    },
    document: {
      getElementById: getElement,
      querySelectorAll: () => [],
      createElement: () => element('created'),
    },
  };
  vm.runInNewContext(clientSource, context, { filename: 'client.js' });
  await new Promise(resolve => setImmediate(resolve));
  return { element: getElement, calls };
}

test('authentication-required status offers a fresh QR login', async () => {
  const { element: getElement, calls } = await loadClient({
    logged_in: false, state: 'auth_required', reason: 'auth_required',
  });

  assert.equal(getElement('reloginText').textContent, '重新扫码登录');
  assert.match(getElement('acctInfo').textContent, /登录.*失效/);
  await getElement('reloginBtn').onclick();
  assert.match(calls.at(-1), /\/api\/login\/start$/);
});

test('offline status retries status without asking for a new login', async () => {
  const { element: getElement, calls } = await loadClient({
    logged_in: false, state: 'offline', reason: 'network_error', offline: true,
  });

  assert.equal(getElement('reloginText').textContent, '刷新登录状态');
  assert.match(getElement('acctInfo').textContent, /不可达|离线/);
  assert.doesNotMatch(getElement('acctInfo').textContent, /登录已失效/);
  await getElement('reloginBtn').onclick();
  assert.match(calls.at(-1), /\/api\/status$/);
});

test('unknown status failure retries without claiming the session expired', async () => {
  const { element: getElement, calls } = await loadClient({
    logged_in: false, state: 'unknown_error', reason: 'subtitle_api_error',
  });

  assert.equal(getElement('reloginText').textContent, '刷新登录状态');
  assert.match(getElement('acctInfo').textContent, /校验失败|未知|无法识别/);
  assert.doesNotMatch(getElement('acctInfo').textContent, /登录已失效/);
  await getElement('reloginBtn').onclick();
  assert.match(calls.at(-1), /\/api\/status$/);
});
