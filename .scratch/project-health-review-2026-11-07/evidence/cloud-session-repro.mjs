#!/usr/bin/env node
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

// Synthetic cross-session cache repro. No product file, real Bilibili endpoint,
// real credential, or deployed cloud state is used.
const evidenceDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(evidenceDir, '../../..');
const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'biliscribe-cloud-session-repro-'));
const workerPath = path.join(tempRoot, 'worker-built.mjs');
const realSetTimeout = globalThis.setTimeout;

try {
  const workerSource = fs.readFileSync(path.join(repoRoot, 'site/worker.mjs'), 'utf8')
    .replace('/*__HTML__*/', JSON.stringify('<!doctype html><title>synthetic</title>'));
  fs.writeFileSync(workerPath, workerSource);
  const worker = (await import(pathToFileURL(workerPath).href)).default;
  const origin = 'https://synthetic.example';
  const env = { BILI_COOKIE_KEY: Buffer.alloc(32, 7).toString('base64url') };

  // The Worker's 150 ms spacing and retry backoff are not relevant here.
  globalThis.setTimeout = (callback, _delay, ...args) => realSetTimeout(callback, 0, ...args);

  let currentUser = 'user1';
  let currentBvid = 'BV11gYd6UEPv';
  let currentAid = 117505221724658;
  let currentCid = 43061546452;
  const bodyAttempts = [];
  const restrictedText = 'SYNTHETIC_RESTRICTED_USER1_BODY';

  const resourceUrl = () =>
    `https://aisubtitle.hdslb.com/bfs/subtitle/prod/${currentAid}${currentCid}0123456789abcdef.json?auth_key=synthetic`;

  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    const parsed = new URL(url);

    if (parsed.hostname === 'passport.bilibili.com' && parsed.pathname.endsWith('/qrcode/generate')) {
      return new Response(JSON.stringify({
        code: 0,
        data: { qrcode_key: 'synthetic-qr', url: 'https://passport.example/synthetic' },
      }), { status: 200, headers: { 'content-type': 'application/json' } });
    }

    if (parsed.hostname === 'passport.bilibili.com' && parsed.pathname.endsWith('/qrcode/poll')) {
      return new Response(JSON.stringify({ code: 0, data: { code: 0 } }), {
        status: 200,
        headers: {
          'content-type': 'application/json',
          'set-cookie': `SESSDATA=${currentUser}; Path=/; HttpOnly`,
        },
      });
    }

    if (parsed.hostname === 'aisubtitle.hdslb.com' && parsed.pathname.includes('/subtitle/prod/')) {
      const allowed = currentUser === 'user1';
      bodyAttempts.push({ user: currentUser, status: allowed ? 200 : 403 });
      if (!allowed) return new Response('synthetic forbidden', { status: 403 });
      return new Response(JSON.stringify({
        body: [{ from: 0, to: 1, content: restrictedText }],
      }), { status: 200, headers: { 'content-type': 'application/json' } });
    }

    if (parsed.hostname === 'api.bilibili.com' && parsed.pathname === '/x/frontend/finger/spi') {
      return new Response(JSON.stringify({
        code: 0,
        data: { b_3: 'synthetic-buvid3', b_4: 'synthetic-buvid4' },
      }), { status: 200, headers: { 'content-type': 'application/json' } });
    }

    if (parsed.hostname === 'api.bilibili.com' && parsed.pathname === '/x/web-interface/view') {
      return new Response(JSON.stringify({
        code: 0,
        data: {
          bvid: currentBvid,
          aid: currentAid,
          title: 'synthetic restricted video',
          duration: 10,
          owner: { mid: 42, name: 'synthetic owner' },
          pages: [{ page: 1, cid: currentCid, part: 'synthetic page' }],
        },
      }), { status: 200, headers: { 'content-type': 'application/json' } });
    }

    if (parsed.hostname === 'api.bilibili.com' && parsed.pathname === '/x/v2/subtitle/web/view') {
      // Empty modern metadata intentionally exercises the legacy metadata path.
      return new Response(new Uint8Array(), { status: 200 });
    }

    if (parsed.hostname === 'api.bilibili.com' && parsed.pathname === '/x/player/v2') {
      return new Response(JSON.stringify({
        code: 0,
        data: { subtitle: { subtitles: [{
          id: 1,
          id_str: '1',
          lan: 'zh',
          lan_doc: 'Chinese',
          subtitle_url: resourceUrl(),
        }] } },
      }), { status: 200, headers: { 'content-type': 'application/json' } });
    }

    if (parsed.hostname === 'www.bilibili.com') return new Response('synthetic page', { status: 200 });
    throw new Error(`Unhandled synthetic URL: ${url}`);
  };

  async function request(pathname, options = {}) {
    return new Request(origin + pathname, options);
  }

  async function loginAs(user) {
    currentUser = user;
    const started = await worker.fetch(await request('/api/login/start', {
      method: 'POST',
      headers: { origin, 'content-type': 'application/json' },
      body: '{}',
    }), env);
    assert.equal(started.status, 200);
    const qrCookie = started.headers.getSetCookie()
      .find(value => value.startsWith('bs_qr=')).split(';')[0];
    const polled = await worker.fetch(await request('/api/login/poll', {
      headers: { cookie: qrCookie },
    }), env);
    assert.equal(polled.status, 200);
    return polled.headers.getSetCookie()
      .find(value => value.startsWith('bs_auth=')).split(';')[0];
  }

  async function extract(cookie, bvid) {
    const response = await worker.fetch(await request('/api/extract', {
      method: 'POST',
      headers: { origin, cookie, 'content-type': 'application/json' },
      body: JSON.stringify({
        urls: `https://www.bilibili.com/video/${bvid}/`,
        fmts: ['txt'],
        pages: '1',
        langs: ['zh'],
      }),
    }), env);
    assert.equal(response.status, 200);
    return response.json();
  }

  const user2Cookie = await loginAs('user2');
  currentBvid = 'BV11gYd6UEQw';
  currentAid = 117505221724659;
  currentCid = 43061546453;
  const control = await extract(user2Cookie, currentBvid);
  assert.equal(control.results[0].status, 'error');
  const controlBodyAttempts = bodyAttempts.length;
  assert.ok(controlBodyAttempts > 0);
  assert.ok(bodyAttempts.every(attempt => attempt.user === 'user2' && attempt.status === 403));

  const user1Cookie = await loginAs('user1');
  currentBvid = 'BV11gYd6UEPv';
  currentAid = 117505221724658;
  currentCid = 43061546452;
  const first = await extract(user1Cookie, currentBvid);
  assert.equal(first.results[0].status, 'ok');
  const afterFirst = bodyAttempts.length;
  assert.equal(afterFirst - controlBodyAttempts, 1);

  const user2CookieAgain = await loginAs('user2');
  const second = await extract(user2CookieAgain, currentBvid);
  const afterSecond = bodyAttempts.length;
  const secondText = second.results[0].files[0].content;

  assert.equal(second.results[0].status, 'ok');
  assert.equal(afterSecond - afterFirst, 0, 'second session unexpectedly contacted body endpoint');
  assert.equal(secondText, restrictedText);

  const result = {
    fixture: 'synthetic-mocked-worker',
    claim: 'cache-scope authorization bypass possibility under two sessions sharing one Worker isolate',
    deployedLeakClaimed: false,
    control: {
      deniedUser: 'user2',
      status: control.results[0].status,
      deniedBodyAttempts: controlBodyAttempts,
    },
    afterCache: {
      firstUserStatus: first.results[0].status,
      firstBodyFetches: afterFirst - controlBodyAttempts,
      secondUserStatus: second.results[0].status,
      secondBodyFetches: afterSecond - afterFirst,
      secondReceivedFirstUserRestrictedBody: secondText === restrictedText,
    },
  };

  const output = JSON.stringify(result, null, 2) + '\n';
  process.stdout.write(output);
  const jsonFlag = process.argv.indexOf('--json');
  if (jsonFlag !== -1 && process.argv[jsonFlag + 1]) {
    fs.mkdirSync(path.dirname(path.resolve(process.argv[jsonFlag + 1])), { recursive: true });
    fs.writeFileSync(path.resolve(process.argv[jsonFlag + 1]), output);
  }
} finally {
  globalThis.setTimeout = realSetTimeout;
  fs.rmSync(tempRoot, { recursive: true, force: true });
}
