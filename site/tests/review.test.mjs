import test from 'node:test';
import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import worker from '../dist/server/index.js';

const origin = 'https://biliscribe.example';
const request = (path, options = {}) => new Request(`${origin}${path}`, options);
const responseJson = data => new Response(JSON.stringify(data),
  { headers: { 'content-type': 'application/json' } });
let scenarioNumber = 0;

const varint = value => {
  const bytes = [];
  while (value > 0x7f) {
    bytes.push((value & 0x7f) | 0x80);
    value >>>= 7;
  }
  bytes.push(value);
  return Uint8Array.from(bytes);
};

const field = (number, value) => {
  const data = typeof value === 'string' ? new TextEncoder().encode(value) : value;
  return Uint8Array.from([...varint(number * 8 + 2), ...varint(data.length), ...data]);
};

const protobufTracks = tracks => field(1, Uint8Array.from(tracks.flatMap(track => [
  ...field(3, Uint8Array.from([
    ...field(3, track.lan),
    ...field(5, track.subtitle_url),
  ])),
])));

async function withCloud(options, run) {
  const externalFetch = globalThis.fetch;
  const timer = globalThis.setTimeout;
  const scenarioId = ++scenarioNumber;
  const bvid = `BVREVIEW${String(scenarioId).padStart(4, '0')}`;
  const aid = 117505221724000 + scenarioId;
  const cid = 43061546000 + scenarioId;
  const requests = [];
  const modernTracks = options.modernTracks || [];
  globalThis.setTimeout = (callback, _delay, ...args) => timer(callback, 0, ...args);
  globalThis.fetch = async (input, init = {}) => {
    const parsed = new URL(String(input));
    requests.push({ url: parsed, init });
    if (parsed.pathname.endsWith('/qrcode/generate')) return responseJson({
      code: 0,
      data: {
        qrcode_key: `review-qr-${scenarioId}`,
        url: `https://passport.bilibili.com/review-${scenarioId}`,
      },
    });
    if (parsed.pathname.endsWith('/qrcode/poll')) return new Response(JSON.stringify({
      code: 0, data: { code: 0 },
    }), {
      headers: [['set-cookie', `SESSDATA=review-session-${scenarioId}; Path=/; HttpOnly`]],
    });
    if (parsed.pathname === '/x/web-interface/view') return responseJson({
      code: 0,
      data: {
        bvid,
        aid,
        title: `Review ${scenarioId}`,
        owner: { name: 'synthetic owner', mid: 42 },
        pages: [{ page: 1, cid, part: '正片' }],
        duration: 10,
      },
    });
    if (parsed.pathname === '/x/v2/subtitle/web/view') {
      const tracks = typeof modernTracks === 'function'
        ? modernTracks(parsed) : modernTracks;
      return new Response(protobufTracks(tracks), {
        headers: { 'content-type': 'application/octet-stream' },
      });
    }
    if (parsed.pathname === '/x/player/v2') return responseJson({
      code: 0, data: { subtitle: { subtitles: [] } },
    });
    if (parsed.pathname === '/x/frontend/finger/spi') return responseJson({
      code: 0, data: { b_3: 'synthetic-device3', b_4: 'synthetic-device4' },
    });
    if (parsed.hostname === 'www.bilibili.com') return new Response('<html></html>');
    if (parsed.hostname === 'aisubtitle.hdslb.com') {
      const value = typeof options.body === 'function'
        ? options.body(parsed) : options.body;
      if (value instanceof Response) return value;
      return responseJson({ body: value });
    }
    throw new Error(`Unexpected external request: ${parsed.hostname}${parsed.pathname}`);
  };

  try {
    const env = { BILI_COOKIE_KEY: randomBytes(32).toString('base64url') };
    await worker.fetch(request('/api/login/start', {
      method: 'POST', headers: { origin },
    }), env);
    const polled = await worker.fetch(request('/api/login/poll', {
      headers: { cookie: `bs_qr=review-qr-${scenarioId}` },
    }), env);
    const session = polled.headers.getSetCookie()
      .find(value => value.startsWith('bs_auth=')).split(';', 1)[0];
    const extract = async (payload, overrides = {}) => worker.fetch(request('/api/extract', {
      method: 'POST',
      headers: { origin, cookie: session, 'content-type': 'application/json' },
      body: JSON.stringify({
        urls: `https://www.bilibili.com/video/${bvid}/`,
        ...payload,
        ...overrides,
      }),
    }), env);
    return await run({ extract, requests, bvid, aid, cid });
  } finally {
    globalThis.fetch = externalFetch;
    globalThis.setTimeout = timer;
  }
}

test('cloud extraction normalizes formats before Bilibili work', async () => {
  await withCloud({
    modernTracks: metadata => [{
      lan: 'ai-zh',
      subtitle_url: '//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/'
        + metadata.searchParams.get('pid') + metadata.searchParams.get('oid') + 'format-fixture',
    }],
    body: [{ from: 1, to: 2, content: '完整字幕' }],
  }, async ({ extract }) => {
    const response = await extract({ fmts: [' TXT ', 'txt', 'Md'] });
    assert.equal(response.status, 200);
    const result = (await response.json()).results[0];
    assert.equal(result.status, 'ok');
    assert.deepEqual(result.files.map(file => file.format), ['txt', 'md']);
    assert.equal(result.files[0].content, '完整字幕');
  });
});

test('cloud extraction rejects invalid formats before any Bilibili work', async () => {
  await withCloud({}, async ({ extract, requests }) => {
    const beforeExtraction = requests.length;
    for (const fmts of [[], ['srt', 'xlsx'], 'md', [7], ['']]) {
      const response = await extract({ fmts });
      assert.equal(response.status, 400);
      const data = await response.json();
      assert.equal(data.error, 'invalid_format');
      assert.equal(typeof data.message, 'string');
      assert.ok(data.message.length > 0);
    }
    assert.equal(requests.length, beforeExtraction);
  });
});

const ownedTrack = metadata => ([{
  lan: 'ai-zh',
  subtitle_url: '//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/'
    + metadata.searchParams.get('pid') + metadata.searchParams.get('oid') + 'body-fixture',
}]);

test('cloud extraction rejects non-segment subtitle bodies before export and cache', async () => {
  for (const invalidBody of [{ from: 1, to: 2, content: '对象' }, '字符串']) {
    await withCloud({
      modernTracks: ownedTrack,
      body: invalidBody,
    }, async ({ extract, requests }) => {
      const response = await extract({ fmts: ['txt'] });
      assert.equal(response.status, 200);
      const result = (await response.json()).results[0];
      assert.equal(result.status, 'error');
      assert.equal(result.reason, 'subtitle_parse_error',
        `${JSON.stringify(result)}\n${requests.map(item => item.url.href).join('\n')}`);
      assert.deepEqual(result.files, []);
    });
  }

  let bodyCalls = 0;
  await withCloud({
    modernTracks: ownedTrack,
    body: () => {
      bodyCalls++;
      return bodyCalls === 1
        ? [{ from: 1, to: 2, content: '合法片段' }, 7]
        : [{ from: 3, to: 4, content: '未污染的缓存' }];
    },
  }, async ({ extract }) => {
    const rejected = (await (await extract({ fmts: ['json'] })).json()).results[0];
    assert.equal(rejected.status, 'error');
    assert.equal(rejected.reason, 'subtitle_parse_error');
    assert.deepEqual(rejected.files, []);

    const accepted = (await (await extract({ fmts: ['json'] })).json()).results[0];
    assert.equal(accepted.status, 'ok');
    assert.equal(JSON.parse(accepted.files[0].content).body[0].content, '未污染的缓存');
    assert.equal(bodyCalls, 2);
  });
});

for (const invalidSegment of [
  { from: 'not-a-time', to: 2, content: '非法起点' },
  { from: 1, to: 2, content: { not: 'text' } },
  { from: 3, to: 2, content: '反向时间' },
]) {
  test(`cloud extraction rejects invalid segment fields: ${JSON.stringify(invalidSegment)}`, async () => {
    let bodyCalls = 0;
    await withCloud({
      modernTracks: ownedTrack,
      body: () => {
        bodyCalls++;
        return bodyCalls === 1
          ? [invalidSegment]
          : [{ from: 4, to: 5, content: '未污染的云端缓存' }];
      },
    }, async ({ extract }) => {
      const rejected = (await (await extract({ fmts: ['json'] })).json()).results[0];
      assert.equal(rejected.status, 'error');
      assert.equal(rejected.reason, 'subtitle_parse_error');
      assert.deepEqual(rejected.files, []);

      const accepted = (await (await extract({ fmts: ['json'] })).json()).results[0];
      assert.equal(accepted.status, 'ok');
      assert.equal(JSON.parse(accepted.files[0].content).body[0].content,
        '未污染的云端缓存');
      assert.equal(bodyCalls, 2);
    });
  });
}

test('cloud extraction preserves missing segment fields', async () => {
  const body = [
    {},
    { content: '只有正文' },
    { from: 0, to: 1, content: '完整片段' },
  ];
  await withCloud({
    modernTracks: ownedTrack,
    body,
  }, async ({ extract }) => {
    const result = (await (await extract({ fmts: ['json'] })).json()).results[0];
    assert.equal(result.status, 'ok');
    assert.deepEqual(JSON.parse(result.files[0].content).body, body);
  });
});

const sameLanguageTracks = metadata => {
  const prefix = metadata.searchParams.get('pid') + metadata.searchParams.get('oid');
  return [
    {
      lan: 'ai-zh',
      subtitle_url: `//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/${prefix}first`,
    },
    {
      lan: 'ai-zh',
      subtitle_url: `//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/${prefix}second`,
    },
  ];
};

test('same-language cloud tracks use stable distinct file identities', async () => {
  await withCloud({
    modernTracks: sameLanguageTracks,
    body: metadata => [{
      from: 1,
      to: 2,
      content: metadata.pathname.endsWith('first') ? '第一轨' : '第二轨',
    }],
  }, async ({ extract }) => {
    const first = (await (await extract({ fmts: ['txt'] })).json()).results[0];
    const second = (await (await extract({ fmts: ['txt'] })).json()).results[0];
    assert.equal(first.status, 'ok');
    assert.equal(first.tracks, 2);
    assert.equal(first.files.length, 2);
    assert.equal(new Set(first.files.map(file => file.name)).size, 2);
    assert.deepEqual(new Set(first.files.map(file => file.content)),
      new Set(['第一轨', '第二轨']));
    assert.deepEqual(second.files.map(file => file.name),
      first.files.map(file => file.name));
  });
});

for (const [failure, reason] of [
  [() => new Response('mock upstream failure', { status: 503 }), 'upstream_api_error'],
  [() => 'non-array body', 'subtitle_parse_error'],
]) {
  test(`later cloud track ${reason} preserves earlier output as partial`, async () => {
    await withCloud({
      modernTracks: sameLanguageTracks,
      body: metadata => metadata.pathname.endsWith('first')
        ? [{ from: 1, to: 2, content: '已保留的成功字幕' }]
        : failure(),
    }, async ({ extract }) => {
      const result = (await (await extract({ fmts: ['txt'] })).json()).results[0];
      assert.equal(result.status, 'partial');
      assert.equal(result.files.length, 1);
      assert.equal(result.files[0].content, '已保留的成功字幕');
      assert.equal(result.track_errors.length, 1);
      assert.deepEqual({
        status: result.track_errors[0].status,
        page: result.track_errors[0].page,
        lan: result.track_errors[0].lan,
        reason: result.track_errors[0].reason,
        files: result.track_errors[0].files,
      }, {
        status: 'error',
        page: 1,
        lan: 'ai-zh',
        reason,
        files: [],
      });
      assert.equal(typeof result.track_errors[0].message, 'string');
    });
  });
}

test('cloud extraction still reports the first underlying error when every track fails', async () => {
  await withCloud({
    modernTracks: sameLanguageTracks,
    body: () => new Response('mock upstream failure', { status: 503 }),
  }, async ({ extract }) => {
    const result = (await (await extract({ fmts: ['txt'] })).json()).results[0];
    assert.equal(result.status, 'error');
    assert.equal(result.reason, 'upstream_api_error');
    assert.deepEqual(result.files, []);
  });
});
