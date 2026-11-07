const PAGE_HTML = /*__HTML__*/;
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36';
const ORIGIN = 'https://www.bilibili.com/';
const COOKIE_NAME = 'bs_auth';
const QR_COOKIE = 'bs_qr';
const MAX_URLS = 3;
const MAX_PAGES = 8;
const CONNECT_TIMEOUT_MS = 8000;
const READ_TIMEOUT_MS = 12000;
const TRANSIENT_RETRIES = 2;
const CACHE_TTL_MS = 24 * 60 * 60 * 1000;
const CACHE_MAX_ENTRIES = 500;
const CACHE_MAX_BYTES = 16 * 1024 * 1024;
const EXPORT_FORMATS = new Set(['srt', 'vtt', 'txt', 'json', 'md']);
const subtitleCache = new Map();
let cacheBytes = 0;
let biliRequestTail = Promise.resolve();

function json(value, status = 200, headers = {}) {
  return new Response(JSON.stringify(value), {
    status, headers: { 'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store', ...headers },
  });
}

function readCookie(request, name) {
  const part = (request.headers.get('cookie') || '').split(';')
    .map(x => x.trim()).find(x => x.startsWith(`${name}=`));
  return part ? part.slice(name.length + 1) : null;
}

function siteCookie(name, value, age) {
  return `${name}=${value}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${age}`;
}

function bytesToBase64(bytes) {
  let result = '';
  for (const byte of bytes) result += String.fromCharCode(byte);
  return btoa(result).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
}

async function sessionCacheScope(cookies) {
  const sessionCredential = cookies?.SESSDATA;
  if (!sessionCredential) throw subtitleError('auth_required', '登录状态已失效，请重新登录。');
  const digest = await crypto.subtle.digest('SHA-256',
    new TextEncoder().encode(`biliscribe-subtitle-cache-v1\0${sessionCredential}`));
  return bytesToBase64(new Uint8Array(digest));
}

function base64ToBytes(value) {
  const binary = atob(value.replaceAll('-', '+').replaceAll('_', '/'));
  return Uint8Array.from(binary, char => char.charCodeAt(0));
}

async function keyFor(env) {
  if (!env.BILI_COOKIE_KEY) throw new Error('云端凭证密钥尚未配置');
  return crypto.subtle.importKey('raw', base64ToBytes(env.BILI_COOKIE_KEY),
    'AES-GCM', false, ['encrypt', 'decrypt']);
}

async function seal(value, env) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const data = new TextEncoder().encode(JSON.stringify(value));
  const encrypted = new Uint8Array(await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv }, await keyFor(env), data));
  return `${bytesToBase64(iv)}.${bytesToBase64(encrypted)}`;
}

async function unseal(value, env) {
  if (!value) return null;
  try {
    const [a, b] = value.split('.');
    const raw = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: base64ToBytes(a) },
      await keyFor(env), base64ToBytes(b));
    return JSON.parse(new TextDecoder().decode(raw));
  } catch { return null; }
}

function parseSetCookies(response) {
  const lines = response.headers.getSetCookie?.() || [];
  const result = {};
  for (const line of lines) {
    const pair = line.split(';', 1)[0];
    const equals = pair.indexOf('=');
    if (equals > 0) result[pair.slice(0, equals)] = pair.slice(equals + 1);
  }
  return result;
}

function cookieHeader(cookies) {
  return Object.entries(cookies || {}).map(([key, value]) => `${key}=${value}`).join('; ');
}

async function biliGet(url, cookies = {}, referer = ORIGIN, options = {}) {
  let lastError;
  for (let attempt = 0; attempt <= TRANSIENT_RETRIES; attempt += 1) {
    let release;
    try {
      const turn = new Promise(resolve => { release = resolve; });
      const previous = biliRequestTail;
      biliRequestTail = previous.then(() => turn);
      await previous;
      await new Promise(resolve => setTimeout(resolve, 150));
      const response = await fetch(url, {
        headers: { 'user-agent': UA, 'accept': 'application/json, text/plain, */*',
          'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8',
          referer, ...options.headers,
          ...(Object.keys(cookies).length ? { cookie: cookieHeader(cookies) } : {}) },
        redirect: options.redirect || 'follow',
        signal: AbortSignal.timeout(READ_TIMEOUT_MS),
      });
      release();
      if (!response.ok && !(options.redirect === 'manual' && [301, 302, 303, 307, 308].includes(response.status)))
        throw Object.assign(subtitleError(response.status === 429 ? 'rate_limited'
          : response.status === 401 ? 'auth_required'
            : 'upstream_api_error',
        `B站请求失败 (${response.status})`), { httpStatus: response.status });
      return response;
    } catch (error) {
      if (typeof release === 'function') release();
      lastError = error.reason ? error : subtitleError('network_error', 'B站接口请求失败，请稍后重试。');
      if (attempt < TRANSIENT_RETRIES) await new Promise(resolve => setTimeout(resolve, 400 * (2 ** attempt)));
    }
  }
  throw lastError;
}

async function biliJson(url, cookies = {}, referer = ORIGIN) {
  const response = await biliGet(url, cookies, referer);
  let payload;
  try { payload = await response.json(); }
  catch { throw subtitleError('subtitle_parse_error', '字幕接口响应解析失败，请稍后重试。'); }
  if (payload.code !== 0) throw subtitleError(
    [-101, -102, -111, -658].includes(payload.code) ? 'auth_required'
      : [-412, -352, -799, 88008].includes(payload.code) ? 'rate_limited' : 'subtitle_api_error',
    payload.message || `B站接口错误 ${payload.code}`);
  return payload.data || {};
}

function sameOrigin(request) {
  const origin = request.headers.get('origin');
  return !origin || origin === new URL(request.url).origin;
}

async function loginStart() {
  const response = await biliGet('https://passport.bilibili.com/x/passport-login/web/qrcode/generate?web_location=333.1331',
    {}, 'https://passport.bilibili.com/login/h5-adapted');
  const payload = await response.json();
  if (payload.code !== 0 || !payload.data?.qrcode_key) throw new Error('B站二维码生成失败');
  return json({ qr_url: payload.data.url }, 200,
    { 'set-cookie': siteCookie(QR_COOKIE, encodeURIComponent(payload.data.qrcode_key), 180) });
}

async function loginPoll(request, env) {
  const key = readCookie(request, QR_COOKIE);
  if (!key) return json({ state: 'none' });
  const response = await biliGet(`https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key=${key}`,
    {}, 'https://passport.bilibili.com/login/h5-adapted');
  const payload = await response.json();
  const code = payload.data?.code;
  if (code === 86090) return json({ state: 'scanned' });
  if (code === 86038) return json({ state: 'expired' });
  if (code !== 0) return json({ state: 'waiting' });
  const cookies = parseSetCookies(response);
  if (!cookies.SESSDATA) throw new Error('扫码已确认，但 B站未返回登录凭证');
  const token = await seal({ cookies, savedAt: Date.now() }, env);
  const headers = new Headers({ 'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store' });
  headers.append('set-cookie', siteCookie(COOKIE_NAME, token, 30 * 86400));
  headers.append('set-cookie', siteCookie(QR_COOKIE, '', 0));
  return new Response(JSON.stringify({ state: 'success' }), { headers });
}

async function status(request, env) {
  const session = await unseal(readCookie(request, COOKIE_NAME), env);
  if (!session?.cookies?.SESSDATA)
    return json({ logged_in: false, state: 'logged_out', reason: 'not_logged_in',
      uname: '', expires: null });
  try {
    const nav = await biliJson('https://api.bilibili.com/x/web-interface/nav', session.cookies);
    if (nav.isLogin === false)
      return json({ logged_in: false, state: 'auth_required', reason: 'auth_required',
        uname: '', expires: null });
    if (nav.isLogin === true)
      return json({ logged_in: true, state: 'logged_in', reason: 'ok', uname: nav.uname || '',
        expires: Math.floor(session.savedAt / 1000) + 30 * 86400 });
    return json({ logged_in: false, state: 'unknown_error', reason: 'upstream_api_error',
      uname: '', expires: null });
  } catch (error) {
    if (error.reason === 'auth_required')
      return json({ logged_in: false, state: 'auth_required', reason: 'auth_required',
        uname: '', expires: null });
    if (error.reason === 'network_error')
      return json({ logged_in: false, state: 'offline', reason: 'network_error', offline: true,
        uname: '', expires: null });
    const reason = ['rate_limited', 'subtitle_parse_error', 'upstream_api_error']
      .includes(error.reason) ? error.reason : 'upstream_api_error';
    return json({ logged_in: false, state: 'unknown_error', reason,
      uname: '', expires: null });
  }
}

function videoId(url) {
  const value = new URL(url);
  if (value.hostname === 'b23.tv') return { short: true };
  if (!['www.bilibili.com', 'bilibili.com', 'm.bilibili.com'].includes(value.hostname))
    throw new Error('仅支持 B站视频链接');
  const bvid = value.pathname.match(/\/video\/(BV[0-9A-Za-z]{10})/i)?.[1];
  const aid = value.pathname.match(/\/video\/av(\d+)/i)?.[1];
  if (!bvid && !aid) throw new Error('链接中未找到 BV/av 号');
  return { bvid, aid, linkedPage: Number(value.searchParams.get('p') || 0) };
}

async function resolveVideo(rawUrl) {
  let url = rawUrl;
  if (videoId(url).short) {
    const response = await biliGet(url, {}, ORIGIN, { redirect: 'manual' });
    const location = response.headers.get('location');
    if (!location) throw new Error('短链展开失败');
    url = new URL(location, url).href;
  }
  return videoId(url);
}

function parsePages(spec, total, linkedPage) {
  if (!spec || spec === 'all' || spec === '*') {
    return linkedPage ? (linkedPage <= total ? [linkedPage] : [])
      : Array.from({ length: total }, (_, i) => i + 1);
  }
  const pages = new Set();
  for (const part of spec.replaceAll('，', ',').split(',')) {
    const match = part.trim().match(/^(\d+)(?:-(\d+))?$/);
    if (!match) continue;
    const a = Number(match[1]), b = Number(match[2] || match[1]);
    for (let i = a; i <= Math.min(b, total); i++) pages.add(i);
  }
  return [...pages].filter(page => page > 0 && page <= total).sort((a, b) => a - b);
}

function normalizeFormats(value) {
  const requested = value === undefined ? ['md'] : value;
  if (!Array.isArray(requested) || !requested.length)
    throw subtitleError('invalid_format', '格式须为非空列表，且只能包含 srt、vtt、txt、json 或 md。');
  const formats = [];
  for (const item of requested) {
    if (typeof item !== 'string')
      throw subtitleError('invalid_format', '格式须为非空列表，且只能包含 srt、vtt、txt、json 或 md。');
    const format = item.trim().toLowerCase();
    if (!EXPORT_FORMATS.has(format))
      throw subtitleError('invalid_format', '格式须为非空列表，且只能包含 srt、vtt、txt、json 或 md。');
    if (!formats.includes(format)) formats.push(format);
  }
  return formats;
}

function resourceId(url) {
  const value = String(url || '');
  try {
    return new URL(normalizeSubtitleUrl(value)).pathname.split('/prod/').pop().split('?')[0];
  } catch {
    return value.split('/prod/').pop().split('?')[0];
  }
}

const SUBTITLE_V2_KEYS = [
  ['nP](wOFRvU.+<fjS{jn-!$D|Dz&",zT`', '=CFxYRn{.y|uVyO$uh&sikph?N.ilF/`bilibili'],
  ['Bn"q~|albg@]Go~ACgyDvKnd+)_D}^&J?', "Cu~L!xs~f^&r@'vh=q]q{eeng*sEg^kp#Jbilibili"],
];

function normalizeSubtitleUrl(value) {
  const raw = String(value || '').trim();
  const absolute = new URL(raw.startsWith('//') ? `https:${raw}` : raw);
  const host = absolute.hostname.toLowerCase();
  if (absolute.protocol !== 'https:' || absolute.username || absolute.password ||
      (absolute.port && absolute.port !== '443') ||
      !(['bilibili.com', 'hdslb.com'].some(domain => host === domain || host.endsWith(`.${domain}`))))
    throw new Error('字幕资源地址不受支持');
  if (host === 'subtitle.bilibili.com') {
    const cipher = decodeURIComponent(absolute.pathname.slice(1));
    for (const [prefix, key] of SUBTITLE_V2_KEYS) {
      let plain = '';
      for (let i = 0; i < cipher.length; i++)
        plain += String.fromCharCode(cipher.charCodeAt(i) ^ key.charCodeAt(i % key.length));
      if (plain.startsWith(prefix)) {
        const path = plain.slice(prefix.length);
        if (path.startsWith('/bfs/'))
          return `https://aisubtitle.hdslb.com${path}${absolute.search}`;
      }
    }
    throw new Error('字幕资源地址无法解码');
  }
  return absolute.href;
}

function readVarint(bytes, state) {
  let value = 0n;
  let shift = 0n;
  while (state.offset < bytes.length) {
    const byte = bytes[state.offset++];
    value |= BigInt(byte & 0x7f) << shift;
    if (!(byte & 0x80)) return value;
    shift += 7n;
    if (shift > 63n) throw new Error('字幕元数据 Protobuf varint 无效');
  }
  throw new Error('字幕元数据 Protobuf 被截断');
}

function protobufFields(bytes) {
  const fields = [];
  const state = { offset: 0 };
  while (state.offset < bytes.length) {
    const key = Number(readVarint(bytes, state));
    const number = key >>> 3, wire = key & 7;
    if (!number) throw new Error('字幕元数据 Protobuf 字段无效');
    if (wire === 0) fields.push({ number, wire, value: readVarint(bytes, state) });
    else if (wire === 1 || wire === 5) {
      const size = wire === 1 ? 8 : 4;
      const end = state.offset + size;
      if (end > bytes.length) throw new Error('字幕元数据 Protobuf 被截断');
      fields.push({ number, wire, value: bytes.slice(state.offset, end) });
      state.offset = end;
    } else if (wire === 2) {
      const length = Number(readVarint(bytes, state));
      const end = state.offset + length;
      if (end > bytes.length) throw new Error('字幕元数据 Protobuf 被截断');
      fields.push({ number, wire, value: bytes.slice(state.offset, end) });
      state.offset = end;
    } else throw new Error('字幕元数据 Protobuf wire type 不支持');
  }
  return fields;
}

function parseWebSubtitleResponse(bytes) {
  const data = protobufFields(bytes).find(field => field.number === 1 && field.wire === 2)?.value;
  if (!data) return [];
  const decodeText = (fields, number) => {
    const value = fields.find(field => field.number === number && field.wire === 2)?.value;
    return value ? new TextDecoder('utf-8', { fatal: true }).decode(value) : null;
  };
  return protobufFields(data).filter(field => field.number === 3 && field.wire === 2)
    .map(({ value }) => {
      const fields = protobufFields(value);
      const lan = decodeText(fields, 3), subtitle_url = decodeText(fields, 5);
      if (!lan || !subtitle_url) return null;
      const id = fields.find(field => field.number === 1 && field.wire === 0)?.value;
      return { id: id === undefined ? null : id.toString(),
        id_str: decodeText(fields, 2), lan, lan_doc: decodeText(fields, 4),
        subtitle_url };
    }).filter(Boolean);
}

function cacheRead(key) {
  const item = subtitleCache.get(key);
  if (!item || Date.now() - item.savedAt >= CACHE_TTL_MS) {
    if (item) cacheBytes -= item.bytes;
    subtitleCache.delete(key);
    return null;
  }
  return item.value;
}

function cacheWrite(key, value) {
  const encoded = JSON.stringify(value);
  const bytes = new TextEncoder().encode(encoded).byteLength;
  if (bytes > CACHE_MAX_BYTES) return;
  const previous = subtitleCache.get(key);
  if (previous) cacheBytes -= previous.bytes;
  while (subtitleCache.size >= CACHE_MAX_ENTRIES || cacheBytes + bytes > CACHE_MAX_BYTES) {
    const oldest = subtitleCache.keys().next().value;
    if (oldest === undefined) break;
    cacheBytes -= subtitleCache.get(oldest).bytes;
    subtitleCache.delete(oldest);
  }
  subtitleCache.set(key, { savedAt: Date.now(), value, bytes });
  cacheBytes += bytes;
}

function cacheDelete(key) {
  const previous = subtitleCache.get(key);
  if (!previous) return;
  cacheBytes -= previous.bytes;
  subtitleCache.delete(key);
}

function uniqueTracks(tracks) {
  const seen = new Set();
  return tracks.filter(track => {
    const key = resourceId(track.subtitle_url) || `${track.lan || ''}:${track.lan_doc || ''}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

async function trackFileIdentity(track) {
  let resource;
  try {
    const url = new URL(normalizeSubtitleUrl(track.subtitle_url));
    resource = [url.origin, url.pathname, track.lan ?? ''].join('\0');
  } catch {
    resource = [String(track.subtitle_url || '').split('?', 1)[0], track.lan ?? ''].join('\0');
  }
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(resource));
  return bytesToBase64(new Uint8Array(digest)).slice(0, 8);
}

function languageMatches(value, wanted) {
  const canonical = value => ({ cmn: 'zh', 'zh-cn': 'zh', 'zh-hans': 'zh',
    'zh-hant': 'zh' }[value] || value);
  const lan = String(value || '').trim().toLowerCase().replaceAll('_', '-');
  return wanted.some(lang => {
    const item = canonical(String(lang || '').trim().toLowerCase().replaceAll('_', '-'));
    return canonical(lan) === item || lan.split('-').some(part => canonical(part) === item);
  });
}

function subtitleError(reason, message) {
  return Object.assign(new Error(message), { reason });
}

function authorRejectionReason(track, ownerMid) {
  if (ownerMid !== undefined && ownerMid !== null && track.author_mid !== undefined && track.author_mid !== null) {
    if (!/^\d+$/.test(String(track.author_mid))) return 'ownership_unverified';
    if (String(track.author_mid) !== String(ownerMid)) return 'ownership_conflict';
  }
  return null;
}

function opaqueResource(track) {
  try {
    const url = normalizeSubtitleUrl(track.subtitle_url);
    return new URL(url).pathname.startsWith('/bfs/ai_subtitle/prod/') && /^[0-9a-f]{32}$/i.test(resourceId(url));
  } catch { return false; }
}

const SUBTITLE_POLICY_VERSION = 2;
const trackApprovals = new WeakMap();

function trackFingerprint(track) {
  return JSON.stringify([normalizeSubtitleUrl(track.subtitle_url),
    ...['id', 'id_str', 'lan', 'author_mid'].map(key => String(track[key] ?? ''))]);
}

function approveTrack(track, bvid, aid, cid, source, approvedAt = Date.now()) {
  const item = { ...track };
  trackApprovals.set(item, Object.freeze({ bvid, aid, cid, source,
    fingerprint: trackFingerprint(item), approvedAt, version: SUBTITLE_POLICY_VERSION }));
  return item;
}

function validateTrack(track, bvid, aid, cid, ownerMid) {
  const reason = rejectionReason(track, aid, cid, ownerMid);
  if (reason === 'ownership_conflict') throw validationFailure(reason);
  const approval = trackApprovals.get(track);
  let fingerprint;
  try { fingerprint = trackFingerprint(track); }
  catch { throw validationFailure('ownership_unverified'); }
  if (!approval || approval.bvid !== bvid || approval.aid !== aid || approval.cid !== cid ||
      approval.version !== SUBTITLE_POLICY_VERSION || !(Date.now() - approval.approvedAt >= 0 && Date.now() - approval.approvedAt < CACHE_TTL_MS) ||
      approval.fingerprint !== fingerprint || authorRejectionReason(track, ownerMid) ||
      (reason && !(approval.source === 'modern' && opaqueResource(track))))
    throw validationFailure('ownership_unverified');
  return approval;
}

function rejectionReason(track, aid, cid, ownerMid) {
  const authorReason = authorRejectionReason(track, ownerMid);
  if (authorReason) return authorReason;
  let id;
  try { id = resourceId(normalizeSubtitleUrl(track.subtitle_url)); }
  catch { return 'ownership_unverified'; }
  if (!id || /^[0-9a-f]{32}$/i.test(id)) return 'ownership_unverified';
  const prefix = `${aid}${cid}`;
  if (id.startsWith(prefix)) return null;
  return (/^\d+$/.test(id.slice(0, prefix.length)) || /^\d{20,30}[0-9a-f]{32}$/i.test(id))
    ? 'ownership_conflict' : 'ownership_unverified';
}

function validationFailure(reason) {
  return subtitleError(reason, reason === 'ownership_conflict'
    ? '字幕接口返回了其他视频的数据'
    : '已找到字幕轨，但无法验证其属于当前视频；请稍后重试。');
}

function trackEnvelope(tracks, bvid, aid, cid) {
  return { version: SUBTITLE_POLICY_VERSION, bvid, aid, cid, entries: tracks.map(track => {
    const proof = trackApprovals.get(track);
    const safeUrl = new URL(normalizeSubtitleUrl(track.subtitle_url));
    const cachedTrack = { ...track, subtitle_url: `${safeUrl.origin}${safeUrl.pathname}` };
    return { track: cachedTrack, source: proof.source, context: [proof.bvid, proof.aid, proof.cid],
      fingerprint: trackFingerprint(cachedTrack),
      approvedAt: proof.approvedAt };
  }) };
}

function restoreTracks(cached, bvid, aid, cid, ownerMid) {
  if (!cached || cached.version !== SUBTITLE_POLICY_VERSION || cached.bvid !== bvid ||
      cached.aid !== aid || cached.cid !== cid || !Array.isArray(cached.entries) || !cached.entries.length)
    return [];
  try {
    for (const entry of cached.entries) {
      const { track, source, approvedAt, fingerprint } = entry;
      const age = Date.now() - approvedAt;
      if (!track?.lan || JSON.stringify(entry.context) !== JSON.stringify([bvid, aid, cid]) ||
          !['modern', 'legacy'].includes(source) ||
          typeof approvedAt !== 'number' || !Number.isFinite(approvedAt) || !(age >= 0 && age < CACHE_TTL_MS) ||
          fingerprint !== trackFingerprint(track) || authorRejectionReason(track, ownerMid) ||
          (rejectionReason(track, aid, cid, ownerMid) && !(source === 'modern' && opaqueResource(track))))
        return [];
    }
    return cached.entries.map(entry => approveTrack(entry.track, bvid, aid, cid, entry.source, entry.approvedAt));
  } catch { return []; }
}

async function subtitleTracks(bvid, aid, cid, cookies, ownerMid) {
  const referer = `https://www.bilibili.com/video/${bvid}`;
  const cacheScope = await sessionCacheScope(cookies);
  const cacheKey = `tracks:${cacheScope}:${bvid}:${aid}:${cid}`;
  const cached = cacheRead(cacheKey);
  const restored = restoreTracks(cached, bvid, aid, cid, ownerMid);
  if (restored.length) return restored;
  let failure;
  const accept = (tracks, source) => {
    const good = tracks.filter(track => track.lan && (rejectionReason(track, aid, cid, ownerMid) === null ||
      (source === 'modern' && opaqueResource(track) && !authorRejectionReason(track, ownerMid))));
    const rejected = tracks.filter(track => !good.includes(track));
    if (rejected.length) {
      const reason = rejected.some(track => rejectionReason(track, aid, cid, ownerMid) === 'ownership_conflict')
        ? 'ownership_conflict' : 'ownership_unverified';
      if (!failure || reason === 'ownership_conflict') failure = validationFailure(reason);
    }
    return uniqueTracks(good).map(track => approveTrack(track, bvid, aid, cid, source));
  };
  try {
    const response = await biliGet('https://api.bilibili.com/x/v2/subtitle/web/view?' +
      new URLSearchParams({ oid: String(cid), pid: String(aid),
        context_ext: '{"video_type":1}', type: '1', cur_production_type: '0',
        playlist_switch: '0', arc_video_language: 'cmn', preferred_language: 'ai-zh',
        web_location: '1315873' }), cookies, referer,
      { headers: { accept: 'application/octet-stream' } });
    let modern;
    try { modern = parseWebSubtitleResponse(new Uint8Array(await response.arrayBuffer())); }
    catch { throw subtitleError('subtitle_parse_error', '字幕元数据解析失败，请稍后重试。'); }
    const owned = accept(modern, 'modern');
    if (owned.length) {
      cacheWrite(cacheKey, trackEnvelope(owned, bvid, aid, cid));
      return owned;
    }
  } catch (error) {
    failure = error.reason ? error : subtitleError('subtitle_api_error', '字幕接口访问失败，请稍后重试。');
  }
  for (const delay of [0, 2000, 5000]) {
    if (delay) await new Promise(resolve => setTimeout(resolve, delay));
    try {
      const data = await biliJson(`https://api.bilibili.com/x/player/v2?bvid=${bvid}&cid=${cid}&_ts=${Date.now()}-${Math.random().toString(36).slice(2)}`,
        cookies, referer);
      const tracks = data.subtitle?.subtitles || [];
      const owned = accept(tracks, 'legacy');
      if (owned.length) { cacheWrite(cacheKey, trackEnvelope(owned, bvid, aid, cid)); return owned; }
    } catch (error) {
      failure ||= error;
    }
  }
  if (failure) throw failure;
  return [];
}

async function refreshSubtitleTracks(bvid, aid, cid, cookies, ownerMid) {
  const cacheScope = await sessionCacheScope(cookies);
  cacheDelete(`tracks:${cacheScope}:${bvid}:${aid}:${cid}`);
  return subtitleTracks(bvid, aid, cid, cookies, ownerMid);
}

async function primeSession(cookies, bvid) {
  try {
    const home = await biliGet(ORIGIN, cookies);
    Object.assign(cookies, parseSetCookies(home));
    const spi = await biliJson('https://api.bilibili.com/x/frontend/finger/spi', cookies);
    if (spi.b_3) cookies.buvid3 = spi.b_3;
    if (spi.b_4) cookies.buvid4 = spi.b_4;
    const page = await biliGet(`https://www.bilibili.com/video/${bvid}`, cookies);
    Object.assign(cookies, parseSetCookies(page));
  } catch {
    // Fingerprint warm-up is best-effort; the subtitle request still gets a chance.
  }
}

function validateSubtitleBody(body) {
  const isPlainObject = value => {
    if (value === null || typeof value !== 'object' || Array.isArray(value)) return false;
    const prototype = Object.getPrototypeOf(value);
    return prototype === Object.prototype || prototype === null;
  };
  if (!Array.isArray(body) || !body.every(isPlainObject))
    throw subtitleError('subtitle_parse_error', '字幕正文格式无效，请稍后重试。');
  const isTime = value => typeof value === 'number' && Number.isFinite(value) && value >= 0;
  for (const segment of body) {
    if (Object.hasOwn(segment, 'from') && !isTime(segment.from))
      throw subtitleError('subtitle_parse_error', '字幕正文格式无效，请稍后重试。');
    if (Object.hasOwn(segment, 'to') && !isTime(segment.to))
      throw subtitleError('subtitle_parse_error', '字幕正文格式无效，请稍后重试。');
    if (Object.hasOwn(segment, 'content') && typeof segment.content !== 'string')
      throw subtitleError('subtitle_parse_error', '字幕正文格式无效，请稍后重试。');
    if (Object.hasOwn(segment, 'from') && Object.hasOwn(segment, 'to') &&
        segment.to < segment.from)
      throw subtitleError('subtitle_parse_error', '字幕正文格式无效，请稍后重试。');
  }
  return body;
}

async function subtitleBody(track, bvid, aid, cid, cookies, ownerMid) {
  validateTrack(track, bvid, aid, cid, ownerMid);
  const absolute = new URL(normalizeSubtitleUrl(track.subtitle_url));
  const cacheScope = await sessionCacheScope(cookies);
  const key = `body:${cacheScope}:${JSON.stringify([bvid, aid, cid, absolute.origin + absolute.pathname])}`;
  const cached = cacheRead(key);
  if (cached) {
    try { return validateSubtitleBody(cached); }
    catch { cacheDelete(key); }
  }
  let response;
  try {
    response = await biliGet(absolute.href, cookies, `https://www.bilibili.com/video/${bvid}`);
  } catch (error) {
    if (error.httpStatus === 403)
      throw subtitleError('subtitle_signature_expired', '字幕正文访问失败，请刷新字幕后重试。');
    throw error;
  }
  let data;
  try { data = await response.json(); }
  catch { throw subtitleError('subtitle_parse_error', '字幕正文解析失败，请稍后重试。'); }
  const body = validateSubtitleBody(data.body);
  validateTrack(track, bvid, aid, cid, ownerMid);
  if (body.length) cacheWrite(key, body);
  return body;
}

function safeName(value, max = 60) {
  return (String(value || '').replace(/[\\/:*?"<>|\r\n\t]/g, '_').trim().replace(/^\.+|\.+$/g, '')
    || 'untitled').slice(0, max);
}

function stamp(value, srt = true) {
  let ms = Math.max(0, Math.round(Number(value || 0) * 1000));
  const h = Math.floor(ms / 3600000); ms %= 3600000;
  const m = Math.floor(ms / 60000); ms %= 60000;
  const s = Math.floor(ms / 1000); ms %= 1000;
  const n = x => String(x).padStart(2, '0');
  return `${n(h)}:${n(m)}:${n(s)}${srt ? ',' : '.'}${String(ms).padStart(3, '0')}`;
}

function render(format, body, meta) {
  const rows = body.filter(row => String(row.content || '').trim());
  if (format === 'json') return JSON.stringify({ meta, body }, null, 2);
  if (format === 'txt') return rows.map(row => String(row.content).trim()).join('\n');
  if (format === 'srt') return rows.map((row, i) =>
    `${i + 1}\n${stamp(row.from)} --> ${stamp(row.to)}\n${String(row.content).trim()}\n`).join('\n');
  if (format === 'vtt') return `WEBVTT\n\n${rows.map(row =>
    `${stamp(row.from, false)} --> ${stamp(row.to, false)}\n${String(row.content).trim()}\n`).join('\n')}`;
  if (format === 'md') {
    const lines = [`# ${meta.title}`, '', `- UP主: ${meta.owner}`,
      `- 链接: https://www.bilibili.com/video/${meta.bvid}`,
      `- 字幕语言: ${meta.lan_doc}`, ''];
    for (const row of rows) {
      const seconds = Math.max(0, Math.floor(Number(row.from || 0)));
      const h = Math.floor(seconds / 3600), m = Math.floor(seconds % 3600 / 60), s = seconds % 60;
      const time = h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
        : `${m}:${String(s).padStart(2, '0')}`;
      lines.push(`**[${time}]** ${String(row.content).trim()}`, '');
    }
    return lines.join('\n');
  }
  throw new Error(`不支持的格式: ${format}`);
}

function trackErrorResult(page, track, error) {
  return {
    status: 'error',
    page,
    lan: track?.lan || 'unk',
    lan_doc: track?.lan_doc || track?.lan || '未知',
    reason: error.reason || 'subtitle_api_error',
    message: String(error.message || error),
    files: [],
  };
}

async function extractOne(rawUrl, fmts, pagesSpec, langs, cookies) {
  const parsed = await resolveVideo(rawUrl);
  const query = parsed.bvid ? `bvid=${parsed.bvid}` : `aid=${parsed.aid}`;
  const info = await biliJson(`https://api.bilibili.com/x/web-interface/view?${query}`, cookies);
  await primeSession(cookies, info.bvid);
  const pages = parsePages(pagesSpec, info.pages.length, parsed.linkedPage);
  if (!pages.length) throw new Error('没有有效的分 P 页码');
  if (pages.length > MAX_PAGES) throw new Error(`云端单次最多处理 ${MAX_PAGES} 个分 P，请缩小范围`);
  const result = { url: rawUrl, bvid: info.bvid, title: info.title, owner: info.owner?.name || '',
    pic: info.pic || '', duration: info.duration || 0, pages_total: info.pages.length,
    pages_done: 0, tracks: 0, files: [], no_subtitle_pages: [], subtitle_absent_pages: [],
    empty_body_pages: [], track_errors: [], status: 'ok' };
  let firstTrackError;
  for (const pageNumber of pages) {
    const page = info.pages.find(item => item.page === pageNumber);
    let tracks;
    try {
      tracks = await subtitleTracks(info.bvid, info.aid, page.cid, cookies, info.owner?.mid);
    } catch (error) {
      result.track_errors.push(trackErrorResult(pageNumber, null, error));
      firstTrackError ||= error;
      continue;
    }
    if (!tracks.length) result.subtitle_absent_pages.push(pageNumber);
    if (!langs.some(lang => String(lang).trim().toLowerCase() === 'all'))
      tracks = tracks.filter(track => languageMatches(track.lan, langs));
    if (!tracks.length) result.no_subtitle_pages.push(pageNumber);
    const languageCounts = {};
    for (const track of tracks) {
      const language = String(track.lan || 'unk');
      languageCounts[language] = (languageCounts[language] || 0) + 1;
    }
    let pageHadEmptyBody = false;
    let refreshedTracks = null;
    for (let track of tracks) {
      try {
        let body, signatureFailure;
        try {
          body = await subtitleBody(track, info.bvid, info.aid, page.cid, cookies, info.owner?.mid);
        } catch (error) {
          if (error.reason !== 'subtitle_signature_expired' || refreshedTracks !== null) throw error;
          signatureFailure = error;
          body = [];
        }
        if (!body.length && refreshedTracks === null) {
          const fresh = await refreshSubtitleTracks(info.bvid, info.aid, page.cid, cookies, info.owner?.mid);
          refreshedTracks = fresh.filter(candidate => candidate.lan === track.lan);
          for (const candidate of refreshedTracks) {
            body = await subtitleBody(candidate, info.bvid, info.aid, page.cid, cookies, info.owner?.mid);
            if (body.length) {
              track = candidate;
              break;
            }
          }
        }
        if (signatureFailure && !refreshedTracks?.length) throw signatureFailure;
        if (!body.length) { pageHadEmptyBody = true; continue; }
        const lan = track.lan || 'unk';
        const meta = { title: info.title, owner: result.owner, bvid: info.bvid,
          lan_doc: track.lan_doc || lan, page: pageNumber, part: page.part };
        let stem = info.pages.length > 1
          ? `P${String(pageNumber).padStart(2, '0')}-${safeName(page.part, 40)}.${lan}`
          : `${safeName(info.title)}_${info.bvid}.${lan}`;
        if ((languageCounts[String(lan)] || 0) > 1)
          stem += `.track-${await trackFileIdentity(track)}`;
        for (const format of fmts) result.files.push({ name: `${stem}.${format}`,
          content: render(format, body, meta), format });
        result.tracks++;
      } catch (error) {
        result.track_errors.push(trackErrorResult(pageNumber, track, error));
        firstTrackError ||= error;
      }
    }
    if (tracks.length && pageHadEmptyBody) result.empty_body_pages.push(pageNumber);
    result.pages_done++;
  }
  if (firstTrackError && !result.files.length) throw firstTrackError;
  if (!result.files.length) {
    result.status = 'no_subtitle';
    if (result.empty_body_pages.length) {
      result.reason = 'subtitle_body_empty';
      result.message = '已找到所选语言字幕轨, 但字幕正文接口暂时返回空内容; 请稍后重试。';
    } else if (result.no_subtitle_pages.some(page => !result.subtitle_absent_pages.includes(page))) {
      result.reason = 'language_unavailable';
      result.message = '已找到字幕轨，但没有所选语言。';
    } else {
      result.reason = 'subtitle_absent';
      result.message = '字幕接口未返回 CC/AI 字幕轨。';
    }
  } else if (result.track_errors.length) {
    result.status = 'partial';
    result.reason = 'partial';
    result.message = '部分字幕轨处理失败，已保留成功导出的文件。';
  }
  return result;
}

async function extract(request, env) {
  const session = await unseal(readCookie(request, COOKIE_NAME), env);
  if (!session?.cookies?.SESSDATA) return json({ error: 'not_logged_in' }, 401);
  const input = await request.json();
  let fmts;
  try { fmts = normalizeFormats(input.fmts); }
  catch (error) {
    if (error.reason === 'invalid_format')
      return json({ error: 'invalid_format', message: error.message }, 400);
    throw error;
  }
  const urls = String(input.urls || '').match(/https?:\/\/[^\s,，;；。！？!、）)】」』》"'’”…]+/g) || [];
  if (!urls.length || urls.length > MAX_URLS) return json({ error: `请输入 1–${MAX_URLS} 个 B站视频链接` }, 400);
  const langs = Array.isArray(input.langs) && input.langs.length ? input.langs : ['zh'];
  const results = [];
  for (const url of urls) {
    try { results.push(await extractOne(url, fmts, input.pages || 'all', langs, session.cookies)); }
    catch (error) { results.push({ url, status: 'error', reason: error.reason || 'subtitle_api_error',
      message: String(error.message || error), files: [] }); }
  }
  return json({ results });
}

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (path === '/') return new Response(PAGE_HTML,
      { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' } });
    if (!path.startsWith('/api/')) return new Response('Not found', { status: 404 });
    if (request.method === 'POST' && !sameOrigin(request)) return json({ error: 'forbidden' }, 403);
    try {
      if (path === '/api/status' && request.method === 'GET') return status(request, env);
      if (path === '/api/login/start' && request.method === 'POST') return loginStart();
      if (path === '/api/login/poll' && request.method === 'GET') return loginPoll(request, env);
      if (path === '/api/extract' && request.method === 'POST') return extract(request, env);
      return json({ error: 'not_found' }, 404);
    } catch (error) {
      return json({ error: String(error.message || error) }, 502);
    }
  },
};
