(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var THEME_STORAGE_KEY = "biliscribe_theme_pref";
  var DEFAULT_EXAMPLE_URL = "https://www.bilibili.com/video/BV1bx411M7Zx/";
  var URL_RE = /https?:\/\/[^\s,，;；。！？!?、）)】」』》"'’”…]+/g;

  var ICON_COPY = '<span class="copy-ico-slot" aria-hidden="true">'
    + '<svg class="ico-clip" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>'
    + '<svg class="ico-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6L9 17l-5-5"/></svg>'
    + '</span>';

  var ICON_DOWNLOAD = '<svg class="dl-ico" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11m0 0l-4-4m4 4l4-4M5 20h14"/></svg>';

  var ICON_CHEVRON = '<svg class="chev-ico" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';

  var ICON_SUBS = '<svg class="panel-ico" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M4 12h10M4 18h13"/></svg>';

  /* ========================================================================
     UTILITIES
     ======================================================================== */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function renderInlineCode(s) {
    return esc(s).replace(/`([^`\n]+)`/g, '<code class="inline-code">$1</code>');
  }

  function basename(p) {
    return String(p || "").split(/[\\/]/).pop();
  }

  function fmtDate(ts) {
    if (!ts) return "";
    var d = new Date(ts * 1000);
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }

  function fmtDur(sec) {
    sec = Math.max(0, parseInt(sec || 0, 10));
    var h = Math.floor(sec / 3600);
    var m = Math.floor((sec % 3600) / 60);
    var s = sec % 60;
    return h
      ? h + ":" + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0")
      : String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
  }

  function fmtTsSec(sec) {
    sec = Math.max(0, Math.floor(Number(sec) || 0));
    var h = Math.floor(sec / 3600);
    var m = Math.floor((sec % 3600) / 60);
    var s = sec % 60;
    if (h) return String(h).padStart(2, "0") + ":" + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
    return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
  }

  function safeUrl(u) {
    var s = String(u || "").trim();
    return /^https?:\/\//i.test(s) ? s : "";
  }

  function hostOf(u) {
    try {
      return new URL(u).hostname.replace(/^www\./, "");
    } catch (e) {
      return "";
    }
  }

  function displayUrlPath(u) {
    try {
      var parsed = new URL(u);
      var host = parsed.hostname.replace(/^www\./, "");
      var path = (parsed.pathname || "").replace(/\/+$/, "");
      var combined = host + (path && path !== "/" ? path : "");
      return combined.length > 56 ? (combined.slice(0, 53) + "…") : combined;
    } catch (e) {
      return hostOf(u);
    }
  }

  function stripOuterQuotes(text) {
    var s = String(text || "").trim();
    if ((s.startsWith("“") && s.endsWith("”")) || (s.startsWith('"') && s.endsWith('"')) || (s.startsWith("「") && s.endsWith("」"))) {
      return s.slice(1, -1).trim();
    }
    return s;
  }

  function renderJudgmentHtml(text) {
    var raw = String(text || "").trim();
    if (!raw) return "";
    // Protect inline code spans first so semantic highlight never splits code tokens
    var codeSlots = [];
    var safe = esc(raw).replace(/`([^`\n]+)`/g, function (_, code) {
      var key = "\uE000CODE" + codeSlots.length + "\uE001";
      codeSlots.push('<code class="inline-code">' + code + "</code>");
      return key;
    });

    // Conservative semantic highlights (at most 1 span per tone, avoiding nested/overlapping tags)
    var clauses = safe.split(/([，。；！？])/);
    var used = { green: false, red: false, amber: false };
    var greenRe = /(准确指出|物理优势|确实成立|已有公开|基本成立|符合事实|有据支持|真实交付|证据充分)/;
    var negatedRedRe = /(?:未发现|没有发现|不存在|未见|并无|并未|无明显|暂无).{0,10}(?:虚假信息|明显失实|严重失实|直接矛盾|明显错误|与事实相悖|缺乏依据)/;
    var redRe = /(明显失实|虚假信息|严重失实|直接矛盾|并夸大为|大规模普及|缺乏依据|违背常识|明显错误|与事实相悖|彻底淘汰|完全零发热)/;
    var amberRe = /(整体结论偏乐观|缺少关键|需限定|前提缺失|低估了|以偏概全|过于绝对|省略了|需谨慎)/;

    for (var i = 0; i < clauses.length; i += 2) {
      var seg = clauses[i];
      if (!seg || seg.length < 6 || seg.length > 42 || seg.indexOf("\uE000") >= 0) continue;
      if (!used.red && !negatedRedRe.test(seg) && redRe.test(seg)) {
        clauses[i] = '<span class="hl-red">' + seg + "</span>";
        used.red = true;
      } else if (!used.green && greenRe.test(seg)) {
        clauses[i] = '<span class="hl-green">' + seg + "</span>";
        used.green = true;
      } else if (!used.amber && amberRe.test(seg)) {
        clauses[i] = '<span class="hl-amber">' + seg + "</span>";
        used.amber = true;
      }
    }
    var out = clauses.join("");
    for (var k = 0; k < codeSlots.length; k++) {
      out = out.replace("\uE000CODE" + k + "\uE001", function () { return codeSlots[k]; });
    }
    return out;
  }

  function isValidTimestamp(ts) {
    var raw = String(ts || "").trim();
    if (!/^\d{1,2}:\d{2}(?::\d{2})?$/.test(raw)) return false;
    var parts = raw.split(":").map(Number);
    if (parts.length === 2) return parts[1] < 60;
    if (parts.length === 3) return parts[1] < 60 && parts[2] < 60;
    return false;
  }

  function parseTsSec(ts) {
    if (!isValidTimestamp(ts)) return -1;
    var parts = String(ts || "").trim().split(":").map(Number);
    if (parts.length === 2) return parts[0] * 60 + parts[1];
    if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
    return -1;
  }

  function cleanProvField(val) {
    var s = String(val == null ? "" : val).trim();
    if (!s || s.toLowerCase() === "unknown") return "";
    return s;
  }

  function formatAsrProvenance(prov) {
    if (!prov || typeof prov !== "object") return null;
    var model = cleanProvField(prov.model_id) || cleanProvField(prov.model);
    var device = cleanProvField(prov.actual_device) || cleanProvField(prov.device) || cleanProvField(prov.requested_device);
    var tsSource = cleanProvField(prov.timestamp_source);
    var shortModel = model ? model.split("/").pop() : "";
    var parts = [];
    if (shortModel) parts.push(shortModel);
    if (device) parts.push(device);
    if (tsSource) parts.push(tsSource);
    return { model: model, shortModel: shortModel, device: device, tsSource: tsSource, parts: parts };
  }

  function toast(msg, type) {
    type = type || "info";
    var box = $("toasts");
    if (!box) return;
    var el = document.createElement("div");
    el.className = "toast-item " + type;
    el.innerHTML = '<span class="toast-dot"></span><span>' + esc(msg) + "</span>";
    box.appendChild(el);
    setTimeout(function () {
      el.style.opacity = "0";
      el.style.transform = "translate3d(0, 6px, 0)";
      el.style.transition = "opacity 240ms ease, transform 240ms ease";
      setTimeout(function () { el.remove(); }, 260);
    }, 3200);
  }
  window.BiliScribeToast = toast;

  function triggerCopyFeedback(btn, okText) {
    if (!btn) return;
    var lbl = btn.querySelector(".copy-lbl");
    var prev = btn.getAttribute("data-orig-label") || (lbl ? lbl.textContent : "");
    if (!btn.getAttribute("data-orig-label") && prev) btn.setAttribute("data-orig-label", prev);
    btn.classList.add("copied");
    if (lbl && okText) lbl.textContent = okText;
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(function () {
      btn.classList.remove("copied");
      if (lbl && prev) lbl.textContent = prev;
    }, 1600);
  }

  function copyText(text, btn, okToast, okBtnLabel) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () {
        triggerCopyFeedback(btn, okBtnLabel || "已复制");
        if (okToast) toast(okToast, "ok");
        return true;
      }).catch(function () {
        return fallbackCopy(text, btn, okToast, okBtnLabel);
      });
    }
    return Promise.resolve(fallbackCopy(text, btn, okToast, okBtnLabel));
  }

  function fallbackCopy(text, btn, okToast, okBtnLabel) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      triggerCopyFeedback(btn, okBtnLabel || "已复制");
      if (okToast) toast(okToast, "ok");
      return true;
    } catch (e) {
      return false;
    }
  }

  function downloadTextFile(filename, content) {
    var blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  /* ========================================================================
     APPLICATION STATE
     ======================================================================== */
  var state = {
    // Theme
    themePref: document.documentElement.getAttribute("data-theme-pref") || "dark",
    themeResolved: document.documentElement.getAttribute("data-theme") || "dark",
    isVT: false,

    // Account & Service
    authChecking: true,
    hasLocalCred: false,
    logged: false,
    offline: false,
    uname: "",
    expires: null,
    outDir: "",
    version: "",

    // Command Bar & Extraction Params
    popOpen: false,
    fmts: ["md"],
    langMode: "zh",
    pages: "all",
    asrServerEnabled: true,
    asrLocal: true,

    // AI Settings & Session Toggle (Session toggle NEVER overwrites enabled_by_default)
    settings: null,
    settingsDraft: null,
    themeDraft: "dark",
    engines: [],
    aiEnabled: false,
    persistedDefaultOn: false,
    selectedEngine: "codex",
    strictness: "balanced",
    settingsModalEngine: "codex",

    // Workspace Mode: 'idle' | 'running_extract' | 'running_audit' | 'audit_error' | 'subtitles' | 'report'
    mode: "idle",

    // Active Extraction Job & Results
    extractJobTimer: null,
    extractRunning: null,
    lastExtractJob: null,
    activeResultIdx: 0,
    activeTrackIdx: 0,
    subSearchQuery: "",

    // Active Audit Job & Report
    auditPollTimer: null,
    auditHeartbeatTimer: null,
    auditLastActivityAt: 0,
    auditLastActivityCount: 0,
    activeAuditId: null,
    auditRunning: null,
    auditError: null,
    lastAuditRequest: null,
    currentReport: null,
    reportPage: "overview", // 'overview' | 'claims'
    claimFilter: "all",
    selectedClaimIdx: 0,
    claimSwitchDir: 1,
    rhetoricOpen: false,
    anomaliesOpen: false,
    keyPointsOpen: false,
    summaryExpanded: false,
    methodNoteOpen: false,

    // History & Drawers
    historyItems: [],
    historyTotal: 0,
    sheetMode: null, // 'history' | 'transcript' | null
    sheetSearch: "",
    sheetHighlightTs: null,

    // QR Login
    qrPollTimer: null
  };

  /* ========================================================================
     THEME ENGINE — LOCKED STYLE A (FEATHERED RADIAL WAVE, 820ms, 260px FEATHER)
     ======================================================================== */
  function resolveTheme(pref) {
    if (pref === "light") return "light";
    if (pref === "system") {
      return (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches) ? "light" : "dark";
    }
    return "dark";
  }

  function applyTheme(nextPref, opts) {
    opts = opts || {};
    var nextResolved = resolveTheme(nextPref);
    var changed = nextResolved !== state.themeResolved;
    state.themePref = nextPref;
    state.themeResolved = nextResolved;
    document.documentElement.setAttribute("data-theme-pref", nextPref);
    if (!opts.skipPersist) {
      try { localStorage.setItem(THEME_STORAGE_KEY, nextPref); } catch (e) {}
    }

    var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!opts.animate || !changed || !document.startViewTransition || reduced || state.isVT) {
      document.documentElement.setAttribute("data-theme", nextResolved);
      return;
    }

    state.isVT = true;
    var root = document.documentElement;
    var btn = $("themeWaveBtn");
    var rect = btn ? btn.getBoundingClientRect() : { left: 136, top: 15, width: 64, height: 30 };
    var x = Math.round(rect.left + rect.width / 2);
    var y = Math.round(rect.top + rect.height / 2);
    var maxR = Math.ceil(Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y)));

    root.style.setProperty("--vx", x + "px");
    root.style.setProperty("--vy", y + "px");
    root.style.setProperty("--vr-end", (maxR + 280) + "px");
    root.setAttribute("data-vt-style", "feather");
    root.classList.add("vt-running");

    var vt = document.startViewTransition(function () {
      root.setAttribute("data-theme", nextResolved);
    });

    vt.finished.finally(function () {
      root.classList.remove("vt-running");
      root.removeAttribute("data-vt-style");
      state.isVT = false;
      if (btn) {
        btn.classList.remove("echo", "icon-spin");
        void btn.offsetWidth;
        btn.classList.add("echo", "icon-spin");
        setTimeout(function () { btn.classList.remove("echo"); }, 540);
        setTimeout(function () { btn.classList.remove("icon-spin"); }, 440);
      }
    });
  }

  if (window.matchMedia) {
    var sysMq = window.matchMedia("(prefers-color-scheme: light)");
    var onSysChange = function () {
      if (state.themePref === "system") {
        applyTheme("system", { animate: false, skipPersist: true });
      }
    };
    if (sysMq.addEventListener) sysMq.addEventListener("change", onSysChange);
    else if (sysMq.addListener) sysMq.addListener(onSysChange);
  }

  /* ========================================================================
     ACCOUNT & STATUS
     ======================================================================== */
  function syncAsrServerState(enabled) {
    if (typeof enabled !== "boolean") return;
    state.asrServerEnabled = enabled;
    var toggle = $("asrToggle");
    var swLabel = $("asrSwitchLabel");
    var hint = $("asrHintText");
    if (!enabled) {
      state.asrLocal = false;
      if (toggle) {
        toggle.checked = false;
        toggle.disabled = true;
      }
      if (swLabel) {
        swLabel.classList.add("disabled");
        swLabel.title = "服务端未启用本地 ASR（BILISCRIBE_ASR_ENABLED=false）";
      }
      if (hint) {
        hint.textContent = "服务端已禁用本地 ASR（BILISCRIBE_ASR_ENABLED=false）；当前仅提取已有 CC / AI 字幕，如需启用请配置环境变量后重启服务。";
        hint.classList.add("warn");
      }
    } else {
      if (toggle) {
        toggle.disabled = false;
        toggle.checked = state.asrLocal;
      }
      if (swLabel) {
        swLabel.classList.remove("disabled");
        swLabel.title = "仅在确认无字幕轨且本机启用可选 ASR 依赖时触发";
      }
      if (hint) {
        hint.textContent = "本机页面优先提取视频已有的 CC / AI 字幕；仅在成功确认无字幕轨且已启用时，才回退到需可选依赖的本地 ASR。云端服务仍只提取已有字幕。";
        hint.classList.remove("warn");
      }
    }
    syncCommandUI();
  }

  function renderAccount() {
    var area = $("acctArea");
    var mobLogin = $("mobLoginBtn");
    if (!area) return;
    if (state.authChecking) {
      var checkTxt = state.uname ? ("校验 " + state.uname + "…") : "校验登录态…";
      area.innerHTML = '<span class="soft-btn auth-checking-pill" id="acctCheckingPill" title="正在向 B 站校验当前登录态">'
        + '<span class="dot-status"></span><span>' + esc(checkTxt) + "</span></span>";
      if (mobLogin) mobLogin.textContent = "校验中…";
    } else if (state.logged) {
      var av = esc((state.uname || "?").charAt(0));
      var expTip = state.expires ? ("凭证有效至 " + fmtDate(state.expires) + "，点击可重新扫码") : "已登录，点击可重新扫码";
      area.innerHTML = '<button type="button" class="soft-btn btn-panel tactile" id="acctChip" title="' + esc(expTip) + '">'
        + '<span class="acct-avatar">' + av + "</span><span>" + esc(state.uname) + "</span></button>";
      $("acctChip").onclick = function () { openLogin("重新扫码登录", "新登录将替换本机当前账号凭证"); };
      if (mobLogin) mobLogin.textContent = state.uname || "已登录";
    } else if (state.offline) {
      area.innerHTML = '<button type="button" class="soft-btn btn-panel tactile" id="acctChip" title="网络异常，登录态未校验">'
        + '<span class="dot-status"></span><span>离线</span></button>';
      $("acctChip").onclick = function () { openLogin("扫码登录 B 站账号", "网络异常，可重新扫码或刷新重试"); };
      if (mobLogin) mobLogin.textContent = "离线";
    } else {
      area.innerHTML = '<button type="button" class="soft-btn btn-panel tactile" id="loginTopBtn">'
        + '<svg class="panel-ico" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3M21 17v4h-4"/></svg>'
        + "<span>扫码登录</span></button>";
      $("loginTopBtn").onclick = function () { openLogin(); };
      if (mobLogin) mobLogin.textContent = "扫码登录";
    }
    if (state.mode === "idle") renderStage();
  }

  function applyStatusPayload(d, markChecked) {
    if (!d) return;
    if (typeof d.asr_enabled === "boolean") syncAsrServerState(d.asr_enabled);
    if (d.output_dir) state.outDir = d.output_dir;
    if (d.version) state.version = d.version;
    if (d.expires !== undefined) state.expires = d.expires || null;
    if (d.uname || d.saved_uname) state.uname = d.uname || d.saved_uname || "";
    if (d.has_credentials !== undefined) state.hasLocalCred = !!d.has_credentials;
    if (markChecked) {
      state.authChecking = false;
      state.logged = !!d.logged_in;
      state.offline = !!d.offline;
      state.uname = d.uname || d.saved_uname || "";
    }
    renderAccount();
  }

  function loadStatus() {
    state.authChecking = true;
    renderAccount();
    return fetch("/api/status?quick=1", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (q) {
        if (q && q.logged_in && q.verifying === false) {
          applyStatusPayload(q, true);
          return;
        }
        applyStatusPayload(q, false);
        return fetch("/api/status", { cache: "no-store" })
          .then(function (r) { return r.json(); })
          .then(function (d) { applyStatusPayload(d, true); });
      })
      .catch(function () {
        state.authChecking = false;
        renderAccount();
        toast("无法连接本地服务，请确认 BiliScribe 正在运行", "err");
      });
  }

  /* ========================================================================
     QR LOGIN MODAL
     ======================================================================== */
  function openLogin(title, sub) {
    $("loginTitle").textContent = title || "扫码登录 B 站账号";
    $("loginSub").textContent = sub || "字幕提取需要登录 B 站，凭证仅保存在本机，有效期约 180 天。";
    var m = $("loginMask");
    m.classList.add("open");
    m.setAttribute("aria-hidden", "false");
    startQR();
  }

  function closeLogin() {
    if (state.qrPollTimer) { clearInterval(state.qrPollTimer); state.qrPollTimer = null; }
    var m = $("loginMask");
    m.classList.remove("open");
    m.setAttribute("aria-hidden", "true");
  }

  function setScanState(cls, text) {
    $("scanState").className = "v-badge " + cls;
    $("scanText").textContent = text;
  }

  function startQR() {
    if (state.qrPollTimer) { clearInterval(state.qrPollTimer); state.qrPollTimer = null; }
    var box = $("qrBox");
    box.className = "qr-box";
    box.innerHTML = '<div class="qr-loading" id="qrLoading">正在生成二维码…</div><img id="qrImg" alt="B站登录二维码" hidden>';
    setScanState("neutral", "正在生成二维码…");
    fetch("/api/login/start", { method: "POST" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d.qr) throw new Error(d.error || "生成失败");
        var loadingEl = $("qrLoading");
        if (loadingEl) loadingEl.remove();
        var img = $("qrImg");
        if (img) {
          img.src = d.qr;
          img.hidden = false;
        }
        setScanState("caution", "等待手机 B 站扫码…");
        state.qrPollTimer = setInterval(pollQR, 2000);
      })
      .catch(function (e) {
        var boxEl = $("qrBox");
        if (boxEl) {
          boxEl.className = "qr-box expired";
          boxEl.innerHTML = '<span>二维码生成失败</span><button type="button" class="soft-btn rect primary btn-cta tactile" id="qrRetryBtn">重新生成</button>';
          if ($("qrRetryBtn")) $("qrRetryBtn").onclick = startQR;
        }
        setScanState("false", "二维码生成失败：" + e.message);
      });
  }

  function pollQR() {
    fetch("/api/login/poll", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d.state === "scanned") {
          setScanState("credible", "已扫码，请在手机上点击确认登录");
        } else if (d.state === "success") {
          clearInterval(state.qrPollTimer);
          state.qrPollTimer = null;
          setScanState("credible", "登录成功：" + (d.uname || ""));
          toast("欢迎，" + (d.uname || "B站用户") + "，登录凭证已保存", "ok");
          loadStatus();
          setTimeout(closeLogin, 650);
        } else if (d.state === "expired") {
          clearInterval(state.qrPollTimer);
          state.qrPollTimer = null;
          var box = $("qrBox");
          box.className = "qr-box expired";
          box.innerHTML = '<span>二维码已过期</span><button type="button" class="soft-btn rect primary btn-cta tactile" id="qrRetryBtn">重新生成</button>';
          $("qrRetryBtn").onclick = startQR;
          setScanState("neutral", "请点击重新生成二维码");
        }
      })
      .catch(function () {});
  }

  /* ========================================================================
     AI SETTINGS & ENGINE STATE
     ======================================================================== */
  function engineInfo(id) {
    for (var i = 0; i < state.engines.length; i++) {
      if (state.engines[i].id === id) return state.engines[i];
    }
    return { id: id, name: id, short_name: id, installed: false, install_hint: "" };
  }

  function loadAuditSettings() {
    return fetch("/api/audit/settings", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        state.settings = data.settings;
        state.engines = data.engines || [];
        state.selectedEngine = data.settings.engine_id || "codex";
        state.strictness = data.settings.strictness || "balanced";
        state.aiEnabled = !!data.settings.enabled_by_default;
        state.persistedDefaultOn = !!data.settings.enabled_by_default;
        state.settingsModalEngine = state.selectedEngine;
        syncCommandUI();
        renderTopEnginePill();
        renderPopoverEnginePills();
        renderPopoverStrictness();
        if (state.mode === "idle") renderStage();
      })
      .catch(function () {});
  }

  function saveQuickPref(patch) {
    fetch("/api/audit/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch)
    })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        state.settings = d.settings;
        state.engines = d.engines || state.engines;
        renderTopEnginePill();
        renderPopoverEnginePills();
      })
      .catch(function () {});
  }

  function renderTopEnginePill() {
    var dot = $("topEngineDot");
    var lbl = $("topEngineLabel");
    var mobBtn = $("mobSettingsBtn");
    var info = engineInfo(state.selectedEngine);
    var shortName = info.short_name || info.name || state.selectedEngine;
    var statusText = shortName + (info.installed ? " 就绪" : " 未检测");
    if (dot) dot.className = "dot-status" + (info.installed ? " ok" : "");
    if (lbl) lbl.textContent = statusText;
    if (mobBtn) {
      mobBtn.innerHTML = '<span class="dot-status' + (info.installed ? " ok" : "") + '"></span><span>' + esc(statusText) + "</span>";
    }
  }

  function renderPopoverEnginePills() {
    var box = $("popoverEnginePills");
    if (!box) return;
    box.innerHTML = state.engines.map(function (e) {
      var on = e.id === state.selectedEngine ? " on" : "";
      var ready = e.installed ? " ready" : "";
      var tip = e.installed ? ("已检测到：" + e.executable) : ("未检测到 · " + (e.install_hint || "点击设置配置路径"));
      return '<button type="button" class="opt-chip tactile' + on + '" data-eid="' + esc(e.id) + '" title="' + esc(tip) + '">'
        + '<span class="edot' + ready + '"></span>' + esc(e.short_name || e.name) + "</button>";
    }).join("");
    box.querySelectorAll("[data-eid]").forEach(function (btn) {
      btn.onclick = function () {
        state.selectedEngine = btn.getAttribute("data-eid");
        renderPopoverEnginePills();
        renderTopEnginePill();
        saveQuickPref({ engine_id: state.selectedEngine });
      };
    });
  }

  function renderPopoverStrictness() {
    document.querySelectorAll("#strictChips [data-strict]").forEach(function (b) {
      var on = b.getAttribute("data-strict") === state.strictness;
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  /* ========================================================================
     COMMAND CAPSULE & POPOVER SYNC
     ======================================================================== */
  function getUrlsText() {
    var batch = ($("batchUrls") ? $("batchUrls").value : "").trim();
    var single = ($("urlInput") ? $("urlInput").value : "").trim();
    if (batch) return batch;
    return single;
  }

  function syncUrlInputs(source) {
    var singleEl = $("urlInput");
    var batchEl = $("batchUrls");
    if (source === "single" && singleEl && batchEl) {
      var v = singleEl.value;
      if (!/^已填\s+\d+\s+个链接$/.test(v.trim())) {
        batchEl.value = v;
      }
    } else if (source === "batch" && singleEl && batchEl) {
      var lines = batchEl.value.split(/\r?\n/).map(function (s) { return s.trim(); }).filter(Boolean);
      if (lines.length <= 1) singleEl.value = lines[0] || "";
      else singleEl.value = "已填 " + lines.length + " 个链接";
    }
    var text = getUrlsText();
    var raw = text.match(URL_RE) || [];
    var n = raw.filter(function (u) { return /bilibili\.com|b23\.tv/.test(u); }).length;
    var cnt = $("urlCountLabel");
    if (cnt) cnt.textContent = n ? ("已识别 " + n + " 个链接") : "";
  }

  function syncCommandUI() {
    var effectiveAsr = state.asrServerEnabled && state.asrLocal;
    var summary = state.fmts.map(function (f) { return f.toUpperCase(); }).join("+")
      + (effectiveAsr ? " · ASR" : "");
    if ($("paramSummary")) $("paramSummary").textContent = summary;
    if ($("aiToggle")) $("aiToggle").checked = state.aiEnabled;
    if ($("goBtnText")) $("goBtnText").textContent = state.aiEnabled ? "开始核查" : "提取字幕";
    if ($("paramBtn")) {
      $("paramBtn").classList.toggle("open", state.popOpen);
      $("paramBtn").setAttribute("aria-expanded", state.popOpen ? "true" : "false");
    }
    if ($("cmdPopover")) {
      $("cmdPopover").classList.toggle("open", state.popOpen);
      $("cmdPopover").setAttribute("aria-hidden", state.popOpen ? "false" : "true");
    }
    if ($("popAiGroup")) {
      $("popAiGroup").classList.toggle("dimmed", !state.aiEnabled);
    }

    var isRunning = state.mode === "running_extract" || state.mode === "running_audit";
    if ($("cmdIdleRow")) $("cmdIdleRow").style.display = isRunning ? "none" : "flex";
    if ($("cmdLiveRow")) $("cmdLiveRow").style.display = isRunning ? "flex" : "none";
    if (isRunning) updateLiveCommandCapsule();
    syncPageSwitchUI();
  }

  function isDualPageReportActive() {
    return state.mode === "report"
      && state.aiEnabled
      && !!state.currentReport
      && state.currentReport.parse_mode !== "markdown_fallback";
  }

  function syncPageSwitchUI() {
    var active = isDualPageReportActive();
    var claimsCnt = active ? ((state.currentReport.claims || []).length) : 0;
    var desktopSw = $("pageSwitch");
    var mobileWrap = $("mobilePageSwitchWrap");
    if (desktopSw) desktopSw.hidden = !active;
    if (mobileWrap) mobileWrap.hidden = !active;
    if ($("pageSwitchClaimsCnt")) $("pageSwitchClaimsCnt").textContent = String(claimsCnt);
    if ($("mobilePageSwitchClaimsCnt")) $("mobilePageSwitchClaimsCnt").textContent = String(claimsCnt);

    document.querySelectorAll("[data-report-page]").forEach(function (btn) {
      var p = btn.getAttribute("data-report-page");
      var on = p === state.reportPage;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function switchReportPage(page, opts) {
    opts = opts || {};
    var next = page === "claims" ? "claims" : "overview";
    if (!isDualPageReportActive()) return;
    var changed = state.reportPage !== next;
    state.reportPage = next;
    syncPageSwitchUI();
    if (changed || opts.force) {
      if (!opts.noScroll) {
        window.scrollTo({ top: 0, behavior: "auto" });
      }
      renderStage();
    }
  }

  function updateLiveCommandCapsule() {
    if (state.mode === "running_extract" && state.extractRunning) {
      var j = state.extractRunning;
      var pct = Math.max(0, Math.min(100, Number(j.percent) || 0));
      $("cmdLiveStage").textContent = j.status === "queued" ? "排队中" : "提取字幕";
      $("cmdLiveQuery").textContent = j.stage_label || "正在处理…";
      $("cmdLivePct").textContent = j.status === "queued" ? "等待" : (pct + "%");
      $("cmdProgressFill").style.width = (j.status === "queued" ? 8 : Math.max(6, pct)) + "%";
      $("cmdCancelBtn").style.display = "none";
    } else if (state.mode === "running_audit" && state.auditRunning) {
      var a = state.auditRunning;
      var stagePct = { queued: 8, preparing: 18, launching: 28, analyzing: 46, researching: 72, synthesizing: 92, done: 100 };
      var apct = stagePct[a.stage] || 22;
      if (a.stage === "researching" && a.tool_calls > 0) {
        apct = Math.min(88, 56 + a.tool_calls * 3);
      }
      var acts = a.activities || [];
      var latest = acts.length ? acts[acts.length - 1].replace(/^\[[^\]]+\]\s*/, "") : (a.stage_label || "准备中…");
      var silentSec = state.auditLastActivityAt ? Math.floor((Date.now() - state.auditLastActivityAt) / 1000) : 0;
      if (silentSec >= 8) {
        latest = "引擎深度推理中… 已静默等待 " + silentSec + "s（生成最终 JSON 前可能暂无流式输出）";
      }
      $("cmdLiveStage").textContent = a.stage_label || "AI 核查中";
      $("cmdLiveQuery").textContent = latest;
      $("cmdLivePct").textContent = fmtDur(a.elapsed_seconds || 0);
      $("cmdProgressFill").style.width = apct + "%";
      $("cmdCancelBtn").style.display = "inline-flex";
    }
  }

  function closePopover() {
    if (!state.popOpen) return;
    state.popOpen = false;
    syncCommandUI();
  }

  /* ========================================================================
     EXTRACTION WORKFLOW (100% PARITY WITH /api/extract & /api/jobs/{id})
     ======================================================================== */
  var JOB_TERMINAL = { done: 1, partial: 1, error: 1, need_login: 1, no_subtitle: 1, asr_error: 1, asr_empty: 1 };
  var EXTRACT_STEP = { video_info: 0, checking_subtitles: 0, subtitles: 0, audio: 1, model: 2, asr: 2, transcribe: 2, export: 3, page_done: 3, done: 3 };

  function stopExtractPoll() {
    if (state.extractJobTimer) { clearTimeout(state.extractJobTimer); state.extractJobTimer = null; }
  }

  function startExtract() {
    closePopover();
    var urls = getUrlsText();
    if (!urls) {
      toast("请先粘贴 B 站视频链接或 BV 号", "err");
      if ($("urlInput")) $("urlInput").focus();
      return;
    }
    if (!state.fmts.length) {
      toast("至少选择一种导出格式", "err");
      return;
    }
    var langs = state.langMode === "all" ? ["all"] : [state.langMode];
    var pagesVal = ($("pagesInput") ? $("pagesInput").value.trim() : "") || "all";

    stopAuditPoll();
    stopExtractPoll();
    state.auditError = null;
    state.mode = "running_extract";
    state.extractRunning = {
      status: "queued",
      stage: "queued",
      stage_label: "已提交作业，等待执行…",
      percent: 0,
      elapsed_seconds: 0,
      logs: ["已提交字幕提取作业…"]
    };
    syncCommandUI();
    renderStage();

    fetch("/api/extract", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        urls: urls,
        fmts: state.fmts,
        pages: pagesVal,
        langs: langs,
        asr_local: state.asrServerEnabled ? state.asrLocal : false
      })
    })
      .then(function (r) {
        if (r.status === 401) {
          closeLogin();
          openLogin();
          throw new Error("未登录");
        }
        return r.json();
      })
      .then(function (d) {
        if (d.error) {
          toast(d.message || d.error, "err");
          restoreIdleOrPrevious();
          return;
        }
        pollExtractJob(d.job_id);
      })
      .catch(function (e) {
        if (e.message !== "未登录") toast("提交失败：" + e.message, "err");
        restoreIdleOrPrevious();
      });
  }

  function restoreIdleOrPrevious() {
    if (state.auditError) state.mode = "audit_error";
    else if (state.aiEnabled && state.currentReport) state.mode = "report";
    else if (hasTranscriptAvailable()) state.mode = "subtitles";
    else state.mode = "idle";
    syncCommandUI();
    renderStage();
  }

  function pollExtractJob(jobId) {
    stopExtractPoll();
    var failures = 0;
    var MAX_FAILURES = 3;

    function tick() {
      fetch("/api/jobs/" + encodeURIComponent(jobId), { cache: "no-store" })
        .then(function (r) {
          if (r.status === 404) {
            var err = new Error("任务记录已失效，请重新开始提取");
            err.permanent = true;
            throw err;
          }
          if (!r.ok) throw new Error("HTTP " + r.status);
          return r.json();
        })
        .then(function (j) {
          if (j.error) {
            var err = new Error(j.error);
            err.permanent = true;
            throw err;
          }
          failures = 0;
          state.extractRunning = j;
          updateLiveCommandCapsule();
          renderStage();

          if (JOB_TERMINAL[j.status]) {
            stopExtractPoll();
            finishExtractJob(j);
          } else {
            state.extractJobTimer = setTimeout(tick, 900);
          }
        })
        .catch(function (err) {
          failures++;
          if (err.permanent || failures >= MAX_FAILURES) {
            stopExtractPoll();
            toast(err.message || "任务状态连接中断，请检查本地服务", "err");
            restoreIdleOrPrevious();
            return;
          }
          state.extractJobTimer = setTimeout(tick, 700 * failures);
        });
    }
    tick();
  }

  function validTracksOf(result) {
    var tracks = (result && result.track_results) || [];
    var list = [];
    tracks.forEach(function (t, idx) {
      if (t && t.status === "ok" && t.body && t.body.length) {
        list.push({ index: idx, track: t });
      }
    });
    return list;
  }

  function finishExtractJob(j) {
    state.lastExtractJob = j;
    state.activeResultIdx = 0;
    var firstValid = j.results && j.results[0] ? validTracksOf(j.results[0]) : [];
    state.activeTrackIdx = firstValid.length ? firstValid[0].index : 0;
    state.subSearchQuery = "";
    state.auditError = null;

    // Isolate currentReport when a new video is extracted so an unrelated old report never leaks back
    var firstBvid = (j.results && j.results[0] && j.results[0].bvid) || "";
    if (state.currentReport) {
      var prevBvid = (state.currentReport.meta && state.currentReport.meta.bvid) || "";
      if (!firstBvid || prevBvid !== firstBvid) {
        state.currentReport = null;
      }
    }

    var fileN = (j.results || []).reduce(function (acc, r) { return acc + (r.files || []).length; }, 0);
    if (j.status === "need_login") {
      toast("登录已失效，请重新扫码", "err");
      openLogin();
      restoreIdleOrPrevious();
      return;
    }
    if (j.status === "done") toast("字幕提取完成，共导出 " + fileN + " 个文件", "ok");
    else if (j.status === "partial") toast("部分完成，已保留 " + fileN + " 个成功文件", "info");
    else if (j.status === "no_subtitle") toast("未找到可导出的 CC / AI 字幕", "info");
    else if (j.status === "asr_empty") toast("本地 ASR 已执行，但未识别到文字", "info");
    else toast("字幕提取未完成，请查看详情", "err");

    // Auto-start AI audit ONLY when AI switch is ON and single video + single valid track
    if (state.aiEnabled) {
      var results = j.results || [];
      if (results.length === 1 && firstValid.length === 1) {
        startAudit(j.id, 0, firstValid[0].index);
        return;
      }
      var anyValid = results.some(function (r) { return validTracksOf(r).length > 0; });
      if (anyValid) {
        toast("检测到批量或多 P 字幕，请在下方切换轨道并点击「对此字幕启动 AI 核查」", "info");
      }
    }

    state.mode = "subtitles";
    syncCommandUI();
    renderStage();
  }

  /* ========================================================================
     AI AUDIT WORKFLOW (/api/audit/jobs & /api/audit/prompt-package)
     ======================================================================== */
  var AUDIT_STAGE_IDX = {
    queued: 0, preparing: 0, launching: 0,
    analyzing: 1, researching: 2, synthesizing: 3, done: 3
  };

  function stopAuditPoll() {
    if (state.auditPollTimer) { clearTimeout(state.auditPollTimer); state.auditPollTimer = null; }
    if (state.auditHeartbeatTimer) { clearInterval(state.auditHeartbeatTimer); state.auditHeartbeatTimer = null; }
  }

  function startAuditHeartbeat() {
    if (state.auditHeartbeatTimer) { clearInterval(state.auditHeartbeatTimer); state.auditHeartbeatTimer = null; }
    state.auditLastActivityAt = Date.now();
    state.auditLastActivityCount = 0;
    state.auditHeartbeatTimer = setInterval(function () {
      if (state.mode !== "running_audit" || !state.auditRunning) {
        if (state.auditHeartbeatTimer) { clearInterval(state.auditHeartbeatTimer); state.auditHeartbeatTimer = null; }
        return;
      }
      state.auditRunning.elapsed_seconds = (Number(state.auditRunning.elapsed_seconds) || 0) + 1;
      updateLiveCommandCapsule();
      var elapsedEl = $("liveAuditElapsed");
      if (elapsedEl) elapsedEl.textContent = "已用时 " + fmtDur(state.auditRunning.elapsed_seconds);
      var hbEl = $("liveAuditHeartbeat");
      var silentSec = state.auditLastActivityAt ? Math.floor((Date.now() - state.auditLastActivityAt) / 1000) : 0;
      if (hbEl) {
        if (silentSec >= 8) {
          hbEl.style.display = "flex";
          var hbTxt = $("liveAuditHeartbeatText");
          if (hbTxt) hbTxt.textContent = "引擎深度推理中… 已静默等待 " + silentSec + "s（部分本地引擎在输出最终 JSON 前无中间流式日志，请稍候）";
        } else {
          hbEl.style.display = "none";
        }
      }
    }, 1000);
  }

  function showAuditError(errInfo) {
    var status = (errInfo && errInfo.status) || "error";
    var info = engineInfo((errInfo && errInfo.engine_id) || state.selectedEngine);
    var errText = (errInfo && (errInfo.error || errInfo.message))
      || (errInfo && errInfo.stage_label)
      || (status === "timeout" ? "本地 AI 引擎核查超时，请重试或调大超时上限。" : (status === "cancelled" ? "已取消本次 AI 核查。" : "本地 AI 引擎核查失败。"));
    state.auditError = {
      status: status,
      error: errText,
      stage_label: (errInfo && errInfo.stage_label) || "",
      engine_id: (errInfo && errInfo.engine_id) || state.selectedEngine,
      engine_name: (errInfo && errInfo.engine_name) || info.name || state.selectedEngine,
      strictness_label: (errInfo && (errInfo.strictness_label || errInfo.strictness)) || state.strictness,
      elapsed_seconds: (errInfo && errInfo.elapsed_seconds) || 0,
      tool_calls: (errInfo && errInfo.tool_calls) || 0,
      activities: (errInfo && errInfo.activities) || [],
      video: (errInfo && errInfo.video) || null
    };
    state.mode = "audit_error";
    syncCommandUI();
    renderStage();
  }

  function retryLastAudit() {
    var req = state.lastAuditRequest;
    if (!req) {
      var src = activeSubtitleSource();
      if (src && src.origin === "extract") {
        startAudit(src.jobId, src.resultIndex, src.trackIndex);
        return;
      }
      if (src && src.lines && src.lines.length) {
        startAuditFromManualTranscript(src.meta, src.rawBody);
        return;
      }
      toast("暂无可重试的字幕上下文，请重新提取视频链接", "info");
      return;
    }
    if (req.type === "extract") {
      startAudit(req.extractJobId, req.resultIndex, req.trackIndex);
    } else if (req.type === "manual") {
      startAuditFromManualTranscript(req.meta, req.body);
    }
  }

  function startAudit(extractJobId, resultIndex, trackIndex) {
    var focusNote = ($("focusNoteInput") ? $("focusNoteInput").value : "").trim();
    var info = engineInfo(state.selectedEngine);
    state.lastAuditRequest = {
      type: "extract",
      extractJobId: extractJobId,
      resultIndex: resultIndex,
      trackIndex: trackIndex
    };
    if (!info.installed) {
      toast("本机尚未检测到 " + (info.name || state.selectedEngine) + "，请配置路径或使用「复制核查包」", "err");
      openSettingsModal(state.selectedEngine);
      return;
    }

    stopAuditPoll();
    state.auditError = null;
    state.aiEnabled = true;
    state.mode = "running_audit";
    state.auditRunning = {
      status: "queued",
      stage: "preparing",
      stage_label: "正在提交 AI 核查任务…",
      engine_id: state.selectedEngine,
      engine_name: info.name,
      strictness: state.strictness,
      tool_calls: 0,
      elapsed_seconds: 0,
      activities: ["正在提交 AI 核查任务…"]
    };
    startAuditHeartbeat();
    syncCommandUI();
    renderStage();

    fetch("/api/audit/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        extract_job_id: extractJobId,
        result_index: resultIndex,
        track_index: trackIndex,
        engine_id: state.selectedEngine,
        strictness: state.strictness,
        focus_note: focusNote
      })
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok || res.data.error) {
          stopAuditPoll();
          var msg = res.data.message || res.data.error || "启动核查失败";
          toast(msg, "err");
          showAuditError({ status: "error", error: msg, engine_id: state.selectedEngine });
          return;
        }
        state.activeAuditId = res.data.audit_id;
        pollAuditJob(res.data.audit_id);
      })
      .catch(function (e) {
        stopAuditPoll();
        var msg = "提交核查失败：" + e.message;
        toast(msg, "err");
        showAuditError({ status: "error", error: msg, engine_id: state.selectedEngine });
      });
  }

  function startAuditFromManualTranscript(meta, body) {
    var focusNote = ($("focusNoteInput") ? $("focusNoteInput").value : "").trim();
    var info = engineInfo(state.selectedEngine);
    state.lastAuditRequest = {
      type: "manual",
      meta: meta,
      body: body
    };
    if (!info.installed) {
      toast("本机尚未检测到 " + (info.name || state.selectedEngine) + "，请先配置路径", "err");
      openSettingsModal(state.selectedEngine);
      return;
    }

    stopAuditPoll();
    state.auditError = null;
    state.aiEnabled = true;
    state.mode = "running_audit";
    state.auditRunning = {
      status: "queued",
      stage: "preparing",
      stage_label: "正在提交 AI 核查任务…",
      engine_id: state.selectedEngine,
      engine_name: info.name,
      strictness: state.strictness,
      tool_calls: 0,
      elapsed_seconds: 0,
      activities: ["正在提交 AI 核查任务…"]
    };
    startAuditHeartbeat();
    syncCommandUI();
    renderStage();

    fetch("/api/audit/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        manual: {
          bvid: meta.bvid || "",
          title: meta.title || "当前视频字幕",
          owner: meta.owner || "",
          url: meta.url || "",
          duration: meta.duration || 0,
          page: meta.page || 1,
          part: meta.part || "",
          lan: meta.lan || "zh",
          lan_doc: meta.lan_doc || "字幕",
          source: meta.source || "manual",
          provenance: meta.provenance || null,
          body: body
        },
        engine_id: state.selectedEngine,
        strictness: state.strictness,
        focus_note: focusNote
      })
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok || res.data.error) {
          stopAuditPoll();
          var msg = res.data.message || res.data.error || "启动核查失败";
          toast(msg, "err");
          showAuditError({ status: "error", error: msg, engine_id: state.selectedEngine });
          return;
        }
        state.activeAuditId = res.data.audit_id;
        pollAuditJob(res.data.audit_id);
      })
      .catch(function (e) {
        stopAuditPoll();
        var msg = "提交核查失败：" + e.message;
        toast(msg, "err");
        showAuditError({ status: "error", error: msg, engine_id: state.selectedEngine });
      });
  }

  function pollAuditJob(auditId) {
    if (state.auditPollTimer) { clearTimeout(state.auditPollTimer); state.auditPollTimer = null; }
    var failures = 0;
    var MAX_FAILURES = 5;

    function tick() {
      fetch("/api/audit/jobs/" + encodeURIComponent(auditId), { cache: "no-store" })
        .then(function (r) {
          return r.json().then(function (d) { return { ok: r.ok, status: r.status, data: d }; });
        })
        .then(function (res) {
          var j = res.data || {};
          // Distinguish HTTP/API error (missing job status) from job terminal states (error/timeout/cancelled)
          if (!res.ok || (!j.status && j.error)) {
            if (res.status === 404 || (!j.status && j.error)) {
              stopAuditPoll();
              state.activeAuditId = null;
              var apiErr = j.message || j.error || ("HTTP " + res.status);
              toast("核查任务状态异常：" + apiErr, "err");
              showAuditError({ status: "error", error: apiErr, engine_id: state.selectedEngine });
              return;
            }
            throw new Error("HTTP " + res.status);
          }

          failures = 0;
          var nextActs = j.activities || [];
          if (nextActs.length !== state.auditLastActivityCount) {
            state.auditLastActivityCount = nextActs.length;
            state.auditLastActivityAt = Date.now();
          }
          state.auditRunning = j;
          updateLiveCommandCapsule();
          renderStage();

          var terminal = ["done", "error", "cancelled", "timeout"].indexOf(j.status) >= 0;
          if (terminal) {
            stopAuditPoll();
            state.activeAuditId = null;
            if (j.status === "done" && j.report) {
              state.auditError = null;
              loadReportIntoStage(j.report);
              loadHistory();
              toast("AI 核查完成：" + ((j.report.overview && j.report.overview.verdict_title) || ""), "ok");
            } else {
              var errMsg = j.error || j.stage_label || "AI 核查未完成";
              toast(errMsg, j.status === "cancelled" ? "info" : "err");
              showAuditError(j);
            }
          } else {
            state.auditPollTimer = setTimeout(tick, 1000);
          }
        })
        .catch(function () {
          failures++;
          if (failures >= MAX_FAILURES) {
            stopAuditPoll();
            state.activeAuditId = null;
            var netMsg = "AI 核查状态连接中断，已停止轮询，请检查本地服务状态后重试。";
            toast(netMsg, "err");
            showAuditError({ status: "error", error: netMsg, engine_id: state.selectedEngine });
            return;
          }
          state.auditPollTimer = setTimeout(tick, 1500);
        });
    }
    tick();
  }

  function cancelActiveAudit() {
    if (!state.activeAuditId) return;
    fetch("/api/audit/jobs/" + encodeURIComponent(state.activeAuditId) + "/cancel", { method: "POST" })
      .then(function (r) { return r.json(); })
      .then(function () { toast("已发送取消指令，正在停止本地引擎", "info"); })
      .catch(function () {});
  }

  function exportPromptPackage(payload, btn) {
    var focusNote = ($("focusNoteInput") ? $("focusNoteInput").value : "").trim();
    payload.strictness = state.strictness;
    payload.focus_note = focusNote;
    fetch("/api/audit/prompt-package", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok || res.data.error) {
          toast(res.data.message || "生成核查包失败", "err");
          return;
        }
        var content = res.data.content || "";
        copyText(content, btn, "已复制防注入核查包（" + content.length + " 字）", "已复制")
          .then(function (ok) {
            if (!ok) {
              downloadTextFile(res.data.filename || "ai_audit_prompt.md", content);
              toast("已下载核查包：" + (res.data.filename || "ai_audit_prompt.md"), "ok");
            }
          });
      })
      .catch(function (e) { toast("生成失败：" + e.message, "err"); });
  }

  function loadReportIntoStage(report, opts) {
    opts = opts || {};
    state.auditError = null;
    state.currentReport = report;
    state.reportPage = opts.page === "claims" ? "claims" : "overview";
    state.claimFilter = "all";
    state.selectedClaimIdx = 0;
    state.rhetoricOpen = false;
    state.anomaliesOpen = !!(report && report.transcript_anomalies && report.transcript_anomalies.length);
    state.keyPointsOpen = false;
    state.summaryExpanded = false;
    state.methodNoteOpen = false;
    state.aiEnabled = true;
    state.mode = "report";
    var repUrl = (report && report.meta && report.meta.url)
      || (report && report.meta && report.meta.bvid ? ("https://www.bilibili.com/video/" + report.meta.bvid + "/") : "");
    if ($("urlInput")) {
      if (opts.fromHistory) {
        $("urlInput").value = repUrl;
        syncUrlInputs("single");
      } else if (repUrl && !$("urlInput").value.trim()) {
        $("urlInput").value = repUrl;
        syncUrlInputs("single");
      }
    }
    syncCommandUI();
    renderStage();
  }

  /* ========================================================================
     VERDICT MAPPING & REPORT DATA ADAPTERS
     ======================================================================== */
  function claimBucket(verdict) {
    if (verdict === "false_claim") return "false";
    if (verdict === "supported") return "credible";
    if (verdict === "insufficient_evidence") return "neutral";
    return "caution"; // misleading_exaggeration, conflicting_evidence, partially_supported
  }

  function claimConfScore(verdict) {
    var map = {
      supported: 92,
      partially_supported: 68,
      insufficient_evidence: 50,
      conflicting_evidence: 44,
      misleading_exaggeration: 48,
      false_claim: 18
    };
    return map[verdict] != null ? map[verdict] : 50;
  }

  function overallCredibilityScore(claims) {
    if (!claims || !claims.length) return null;
    var sum = 0;
    claims.forEach(function (c) { sum += claimConfScore(c.verdict); });
    return Math.round(sum / claims.length);
  }

  function countTotalEvidence(claims) {
    var total = 0;
    (claims || []).forEach(function (c) {
      total += (c.evidence && c.evidence.length) ? c.evidence.length : 0;
    });
    return total;
  }

  function riskBadgeClass(riskLevel) {
    if (riskLevel === "high") return "false";
    if (riskLevel === "caution") return "caution";
    if (riskLevel === "low") return "credible";
    return "neutral";
  }

  function computeBucketCounts(claims) {
    var out = { false: 0, caution: 0, credible: 0, neutral: 0 };
    (claims || []).forEach(function (c) {
      var b = claimBucket(c.verdict);
      out[b] = (out[b] || 0) + 1;
    });
    return out;
  }

  function riskStampText(riskLevel, bCounts, totalClaims) {
    if (!totalClaims) return "暂无可核查主张";
    if (riskLevel === "high") {
      return bCounts.false ? "存在失实 · 需高度警惕" : "高风险 · 明显夸大";
    }
    if (riskLevel === "caution") return "部分可信 · 需限定前提";
    if (riskLevel === "low") return "整体可信 · 证据充分";
    return "暂难定论 · 证据不足";
  }

  function bucketShortLabel(bucket) {
    if (bucket === "false") return "不可信";
    if (bucket === "caution") return "需限定";
    if (bucket === "credible") return "可信";
    return "证据不足";
  }

  function renderTsChip(ts, extraCls, prefix) {
    var raw = String(ts || "").trim();
    if (!raw) return "";
    var label = (prefix ? (prefix + " ") : "") + raw;
    if (isValidTimestamp(raw)) {
      return '<button type="button" class="ts-chip clickable tnum' + (extraCls ? " " + extraCls : "") + '" data-jump-ts="' + esc(raw) + '" title="点击在原字幕中定位此时间点">' + esc(label) + "</button>";
    }
    return '<span class="ts-chip static' + (extraCls ? " " + extraCls : "") + '">' + esc(raw) + "</span>";
  }

  function activeSubtitleSource() {
    if (state.lastExtractJob && state.lastExtractJob.results && state.lastExtractJob.results.length) {
      var r = state.lastExtractJob.results[state.activeResultIdx] || state.lastExtractJob.results[0];
      var tracks = (r && r.track_results) || [];
      var t = tracks[state.activeTrackIdx];
      if (!t || t.status !== "ok" || !t.body || !t.body.length) {
        var valid = validTracksOf(r);
        t = valid.length ? valid[0].track : null;
        state.activeTrackIdx = valid.length ? valid[0].index : 0;
      }
      if (t && t.body && t.body.length) {
        return {
          origin: "extract",
          jobId: state.lastExtractJob.id,
          resultIndex: state.activeResultIdx,
          trackIndex: state.activeTrackIdx,
          result: r,
          track: t,
          meta: {
            title: r.title || r.url || "未命名视频",
            owner: r.owner || "",
            bvid: r.bvid || "",
            url: r.url || "",
            duration: r.duration || 0,
            page: t.page || 1,
            part: t.part || "",
            lan: t.lan || "",
            lan_doc: t.lan_doc || t.lan || "字幕",
            source: t.source || "cc",
            provenance: t.provenance || null
          },
          files: t.files && t.files.length ? t.files : (r.files || []),
          lines: t.body.map(function (seg) {
            return {
              from: Number(seg.from || 0),
              timestamp: fmtTsSec(seg.from || 0),
              content: String(seg.content || "").trim()
            };
          }).filter(function (s) { return s.content; }),
          rawBody: t.body
        };
      }
      return {
        origin: "extract_empty",
        jobId: state.lastExtractJob.id,
        resultIndex: state.activeResultIdx,
        result: r,
        meta: {
          title: r.title || r.url || "未命名视频",
          owner: r.owner || "",
          bvid: r.bvid || "",
          duration: r.duration || 0
        },
        files: r.files || [],
        lines: []
      };
    }

    if (state.currentReport && state.currentReport.transcript && state.currentReport.transcript.length) {
      var rep = state.currentReport;
      var m = rep.meta || {};
      return {
        origin: "report_transcript",
        meta: m,
        files: [],
        lines: rep.transcript.map(function (s) {
          return { from: Number(s.from || 0), timestamp: s.timestamp || fmtTsSec(s.from || 0), content: s.content || "" };
        }),
        rawBody: rep.transcript.map(function (s) {
          return { from: Number(s.from || 0), to: Number(s.to || s.from || 0), content: s.content || "" };
        })
      };
    }
    return null;
  }

  function hasTranscriptAvailable() {
    return !!activeSubtitleSource();
  }

  function sourcePillHtml(meta, lineCount) {
    if (!meta) return "";
    if (meta.source === "asr") {
      var p = formatAsrProvenance(meta.provenance);
      var txt = "本地 ASR 转写";
      if (p && p.parts.length) txt += " · " + p.parts.join(" · ");
      if (lineCount) txt += " · " + lineCount + " 句";
      return '<span class="source-pill asr tnum">' + esc(txt) + "</span>";
    }
    var lanTag = meta.lan_doc || meta.lan || (meta.source === "ai_subtitle" ? "AI 字幕" : "CC 字幕");
    var label = (meta.source === "ai_subtitle" ? "原生 " : "") + lanTag + (lineCount ? (" · " + lineCount + " 句") : "");
    return '<span class="source-pill tnum">' + esc(label) + "</span>";
  }

  /* ========================================================================
     MAIN STAGE RENDERER
     ======================================================================== */
  function renderStage() {
    var stage = $("stage");
    if (!stage) return;

    if (state.mode === "running_extract") {
      renderRunningExtractStage(stage);
      return;
    }
    if (state.mode === "running_audit") {
      renderRunningAuditStage(stage);
      return;
    }
    if (state.mode === "audit_error" && state.auditError) {
      renderAuditErrorStage(stage, state.auditError);
      return;
    }
    if (state.mode === "report" && state.aiEnabled && state.currentReport) {
      renderReportStage(stage, state.currentReport);
      return;
    }
    if (state.mode === "subtitles" || (!state.aiEnabled && hasTranscriptAvailable())) {
      renderPureSubtitleStage(stage);
      return;
    }
    renderIdleDeskStage(stage);
  }

  /* --- A. Idle Editorial Desk (Clean, Zero Marketing Hero) --- */
  function renderIdleDeskStage(stage) {
    var info = engineInfo(state.selectedEngine);
    var acctText = state.authChecking
      ? (state.uname ? ("正在校验 <b>" + esc(state.uname) + "</b> 登录态…") : "正在校验 B 站登录态…")
      : (state.logged
          ? ("已登录 <b>" + esc(state.uname) + "</b>" + (state.expires ? (" · 有效至 " + fmtDate(state.expires)) : ""))
          : (state.offline ? "网络异常，登录态未校验" : "未登录（提取字幕需扫码）"));

    var recentHtml = "";
    if (state.aiEnabled && state.historyItems.length) {
      recentHtml = '<div class="recent-grid">'
        + '<div class="recent-hd"><h2>最近本地核查记录（点击进入证据双栏）</h2>'
        + '<button type="button" class="pop-link-btn tactile" id="deskOpenAllHist">查看全部 ' + state.historyTotal + " 条 →</button></div>"
        + '<div class="recent-cards">'
        + state.historyItems.slice(0, 6).map(function (it) {
            var bCls = riskBadgeClass(it.risk_level);
            return '<button type="button" class="hist-card tactile" data-desk-open="' + esc(it.id) + '">'
              + '<div class="hist-card-top">'
              + '<span class="v-badge ' + bCls + '"><i></i>' + esc(it.risk_label || it.risk_level) + "</span>"
              + '<span style="font-size:11px;color:var(--muted);" class="tnum">' + esc(it.audit_date || "") + "</span>"
              + "</div>"
              + '<div class="hist-card-title">' + esc(it.title) + "</div>"
              + '<div class="hist-card-sub">' + esc(it.verdict_title || it.bvid || "") + "</div>"
              + "</button>";
          }).join("")
        + "</div></div>";
    }

    stage.innerHTML = '<section class="desk-stage">'
      + '<div class="desk-top">'
      + '<div>'
      + '<div class="desk-title">' + (state.aiEnabled ? "证据双栏工作台已就绪" : "纯字幕提取工作台已就绪") + "</div>"
      + '<p class="desk-sub">'
      + (state.aiEnabled
          ? "在上方命令胶囊粘贴 B 站视频链接即可提取原字幕并启动本机只读沙箱 AI 核查；点击参数胶囊可批量粘贴多条链接或切换严格度。"
          : "当前为纯字幕隔离模式：仅提取 B 站 CC / AI 字幕（无字幕时可回退本地 ASR），不生成任何 AI 观点或裁决。")
      + "</p></div>"
      + '<div class="desk-actions">'
      + '<button type="button" class="soft-btn rect tactile" id="deskExampleBtn">填入示例链接</button>'
      + '<button type="button" class="soft-btn rect btn-panel tactile" id="deskFolderBtn">'
      + '<svg class="panel-ico" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/></svg>'
      + "<span>输出目录</span></button>"
      + (!state.authChecking && !state.logged && !state.offline ? '<button type="button" class="soft-btn rect primary btn-cta tactile" id="deskLoginBtn">扫码登录 B 站</button>' : "")
      + "</div></div>"
      + '<div class="desk-meta-strip">'
      + '<div class="desk-meta-group">'
      + '<span class="desk-meta-item">账号：' + acctText + "</span>"
      + '<span class="desk-meta-item">输出：<b>' + esc(state.outDir || "output") + "</b></span>"
      + (state.aiEnabled
          ? '<span class="desk-meta-item">本地引擎：<b>' + esc(info.name || state.selectedEngine) + (info.installed ? "（就绪）" : "（未检测）") + "</b></span>"
          : '<span class="desk-meta-item">模式：<b>纯字幕隔离（无 AI 调用）</b></span>')
      + "</div>"
      + (state.version ? '<span class="tnum" style="color:var(--muted);">v' + esc(state.version) + "</span>" : "")
      + "</div>"
      + recentHtml
      + "</section>";

    if ($("deskExampleBtn")) {
      $("deskExampleBtn").onclick = function () {
        $("urlInput").value = DEFAULT_EXAMPLE_URL;
        syncUrlInputs("single");
        $("urlInput").focus();
        toast("已填入科普示例视频链接（3Blue1Brown 神经网络）", "info");
      };
    }
    if ($("deskFolderBtn")) $("deskFolderBtn").onclick = openOutputFolder;
    if ($("deskLoginBtn")) $("deskLoginBtn").onclick = function () { openLogin(); };
    if ($("deskOpenAllHist")) $("deskOpenAllHist").onclick = openHistorySheet;
    stage.querySelectorAll("[data-desk-open]").forEach(function (b) {
      b.onclick = function () { openHistoryReport(b.getAttribute("data-desk-open")); };
    });
  }

  /* --- B. Live Running Stage (Extract & Audit) --- */
  function renderRunningExtractStage(stage) {
    var j = state.extractRunning || {};
    var cur = EXTRACT_STEP[j.stage];
    var pct = Math.max(0, Math.min(100, Number(j.percent) || 0));
    var steps = ["检查字幕轨", "准备音频", "本地 ASR 转写", "写入字幕文件"];
    var logs = (j.logs || []).join("\n");

    stage.innerHTML = '<section class="live-stage">'
      + '<div class="live-head">'
      + '<div><div class="live-title">' + esc(j.stage_label || "正在提取 B 站字幕…") + "</div>"
      + '<div class="live-meta">'
      + "<span>格式：" + esc(state.fmts.map(function (f) { return f.toUpperCase(); }).join(" + ")) + "</span>"
      + "<span>自动 ASR 回退：" + (state.asrLocal ? "开启" : "关闭") + "</span>"
      + '<span class="tnum">已用时 ' + fmtDur(j.elapsed_seconds || 0) + "</span>"
      + "</div></div>"
      + '<span class="v-badge credible tnum"><i></i>' + (j.status === "queued" ? "排队中" : ("进行中 · " + pct + "%")) + "</span>"
      + "</div>"
      + '<div class="live-steps">'
      + steps.map(function (nm, idx) {
          var cls = cur != null && idx < cur ? "done" : (cur === idx ? "cur" : "");
          var st = cls === "done" ? "已完成" : (cls === "cur" ? "执行中…" : "待执行");
          return '<div class="live-step ' + cls + '"><strong>' + nm + "</strong><span>" + st + "</span></div>";
        }).join("")
      + "</div>"
      + '<pre class="live-log" id="liveLogBox">' + esc(logs || "正在连接本地服务…") + "</pre>"
      + "</section>";

    var logBox = $("liveLogBox");
    if (logBox) logBox.scrollTop = logBox.scrollHeight;
  }

  function renderRunningAuditStage(stage) {
    var j = state.auditRunning || {};
    var cur = AUDIT_STAGE_IDX[j.stage] != null ? AUDIT_STAGE_IDX[j.stage] : 0;
    var steps = ["整理语境", "识别主张与修辞", "自主联网查证", "生成结构化裁决"];
    var videoTitle = (j.video && j.video.title) || "当前视频";
    var logs = (j.activities || []).join("\n");
    var silentSec = state.auditLastActivityAt ? Math.floor((Date.now() - state.auditLastActivityAt) / 1000) : 0;

    stage.innerHTML = '<section class="live-stage">'
      + '<div class="live-head">'
      + '<div><div class="live-title">正在深度核查：' + esc(videoTitle) + "</div>"
      + '<div class="live-meta">'
      + "<span>引擎：" + esc(j.engine_name || j.engine_id || state.selectedEngine) + "</span>"
      + "<span>严格度：" + esc(j.strictness_label || j.strictness || state.strictness) + "</span>"
      + '<span>联网/工具查证：<b class="tnum">' + (j.tool_calls || 0) + "</b> 次</span>"
      + '<span class="tnum" id="liveAuditElapsed">已用时 ' + fmtDur(j.elapsed_seconds || 0) + "</span>"
      + "</div></div>"
      + '<div style="display:flex;align-items:center;gap:8px;">'
      + '<span class="v-badge credible"><i></i>' + esc(j.stage_label || "核查中") + "</span>"
      + '<button type="button" class="soft-btn rect btn-danger tactile" id="stageCancelAuditBtn">取消核查</button>'
      + "</div></div>"
      + '<div class="live-steps">'
      + steps.map(function (nm, idx) {
          var cls = idx < cur ? "done" : (idx === cur ? "cur" : "");
          var st = cls === "done" ? "已完成" : (cls === "cur" ? "执行中…" : "待执行");
          return '<div class="live-step ' + cls + '"><strong>' + nm + "</strong><span>" + st + "</span></div>";
        }).join("")
      + "</div>"
      + '<div class="heartbeat-hint" id="liveAuditHeartbeat" style="display:' + (silentSec >= 8 ? "flex" : "none") + ';">'
      + '<span class="eq-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></span>'
      + '<span id="liveAuditHeartbeatText">引擎深度推理中… 已静默等待 ' + silentSec + "s（部分本地引擎在输出最终 JSON 前无中间流式日志，请稍候）</span>"
      + "</div>"
      + '<pre class="live-log" id="liveLogBox">' + esc(logs || "正在启动本地只读沙箱引擎…") + "</pre>"
      + "</section>";

    var logBox = $("liveLogBox");
    if (logBox) logBox.scrollTop = logBox.scrollHeight;
    if ($("stageCancelAuditBtn")) $("stageCancelAuditBtn").onclick = cancelActiveAudit;
  }

  /* --- B2. Persistent Inline Audit Error / Timeout / Cancelled Card --- */
  function renderAuditErrorStage(stage, err) {
    var status = err.status || "error";
    var badgeCls = status === "timeout" ? "caution" : (status === "cancelled" ? "neutral" : "false");
    var stageTone = status === "timeout" ? " tone-timeout" : (status === "cancelled" ? " tone-cancelled" : "");
    var badgeText = status === "timeout" ? "AI 核查超时" : (status === "cancelled" ? "已取消 AI 核查" : "AI 核查失败");
    var videoTitle = (err.video && err.video.title) || (activeSubtitleSource() && activeSubtitleSource().meta.title) || "当前视频";
    var canSub = hasTranscriptAvailable();
    var acts = err.activities || [];

    stage.innerHTML = '<section class="audit-error-stage' + stageTone + '" id="auditErrorCard">'
      + '<div class="audit-error-hd">'
      + '<div>'
      + '<span class="v-badge ' + badgeCls + '"><i></i>' + esc(badgeText) + "</span>"
      + '<div class="audit-error-title">' + esc(videoTitle) + "</div>"
      + '<div class="audit-error-meta">'
      + "<span>引擎：" + esc(err.engine_name || err.engine_id || state.selectedEngine) + "</span>"
      + (err.error_stage_label ? '<span class="trace-err-stage">出错环节：' + esc(err.error_stage_label) + "</span>" : "")
      + (err.elapsed_seconds ? '<span class="tnum">已用时 ' + fmtDur(err.elapsed_seconds) + "</span>" : "")
      + (err.tool_calls ? '<span class="tnum">工具查证 ' + err.tool_calls + " 次</span>" : "")
      + (Array.isArray(err.stage_durations) && err.stage_durations.length
          ? '<span class="tnum">阶段耗时：' + err.stage_durations.map(function (st) {
              return esc((st.label || st.key || "") + " " + (st.duration_seconds != null ? st.duration_seconds : 0) + "s");
            }).join(" · ") + "</span>"
          : "")
      + "</div></div>"
      + "</div>"
      + '<div class="audit-error-body">'
      + '<div class="audit-err-box">'
      + '<div class="audit-err-box-hd">'
      + "<span>完整报错信息（可直接选中或复制）</span>"
      + '<button type="button" class="soft-btn rect btn-copy tactile" id="errCopyRawBtn" style="height:26px;font-size:11.5px;">' + ICON_COPY + '<span class="copy-lbl">复制报错原文</span></button>'
      + "</div>"
      + '<pre class="audit-err-raw" id="auditErrRawText">' + esc(err.error || "未知错误") + "</pre>"
      + "</div>"
      + '<div class="audit-error-actions">'
      + '<button type="button" class="soft-btn rect primary btn-cta tactile" id="errRetryBtn">重试核查</button>'
      + '<button type="button" class="soft-btn rect btn-panel tactile" id="errOpenSettingsBtn">打开引擎设置切换引擎 / 修改模型</button>'
      + (canSub ? '<button type="button" class="soft-btn rect btn-copy tactile" id="errCopyPkgBtn">' + ICON_COPY + '<span class="copy-lbl">复制核查包</span></button>' : "")
      + (canSub
          ? '<button type="button" class="soft-btn rect tactile" id="errViewSubsBtn">查看纯字幕</button>'
          : '<button type="button" class="soft-btn rect tactile" id="errBackIdleBtn">返回工作台</button>')
      + "</div>"
      + (acts.length
          ? '<details class="audit-err-details"><summary>查看本次执行日志（' + acts.length + " 条）</summary>"
            + '<pre class="live-log">' + esc(acts.join("\n")) + "</pre></details>"
          : "")
      + "</div></section>";

    if ($("errCopyRawBtn")) {
      $("errCopyRawBtn").onclick = function () {
        copyText(err.error || "", this, "已复制完整报错原文", "已复制");
      };
    }
    if ($("errRetryBtn")) $("errRetryBtn").onclick = retryLastAudit;
    if ($("errOpenSettingsBtn")) {
      $("errOpenSettingsBtn").onclick = function () {
        openSettingsModal(err.engine_id || state.selectedEngine);
      };
    }
    if ($("errCopyPkgBtn")) {
      $("errCopyPkgBtn").onclick = function () {
        var src = activeSubtitleSource();
        if (!src) { toast("当前无可用字幕正文", "info"); return; }
        var payload = src.origin === "extract"
          ? { extract_job_id: src.jobId, result_index: src.resultIndex, track_index: src.trackIndex }
          : {
              manual: {
                title: src.meta.title || "字幕",
                bvid: src.meta.bvid || "",
                owner: src.meta.owner || "",
                part: src.meta.part || "",
                source: src.meta.source || "manual",
                provenance: src.meta.provenance || null,
                body: src.rawBody
              }
            };
        exportPromptPackage(payload, this);
      };
    }
    if ($("errViewSubsBtn")) {
      $("errViewSubsBtn").onclick = function () {
        state.auditError = null;
        state.aiEnabled = false;
        state.mode = "subtitles";
        syncCommandUI();
        renderStage();
      };
    }
    if ($("errBackIdleBtn")) {
      $("errBackIdleBtn").onclick = function () {
        state.auditError = null;
        state.mode = "idle";
        syncCommandUI();
        renderStage();
      };
    }
  }

  /* --- C. Pure Subtitle Stage (STRICT ISOLATION: ZERO AI VERDICTS / OPINIONS) --- */
  function highlightSearch(text, q) {
    if (!q) return esc(text);
    var safeText = esc(text);
    var safeQ = esc(q).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return safeText.replace(new RegExp("(" + safeQ + ")", "gi"), "<mark>$1</mark>");
  }

  function renderPureSubtitleStage(stage) {
    var src = activeSubtitleSource();
    if (!src) {
      renderIdleDeskStage(stage);
      return;
    }

    var meta = src.meta || {};

    // Multi-video / Multi-track switcher if batch or multi-P
    var switcherHtml = "";
    if (state.lastExtractJob && state.lastExtractJob.results && state.lastExtractJob.results.length) {
      var results = state.lastExtractJob.results;
      var curRes = results[state.activeResultIdx] || results[0];
      var validTracks = validTracksOf(curRes);
      if (results.length > 1 || validTracks.length > 1) {
        var vidChips = results.length > 1
          ? '<div class="chip-group">' + results.map(function (r, idx) {
              var on = idx === state.activeResultIdx ? " on" : "";
              return '<button type="button" class="opt-chip tactile' + on + '" data-res-idx="' + idx + '">'
                + esc((r.title || r.bvid || ("视频 " + (idx + 1))).slice(0, 24)) + "</button>";
            }).join("") + "</div>"
          : "";
        var trackChips = validTracks.length > 1
          ? '<div class="chip-group">' + validTracks.map(function (v) {
              var on = v.index === state.activeTrackIdx ? " on" : "";
              var t = v.track;
              var lbl = "P" + (t.page || 1) + " · " + (t.source === "asr" ? "机器转写" : (t.lan_doc || t.lan || "字幕"));
              return '<button type="button" class="opt-chip tactile' + on + '" data-track-idx="' + v.index + '">' + esc(lbl) + "</button>";
            }).join("") + "</div>"
          : "";
        switcherHtml = '<div class="pure-switcher">' + vidChips + trackChips + "</div>";
      }
    }

    // Exported files download strip
    var filesHtml = "";
    if (src.files && src.files.length) {
      filesHtml = '<div class="pure-files-bar">'
        + '<span style="font-size:12px;color:var(--sub);font-weight:600;">已落盘文件：</span>'
        + src.files.map(function (f) {
            var name = basename(f);
            var ext = (name.split(".").pop() || "FILE").toUpperCase();
            return '<a class="file-chip btn-export tactile" href="/api/download?path=' + encodeURIComponent(f) + '" download="' + esc(name) + '" title="' + esc(name) + '">'
              + ICON_DOWNLOAD + '<span class="file-ext">' + esc(ext) + "</span>"
              + "<span>" + esc(name.length > 28 ? (name.slice(0, 26) + "…") : name) + "</span></a>";
          }).join("")
        + '<button type="button" class="soft-btn rect btn-panel tactile" id="pureOpenDirBtn" style="height:28px;margin-left:auto;">打开目录</button>'
        + "</div>";
    }

    // Status notice if empty / error / asr_error
    var noticeHtml = "";
    if (src.result) {
      if (src.result.status === "error" || src.result.status === "asr_error") {
        noticeHtml += '<div class="pure-notice err">' + esc(src.result.message || "该视频字幕提取失败") + "</div>";
      } else if (src.result.status === "no_subtitle" || src.result.status === "asr_empty" || src.result.status === "partial") {
        noticeHtml += '<div class="pure-notice">' + esc(src.result.message || "部分或全部轨道未找到字幕。") + "</div>";
      }
      if (src.result.asr_errors && src.result.asr_errors.length) {
        noticeHtml += '<div class="pure-notice err">本地 ASR 错误：' + esc(src.result.asr_errors.join("；")) + "</div>";
      }
    }

    var canUpgrade = src.lines.length > 0;

    function buildPureRowsHtml(queryStr) {
      var qTrim = (queryStr || "").trim();
      var qLow = qTrim.toLowerCase();
      var rows = src.lines.filter(function (l) {
        return !qLow || l.content.toLowerCase().indexOf(qLow) >= 0 || l.timestamp.indexOf(qLow) >= 0;
      });
      if (rows.length) {
        return rows.map(function (l) {
          return '<div class="pure-row"><span class="ts tnum">' + esc(l.timestamp) + '</span><span class="tx">' + highlightSearch(l.content, qTrim) + "</span></div>";
        }).join("");
      }
      return '<div style="padding:36px 20px;text-align:center;color:var(--sub);font-size:13px;">'
        + (src.lines.length ? "未找到包含「" + esc(qTrim) + "」的字幕句。" : "该视频暂无可展示的字幕正文。")
        + "</div>";
    }

    stage.innerHTML = '<section class="pure-stage">'
      + '<div class="pure-hd">'
      + '<div>'
      + '<div class="pure-title">' + esc(meta.title || "未命名视频") + "</div>"
      + '<div class="pure-sub">'
      + (meta.owner ? "<span>" + esc(meta.owner) + "</span>" : "")
      + (meta.duration ? '<span class="tnum">' + fmtDur(meta.duration) + "</span>" : "")
      + (meta.bvid ? '<span class="tnum">' + esc(meta.bvid) + "</span>" : "")
      + sourcePillHtml(meta, src.lines.length)
      + "<span>纯字幕模式（无 AI 观点与裁决）</span>"
      + "</div></div>"
      + '<div class="pure-ops">'
      + '<input type="search" class="pure-search" id="pureSearchInput" value="' + esc(state.subSearchQuery) + '" placeholder="在原字幕中搜索关键词…">'
      + (canUpgrade
          ? '<button type="button" class="soft-btn rect btn-copy tactile" id="pureCopyAllBtn">' + ICON_COPY + '<span class="copy-lbl">复制全文</span></button>'
            + '<button type="button" class="soft-btn rect btn-copy tactile" id="pureCopyPkgBtn">' + ICON_COPY + '<span class="copy-lbl">复制核查包</span></button>'
            + '<button type="button" class="soft-btn rect primary btn-cta tactile" id="pureUpgradeAiBtn">对此字幕启动 AI 核查</button>'
          : "")
      + "</div></div>"
      + switcherHtml
      + filesHtml
      + noticeHtml
      + '<div class="pure-list" id="pureListBox">' + buildPureRowsHtml(state.subSearchQuery) + "</div>"
      + "</section>";

    var searchEl = $("pureSearchInput");
    if (searchEl) {
      var composing = false;
      searchEl.addEventListener("compositionstart", function () { composing = true; });
      searchEl.addEventListener("compositionend", function (ev) {
        composing = false;
        state.subSearchQuery = ev.target.value;
        var listBox = $("pureListBox");
        if (listBox) listBox.innerHTML = buildPureRowsHtml(state.subSearchQuery);
      });
      searchEl.oninput = function (ev) {
        if (composing || ev.isComposing) return;
        state.subSearchQuery = ev.target.value;
        var listBox = $("pureListBox");
        if (listBox) listBox.innerHTML = buildPureRowsHtml(state.subSearchQuery);
      };
    }

    stage.querySelectorAll("[data-res-idx]").forEach(function (b) {
      b.onclick = function () {
        state.activeResultIdx = parseInt(b.getAttribute("data-res-idx"), 10);
        var r = state.lastExtractJob.results[state.activeResultIdx];
        var v = validTracksOf(r);
        state.activeTrackIdx = v.length ? v[0].index : 0;
        renderPureSubtitleStage(stage);
      };
    });
    stage.querySelectorAll("[data-track-idx]").forEach(function (b) {
      b.onclick = function () {
        state.activeTrackIdx = parseInt(b.getAttribute("data-track-idx"), 10);
        renderPureSubtitleStage(stage);
      };
    });
    if ($("pureOpenDirBtn")) $("pureOpenDirBtn").onclick = openOutputFolder;

    if ($("pureCopyAllBtn")) {
      $("pureCopyAllBtn").onclick = function () {
        var plain = src.lines.map(function (l) { return "[" + l.timestamp + "] " + l.content; }).join("\n");
        copyText(plain, this, "已复制全部原字幕（" + src.lines.length + " 句）", "已复制");
      };
    }
    if ($("pureCopyPkgBtn")) {
      $("pureCopyPkgBtn").onclick = function () {
        var payload = src.origin === "extract"
          ? { extract_job_id: src.jobId, result_index: src.resultIndex, track_index: src.trackIndex }
          : {
              manual: {
                title: meta.title || "字幕",
                bvid: meta.bvid || "",
                owner: meta.owner || "",
                part: meta.part || "",
                source: meta.source || "manual",
                provenance: meta.provenance || null,
                body: src.rawBody
              }
            };
        exportPromptPackage(payload, this);
      };
    }
    if ($("pureUpgradeAiBtn")) {
      $("pureUpgradeAiBtn").onclick = function () {
        if (src.origin === "extract") {
          startAudit(src.jobId, src.resultIndex, src.trackIndex);
        } else if (state.currentReport) {
          state.aiEnabled = true;
          state.mode = "report";
          syncCommandUI();
          renderStage();
        } else {
          startAuditFromManualTranscript(meta, src.rawBody);
        }
      };
    }
  }

  /* --- D. Two-Page Editorial Verdict Workbench (Overview + Claims & Evidence) --- */
  function buildOverviewSpectrumHtml(bCounts, total) {
    if (!total) return '<div class="spectrum-bar"></div>';
    var segs = [];
    if (bCounts.credible) segs.push('<div class="spec-seg credible" style="width:' + (bCounts.credible / total * 100) + '%"></div>');
    if (bCounts.caution) segs.push('<div class="spec-seg caution" style="width:' + (bCounts.caution / total * 100) + '%"></div>');
    if (bCounts.neutral) segs.push('<div class="spec-seg neutral" style="width:' + (bCounts.neutral / total * 100) + '%"></div>');
    if (bCounts.false) segs.push('<div class="spec-seg false" style="width:' + (bCounts.false / total * 100) + '%"></div>');
    return '<div class="spectrum-bar" role="img" aria-label="可信度分布光谱条">' + segs.join("") + "</div>";
  }

  function buildOverviewLegendHtml(bCounts, total) {
    if (!total) return "";
    var pills = [];
    if (bCounts.credible) {
      var gPct = Math.round(bCounts.credible / total * 100);
      pills.push('<span class="spec-pill g"><i></i>可信 ' + bCounts.credible + " 条 (" + gPct + "%)</span>");
    }
    if (bCounts.caution) {
      var aPct = Math.round(bCounts.caution / total * 100);
      pills.push('<span class="spec-pill a"><i></i>需限定 / 夸大 ' + bCounts.caution + " 条 (" + aPct + "%)</span>");
    }
    if (bCounts.neutral) {
      var nPct = Math.round(bCounts.neutral / total * 100);
      pills.push('<span class="spec-pill n"><i></i>证据不足 ' + bCounts.neutral + " 条 (" + nPct + "%)</span>");
    }
    if (bCounts.false) {
      var rPct = Math.round(bCounts.false / total * 100);
      pills.push('<span class="spec-pill r"><i></i>不可信 ' + bCounts.false + " 条 (" + rPct + "%)</span>");
    }
    return '<div class="spec-items tnum">' + pills.join("") + "</div>";
  }

  function buildCredSummaryPlain(bCounts, total) {
    if (!total) return "本次未拆解出需标红的可核查硬事实主张";
    var parts = [];
    if (bCounts.credible) parts.push(bCounts.credible + " 条可信");
    if (bCounts.caution) parts.push(bCounts.caution + " 条需限定");
    if (bCounts.neutral) parts.push(bCounts.neutral + " 条证据不足");
    if (bCounts.false) parts.push(bCounts.false + " 条不可信");
    return "核查结果包含 " + parts.join("、");
  }

  function overviewSourceBadgeHtml(meta) {
    if (!meta) return "";
    if (meta.source === "asr") {
      var p = formatAsrProvenance(meta.provenance);
      var asrBits = ["本地 ASR 转写"];
      if (p && p.shortModel) asrBits.push(p.shortModel);
      if (p && p.device) asrBits.push(p.device);
      asrBits.push("已核查");
      return '<span class="cyan-pill asr tnum">' + esc(asrBits.join(" · ")) + "</span>";
    }
    var srcLbl = meta.source === "ai_subtitle"
      ? "B站 AI 字幕"
      : (meta.source === "cc" ? "B站 CC 字幕" : (meta.lan_doc || meta.lan || "视频字幕"));
    return '<span class="cyan-pill">' + esc(srcLbl + " · 已核查") + "</span>";
  }

  function renderReportStage(stage, report) {
    if (report.parse_mode === "markdown_fallback") {
      renderMarkdownFallbackStage(stage, report);
      return;
    }
    if (state.reportPage === "claims") {
      renderClaimsPage(stage, report);
      return;
    }
    renderOverviewPage(stage, report);
  }

  function renderMarkdownFallbackStage(stage, report) {
    var meta = report.meta || {};
    var ov = report.overview || {};
    var rid = encodeURIComponent(report.id || "");
    var hasTranscript = !!(report.transcript && report.transcript.length);
    var exportLinksHtml = report.id
      ? '<a class="soft-btn rect btn-export tactile" href="/api/audit/history/' + rid + '/export?fmt=md">' + ICON_DOWNLOAD + "<span>导出 MD</span></a>"
        + '<a class="soft-btn rect btn-export tactile" href="/api/audit/history/' + rid + '/export?fmt=html">' + ICON_DOWNLOAD + "<span>导出 HTML</span></a>"
      : "";

    stage.innerHTML = '<section class="overview-stage page-animate">'
      + '<article class="editorial-card">'
      + '<div class="ov-subject-bar">'
      + '<div class="ov-subject-left">'
      + '<h1 class="ov-subject-title">' + esc(meta.title || "未命名视频") + "</h1>"
      + '<div class="ov-subject-meta">'
      + [meta.owner ? ("UP 主：" + meta.owner) : "", meta.duration ? ("时长 " + fmtDur(meta.duration)) : "", meta.bvid || ""].filter(Boolean).map(esc).join('<span class="ov-meta-sep">·</span>')
      + "</div></div>"
      + '<div class="ov-subject-right">'
      + overviewSourceBadgeHtml(meta)
      + '<div class="ov-quick-ops">'
      + (hasTranscript ? '<button type="button" class="soft-btn rect btn-panel tactile" id="bannerSubBtn">' + ICON_SUBS + "<span>原字幕全文</span></button>" : "")
      + '<button type="button" class="soft-btn rect btn-copy tactile" id="bannerCopyPkgBtn">' + ICON_COPY + '<span class="copy-lbl">复制核查包</span></button>'
      + exportLinksHtml
      + "</div></div></div>"
      + '<div class="aux-card"><div class="aux-card-hd">原始深度核查报告（Markdown 降级展示）</div>'
      + '<pre class="raw-md-box">' + esc(report.raw_markdown || "") + "</pre></div>"
      + "</article></section>";
    bindBannerActions(report, null);
  }

  function renderTraceHtml(trace) {
    if (!trace || typeof trace !== "object") return "";
    var stages = Array.isArray(trace.stages) ? trace.stages : [];
    var acts = Array.isArray(trace.activities) ? trace.activities : [];
    if (!stages.length && !acts.length) return "";

    var stagesHtml = "";
    if (stages.length) {
      var chips = stages.map(function (st) {
        var lbl = st.label || st.key || "";
        var dur = st.duration_seconds != null ? (st.duration_seconds + "s") : "";
        var stCls = st.status && st.status !== "ok" ? (" is-" + st.status) : "";
        return '<span class="trace-stage-chip tnum' + stCls + '">'
          + esc(lbl) + (dur ? (" " + esc(dur)) : "")
          + (st.note ? ("（" + esc(st.note) + "）") : "")
          + "</span>";
      }).join("");
      var totalHtml = trace.total_duration_seconds != null
        ? '<span class="trace-total tnum">总耗时 ' + esc(trace.total_duration_seconds) + "s</span>"
        : "";
      var errHtml = trace.error_stage_label
        ? '<span class="trace-err-stage">异常环节：' + esc(trace.error_stage_label) + "</span>"
        : "";
      stagesHtml = '<div class="trace-stages-row"><b>阶段耗时：</b>' + chips + totalHtml + errHtml + "</div>";
    }

    var actsHtml = "";
    if (acts.length) {
      var countLbl = trace.activities_truncated && trace.activities_total
        ? (acts.length + " / " + trace.activities_total + " 条，已截断")
        : (acts.length + " 条");
      actsHtml = '<details class="trace-details">'
        + "<summary>执行时间线（" + esc(countLbl) + "）</summary>"
        + '<pre class="live-log trace-log">' + esc(acts.join("\n")) + "</pre>"
        + "</details>";
    }
    return stagesHtml + actsHtml;
  }

  /* --- Page 1: Full-Presence Editorial Overview (4 Core Modules, ZERO Evidence List) --- */
  function renderOverviewPage(stage, report) {
    var meta = report.meta || {};
    var ov = report.overview || {};
    var claimsAll = report.claims || [];
    var bCounts = computeBucketCounts(claimsAll);
    var totalClaims = claimsAll.length;
    var totalEvidence = countTotalEvidence(claimsAll);
    var credScore = overallCredibilityScore(claimsAll);
    var rid = encodeURIComponent(report.id || "");

    var riskCls = riskBadgeClass(ov.risk_level);
    var heroRiskCls = ov.risk_level === "high" ? " risk-high"
      : (ov.risk_level === "low" ? " risk-low"
        : (ov.risk_level === "insufficient" ? " risk-insufficient" : " risk-caution"));

    // Backward-compatible mapping: prefer thesis_statement, fall back to verdict_title / summary
    var rawThesis = String(ov.thesis_statement || "").trim();
    var rawTitle = String(ov.verdict_title || "").trim();
    var rawSummary = String(ov.summary || "").trim();
    var thesisQuoteText = rawTitle || rawSummary || "已完成本次视频字幕核查。";
    if (rawThesis) thesisQuoteText = rawThesis;
    thesisQuoteText = stripOuterQuotes(thesisQuoteText);

    // One-line answer to "is it credible?" (avoid duplicating the exact quote below on legacy reports)
    var answerLead = "";
    if (rawThesis && rawTitle) {
      answerLead = rawTitle;
    } else {
      var rl = String(ov.risk_label || "");
      var splitIdx = rl.indexOf("·");
      answerLead = splitIdx >= 0 ? rl.slice(splitIdx + 1).trim() : buildCredSummaryPlain(bCounts, totalClaims);
    }

    var judgmentText = rawSummary;
    if (!judgmentText || (!rawThesis && judgmentText === rawTitle)) {
      judgmentText = buildCredSummaryPlain(bCounts, totalClaims) + "，可进入分论点页逐条核对原字幕定位与外部权威来源。";
    }

    var methodNote = ov.methodology_note || (meta.coverage && meta.coverage.note) || "";
    if (meta.web_search_degraded) {
      methodNote = String(methodNote).replace(/\s*注意：本次本地引擎尝试联网\/工具查证[^。]*。/g, "").trim();
    }

    var toolStat = (meta.engine_name || meta.engine_id || "本地引擎")
      + " · 检索 " + (meta.tool_calls || 0) + " 次"
      + (meta.tool_errors ? ("（失败 " + meta.tool_errors + " 次）") : "")
      + (meta.duration_seconds ? (" · " + meta.duration_seconds + "s") : "")
      + (meta.audit_date ? (" · " + meta.audit_date) : "");

    var noticesHtml = "";
    if (meta.source === "asr") {
      var prov = formatAsrProvenance(meta.provenance);
      var provBits = prov && prov.parts.length
        ? prov.parts.map(function (x) { return "<code>" + esc(x) + "</code>"; }).join(" · ")
        : "本地 Paraformer 机器转写";
      noticesHtml += '<div class="banner-notice"><b>机器转写溯源：</b>本报告基于本地 ASR 转写（' + provBits + "），请留意同音字、专有名词与数字疑误。</div>";
    }
    if (meta.web_search_degraded) {
      noticesHtml += '<div class="banner-notice"><b>联网查证降级提示：</b>本次本地引擎尝试联网/工具查证 '
        + (meta.tool_calls || 0) + " 次但全部失败（" + (meta.tool_errors || 0)
        + " 次错误），以下结论可能缺乏在线一手页面核验，请谨慎参考。</div>";
    }

    var traceHtml = renderTraceHtml(meta.trace);
    var methodBarHtml = (methodNote || toolStat || traceHtml) && state.methodNoteOpen
      ? '<div class="ov-method-bar" id="bannerMethodBar">'
        + (methodNote ? "<div><b>核查边界说明：</b>" + esc(methodNote) + "</div>" : "")
        + '<div class="tnum"><b>核查元信息：</b>' + esc(toolStat) + "</div>"
        + traceHtml
        + "</div>"
      : "";

    var hasTranscript = !!(report.transcript && report.transcript.length);
    var exportLinksHtml = report.id
      ? '<a class="soft-btn rect btn-export tactile" href="/api/audit/history/' + rid + '/export?fmt=md">' + ICON_DOWNLOAD + "<span>导出 MD</span></a>"
        + '<a class="soft-btn rect btn-export tactile" href="/api/audit/history/' + rid + '/export?fmt=html">' + ICON_DOWNLOAD + "<span>导出 HTML</span></a>"
      : "";

    var metaItems = [];
    if (meta.owner) metaItems.push('<span class="ov-meta-item">UP 主：' + esc(meta.owner) + "</span>");
    if (meta.duration) metaItems.push('<span class="ov-meta-item tnum">时长 ' + fmtDur(meta.duration) + "</span>");
    if (meta.part) metaItems.push('<span class="ov-meta-item">P' + esc(meta.page || 1) + " " + esc(meta.part) + "</span>");
    if (totalEvidence > 0) metaItems.push('<span class="ov-meta-item tnum">已交叉比对 ' + totalEvidence + " 份外部权威来源</span>");
    else if (meta.bvid) metaItems.push('<span class="ov-meta-item tnum">' + esc(meta.bvid) + "</span>");

    // Module ④: 视频内容总结 — 3-Column Bento Grid (gracefully hidden when key_points is empty)
    var kps = report.key_points || [];
    var summaryGridCols = kps.length === 1 ? " cols-1" : (kps.length === 2 ? " cols-2" : "");
    var summarySectionHtml = kps.length
      ? '<div class="summary-section">'
        + '<div class="section-kicker-row">'
        + '<span class="section-kicker"><span class="kicker-dot" style="background:var(--cyan)"></span>视频内容总结</span>'
        + "</div>"
        + '<div class="summary-grid' + summaryGridCols + '">'
        + kps.map(function (kp, idx) {
            var numStr = String(idx + 1).padStart(2, "0");
            var tsRaw = String(kp.timestamp || "").trim();
            var tsEl = "";
            if (tsRaw) {
              if (isValidTimestamp(tsRaw)) {
                tsEl = '<button type="button" class="tile-ts clickable tnum" data-jump-ts="' + esc(tsRaw) + '" title="点击定位原字幕">' + esc(tsRaw) + "</button>";
              } else {
                tsEl = '<span class="tile-ts tnum">' + esc(tsRaw) + "</span>";
              }
            }
            return '<div class="summary-tile">'
              + '<div class="tile-head">'
              + '<span class="tile-num tnum">' + numStr + "</span>"
              + tsEl
              + "</div>"
              + '<div class="tile-title">' + esc(kp.title || ("要点 " + numStr)) + "</div>"
              + '<p class="tile-desc">' + renderInlineCode(kp.summary || "") + "</p>"
              + "</div>";
          }).join("")
        + "</div></div>"
      : "";

    var footerHintHtml = totalClaims
      ? '点击进入核验页，逐条查看 <strong class="tnum">' + totalClaims + ' 条分论点</strong> 裁决、原字幕定位'
        + (totalEvidence ? ('与 <strong class="tnum">' + totalEvidence + " 份外部权威论据</strong>") : "")
      : "当前视频未识别出需标红的硬事实主张，可进入核验页查看放行修辞与原字幕对照";

    stage.innerHTML = '<section class="overview-stage page-animate">'
      + '<article class="editorial-card">'
      + '<div class="ov-subject-bar">'
      + '<div class="ov-subject-left">'
      + '<h1 class="ov-subject-title">' + esc(meta.title || "未命名视频") + "</h1>"
      + '<div class="ov-subject-meta">' + metaItems.join("") + "</div>"
      + "</div>"
      + '<div class="ov-subject-right">'
      + overviewSourceBadgeHtml(meta)
      + '<div class="ov-quick-ops">'
      + (hasTranscript ? '<button type="button" class="soft-btn rect btn-panel tactile" id="bannerSubBtn">' + ICON_SUBS + "<span>原字幕全文</span></button>" : "")
      + '<button type="button" class="soft-btn rect btn-copy tactile" id="bannerCopyPkgBtn">' + ICON_COPY + '<span class="copy-lbl">复制核查包</span></button>'
      + exportLinksHtml
      + "</div></div></div>"

      + '<div class="ov-verdict-hero' + heroRiskCls + '">'
      + '<div class="ov-verdict-top">'
      + '<div class="ov-verdict-left">'
      + '<span class="verdict-stamp ' + riskCls + '">' + esc(riskStampText(ov.risk_level, bCounts, totalClaims)) + "</span>"
      + '<span class="ov-answer-lead">' + renderInlineCode(answerLead) + "</span>"
      + "</div>"
      + '<div class="ov-score-stat tnum">'
      + '<span class="ov-score-big">' + (credScore != null ? (credScore + "%") : "—") + "</span>"
      + '<span class="ov-score-sub">综合可信度</span>'
      + "</div></div>"
      + '<div class="spectrum-wrap">'
      + buildOverviewSpectrumHtml(bCounts, totalClaims)
      + '<div class="spectrum-legend">'
      + buildOverviewLegendHtml(bCounts, totalClaims)
      + '<div class="spec-right-meta">'
      + '<span class="spec-source-note tnum">共拆解 ' + totalClaims + " 条核心分论点</span>"
      + '<button type="button" class="method-toggle-btn tactile" id="methodToggleBtn" aria-expanded="' + String(state.methodNoteOpen) + '">核查说明 ' + (state.methodNoteOpen ? "▴" : "▾") + "</button>"
      + "</div></div></div>"
      + methodBarHtml
      + "</div>"

      + '<div class="thesis-spotlight">'
      + '<div class="spotlight-tag">视频核心主张</div>'
      + '<blockquote class="thesis-quote">“' + esc(thesisQuoteText) + "”</blockquote>"
      + "</div>"

      + '<div class="judgment-card">'
      + '<div class="section-kicker-row">'
      + '<span class="section-kicker"><span class="kicker-dot" style="background:var(--gold)"></span>AI 核查总评</span>'
      + "</div>"
      + '<p class="judgment-copy">' + renderJudgmentHtml(judgmentText) + "</p>"
      + "</div>"

      + summarySectionHtml
      + noticesHtml

      + '<div class="ov-footer">'
      + '<span class="ov-footer-hint">' + footerHintHtml + "</span>"
      + '<button type="button" class="btn-primary-cta btn-cta tactile" id="goClaimsBtn">'
      + "<span>" + (totalClaims ? "查看分论点与查证论据" : "查看核查明细与修辞放行") + "</span>"
      + '<span class="arrow" aria-hidden="true">→</span>'
      + "</button>"
      + "</div>"
      + "</article></section>";

    bindBannerActions(report, claimsAll[0] || null);
    bindReaderAndTsActions(report, claimsAll[0] || null);
    if ($("goClaimsBtn")) {
      $("goClaimsBtn").onclick = function () {
        switchReportPage("claims");
      };
    }
  }

  /* --- Page 2: Claims & Evidence — High-Contrast Master-Detail --- */
  function renderReaderHtml(report, claim, claimNumber, totalClaims, animate) {
    if (!claim) {
      return '<div style="padding:36px 20px;color:var(--sub);font-size:14px;text-align:center;">当前筛选下暂无对应分论点。</div>';
    }
    var bucket = claimBucket(claim.verdict);
    var conf = claimConfScore(claim.verdict);
    var idxLabel = "分论点 " + String(claimNumber).padStart(2, "0") + " / " + String(totalClaims).padStart(2, "0");

    // Non-time sources remain static & non-clickable; valid timestamps link to original video at timestamp when bvid is present
    var rawTs = String(claim.timestamp || "").trim();
    var repMeta = (report && report.meta) || {};
    var tsDisplay = "";
    if (rawTs) {
      if (isValidTimestamp(rawTs) && repMeta.bvid) {
        var sec = Math.max(0, Math.floor(parseTsSec(rawTs)));
        var videoHref = "https://www.bilibili.com/video/" + encodeURIComponent(repMeta.bvid)
          + "?p=" + (Number(repMeta.page) || 1) + "&t=" + sec;
        tsDisplay = '<a class="ts-chip clickable tnum" href="' + esc(videoHref) + '" target="_blank" rel="noopener noreferrer" title="在新标签页打开 B 站原视频对应时间点">原视频 ' + esc(rawTs) + " ↗</a>";
      } else {
        tsDisplay = renderTsChip(rawTs, "", isValidTimestamp(rawTs) ? "原视频" : "");
      }
    } else if (claim.source_location && claim.source_location !== "subtitle") {
      tsDisplay = '<span class="ts-chip static">' + esc(claim.source_location === "title" ? "视频标题" : (claim.source_location === "description" ? "视频简介" : claim.source_location)) + "</span>";
    }

    // Stamp headline: verdict label (plus short cue if one_line_verdict is very concise)
    var stampText = claim.verdict_label || bucketShortLabel(bucket);

    // Inline Transcript Context Box (prev / gold-highlighted hit / next)
    var segs = report.transcript || [];
    var ctxHtml = "";
    var targetSec = parseTsSec(claim.timestamp);
    if (segs.length && targetSec >= 0) {
      var bestIdx = 0;
      var bestDiff = 1e9;
      segs.forEach(function (s, i) {
        var d = Math.abs((Number(s.from) || 0) - targetSec);
        if (d < bestDiff) { bestDiff = d; bestIdx = i; }
      });
      var start = Math.max(0, bestIdx - 1);
      var end = Math.min(segs.length, bestIdx + 2);
      ctxHtml = segs.slice(start, end).map(function (s, off) {
        var hit = (start + off) === bestIdx;
        var text = hit ? ("“" + esc(stripOuterQuotes(s.content)) + "”") : esc(s.content);
        return '<div class="sub-line' + (hit ? " hit" : "") + '"><span class="sub-ts tnum">' + esc(s.timestamp || fmtTsSec(s.from)) + "</span><span>" + text + "</span></div>";
      }).join("");
    } else if (claim.original_quote) {
      ctxHtml = '<div class="sub-line hit"><span class="sub-ts">' + esc(claim.timestamp || "原话") + '</span><span>“' + esc(stripOuterQuotes(claim.original_quote)) + "”</span></div>";
    } else {
      ctxHtml = '<div style="padding:10px 12px;font-size:13px;color:var(--sub);">该分论点来自标题或综合概括，未绑定单一时间轴原句。</div>';
    }
    if (claim.quote_verified === false) {
      ctxHtml += '<div class="ev-source-label" style="margin-top:6px;">注：未在原字幕中精确匹配到该原话</div>';
    }

    var evs = claim.evidence || [];
    var evHtml = evs.length
      ? evs.map(function (ev) {
          var href = safeUrl(ev.url);
          var domainLabel = href ? displayUrlPath(href) : "";
          var kindLabel = [ev.publisher, ev.date].filter(Boolean).join(" · ");
          var hpWarn = ev.is_homepage_only ? '<span class="home-warn">仅站点主页，非具体原文</span>' : "";
          var nfWarn = ev.is_not_found ? '<span class="home-warn">链接疑似失效 (404)</span>' : "";
          var summaryHtml = ev.chinese_explanation
            ? '<p class="ev-summary">' + renderInlineCode(ev.chinese_explanation) + "</p>"
            : "";
          var excerptHtml = ev.excerpt && ev.excerpt !== ev.chinese_explanation
            ? '<p class="ev-excerpt">原文：' + renderInlineCode(ev.excerpt) + "</p>"
            : "";

          var inner = '<div class="ev-top">'
            + '<div class="ev-title-wrap"><span class="ev-title">' + esc(ev.title || href || "参考来源") + "</span>" + hpWarn + nfWarn + "</div>"
            + (href ? '<span class="ev-arrow" aria-hidden="true">↗</span>' : "")
            + "</div>"
            + summaryHtml
            + excerptHtml
            + ((domainLabel || kindLabel)
                ? '<div class="ev-footer">'
                  + (domainLabel
                    ? '<span class="ev-domain-wrap"><span class="ev-domain-dot"></span><span class="ev-source-label">出处：</span>' + esc(domainLabel) + "</span>"
                      + (kindLabel ? '<span class="ev-kind">' + esc(kindLabel) + "</span>" : "")
                    : '<span class="ev-source-label">出处：' + esc(kindLabel) + "</span>")
                  + "</div>"
                : "");

          if (href) {
            return '<a class="evidence-card tactile" href="' + esc(href) + '" target="_blank" rel="noopener noreferrer">' + inner + "</a>";
          }
          return '<div class="evidence-card static-card">' + inner + "</div>";
        }).join("")
      : '<div style="padding:14px 16px;border-radius:14px;background:var(--surface-elev);border:1px solid var(--line);font-size:13px;color:var(--sub);">本次未附带外部在线一手页面链接。</div>';

    var showOneLine = claim.one_line_verdict && claim.one_line_verdict !== claim.reasoning;

    return '<div class="' + (animate ? "reader-animate" : "") + '" style="display:flex;flex-direction:column;gap:20px;">'
      + '<div class="detail-hero-box ' + bucket + '">'
      + '<div class="detail-top-meta">'
      + '<div class="detail-verdict-row">'
      + '<span class="verdict-stamp ' + bucket + '">' + esc(stampText) + "</span>"
      + '<span class="detail-index-label tnum">' + esc(idxLabel) + "</span>"
      + "</div>"
      + tsDisplay
      + "</div>"
      + '<h2 class="detail-headline">' + esc(claim.claim_text) + "</h2>"
      + (showOneLine ? '<p class="detail-one-line">' + renderInlineCode(claim.one_line_verdict) + "</p>" : "")
      + (claim.reasoning ? '<p class="detail-rationale">' + renderInlineCode(claim.reasoning) + "</p>" : "")
      + (claim.context_conditions ? '<div class="detail-cond"><b>适用语境与限制：</b>' + renderInlineCode(claim.context_conditions) + "</div>" : "")
      + '<div class="confidence-box">'
      + '<span class="conf-lbl">可信度评估</span>'
      + '<div class="conf-track"><div class="conf-fill ' + bucket + '" style="width:' + conf + '%"></div></div>'
      + '<span class="conf-pct ' + bucket + ' tnum">' + conf + "%</span>"
      + "</div></div>"

      + '<div>'
      + '<div class="section-head">'
      + '<span class="section-title"><span class="kicker-dot" style="background:var(--gold)"></span>原字幕时间戳摘录</span>'
      + (segs.length ? '<button type="button" class="section-sub-link tactile" id="openFullSubBtn">查看上下文全文 →</button>' : "")
      + "</div>"
      + '<div class="subtitle-context-box">' + ctxHtml + "</div>"
      + "</div>"

      + '<div>'
      + '<div class="section-head">'
      + '<span class="section-title"><span class="kicker-dot" style="background:var(--cyan)"></span>外部权威论据 · <span class="tnum">' + evs.length + "</span> 条</span>"
      + "</div>"
      + '<div class="evidence-list">' + evHtml + "</div>"
      + "</div>"
      + "</div>";
  }

  function buildVisibleClaims(claimsAll) {
    var indexedClaims = claimsAll.map(function (c, i) { return { idx: i, claim: c, bucket: claimBucket(c.verdict) }; });
    var visibleClaims = indexedClaims.filter(function (item) {
      return state.claimFilter === "all" || item.bucket === state.claimFilter;
    });
    if (!visibleClaims.length && state.claimFilter !== "all") {
      state.claimFilter = "all";
      visibleClaims = indexedClaims;
    }
    return visibleClaims;
  }

  function buildClaimListRowsHtml(visibleClaims, activeItem) {
    return visibleClaims.length
      ? visibleClaims.map(function (item) {
          var c = item.claim;
          var on = activeItem && item.idx === activeItem.idx;
          var conf = claimConfScore(c.verdict);
          var tsStatic = c.timestamp
            ? '<span class="ts-chip' + (isValidTimestamp(c.timestamp) ? " tnum" : " static") + '">' + esc(c.timestamp) + "</span>"
            : (c.source_location && c.source_location !== "subtitle"
                ? '<span class="ts-chip static">' + esc(c.source_location === "title" ? "标题" : (c.source_location === "description" ? "简介" : c.source_location)) + "</span>"
                : "");
          return '<button type="button" class="claim-item' + (on ? " selected" : "") + '"' + (on ? ' aria-current="true"' : "") + ' data-select-idx="' + item.idx + '" data-state="' + item.bucket + '">'
            + '<div class="ci-top">'
            + '<span class="verdict-badge ' + item.bucket + '"><span class="dot"></span>' + esc(bucketShortLabel(item.bucket)) + "</span>"
            + tsStatic
            + "</div>"
            + '<div class="ci-title">' + esc(c.claim_text) + "</div>"
            + '<div class="ci-foot">'
            + '<div class="mini-bar-wrap">'
            + '<div class="mini-track"><div class="mini-fill ' + item.bucket + '" style="width:' + conf + '%"></div></div>'
            + '<span class="mini-pct ' + item.bucket + ' tnum">' + conf + "%</span>"
            + "</div>"
            + '<span class="ci-ev-cnt tnum">' + (c.evidence ? c.evidence.length : 0) + " 条论据</span>"
            + "</div></button>";
        }).join("")
      : '<div style="padding:24px 14px;color:var(--sub);font-size:13px;text-align:center;">本视频未识别出需警示的可核查硬事实主张。</div>';
  }

  function applyClaimFilterSmooth(stage, report, nextFilter) {
    if (state.claimFilter === nextFilter) return;
    state.claimFilter = nextFilter;

    var claimsAll = report.claims || [];
    var totalClaims = claimsAll.length;
    var visibleClaims = buildVisibleClaims(claimsAll);
    var prevIdx = state.selectedClaimIdx;
    var activeItem = visibleClaims.find(function (item) { return item.idx === prevIdx; }) || visibleClaims[0] || null;
    if (activeItem) state.selectedClaimIdx = activeItem.idx;

    stage.querySelectorAll("[data-filter]").forEach(function (btn) {
      var k = btn.getAttribute("data-filter");
      var on = k === state.claimFilter;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", String(on));
    });

    var cntEl = $("listCount");
    if (cntEl) cntEl.textContent = visibleClaims.length + " / " + totalClaims;

    var listEl = $("indexList");
    if (listEl) {
      listEl.classList.remove("filter-animate");
      listEl.innerHTML = buildClaimListRowsHtml(visibleClaims, activeItem)
        + '<div class="index-active-bar" id="indexActiveBar" aria-hidden="true"></div>';
      void listEl.offsetWidth;
      listEl.classList.add("filter-animate");
      listEl.querySelectorAll("[data-select-idx]").forEach(function (btn) {
        btn.onclick = function () {
          selectClaimSmooth(parseInt(btn.getAttribute("data-select-idx"), 10), { fromClick: true });
        };
      });
      syncIndexActiveBar(false);
      observeIndexResize();
    }

    var pane = $("readerPane");
    if (pane && (!activeItem || activeItem.idx !== prevIdx)) {
      pane.innerHTML = renderReaderHtml(report, activeItem ? activeItem.claim : null, activeItem ? (activeItem.idx + 1) : 0, totalClaims, true);
      bindReaderAndTsActions(report, activeItem ? activeItem.claim : null);
    }
  }

  function renderClaimsPage(stage, report) {
    var claimsAll = report.claims || [];
    var bCounts = computeBucketCounts(claimsAll);
    var totalClaims = claimsAll.length;

    var visibleClaims = buildVisibleClaims(claimsAll);
    var activeItem = visibleClaims.find(function (item) { return item.idx === state.selectedClaimIdx; }) || visibleClaims[0] || null;
    if (activeItem) state.selectedClaimIdx = activeItem.idx;

    // Vibrant non-zero filter pills (Zero-Count Silence Rule!)
    var filters = [{ k: "all", label: "全部", cnt: totalClaims, cls: "", dot: "" }];
    if (bCounts.false) filters.push({ k: "false", label: "不可信", cnt: bCounts.false, cls: "f-red", dot: "var(--red-dot)" });
    if (bCounts.caution) filters.push({ k: "caution", label: "需限定", cnt: bCounts.caution, cls: "f-amber", dot: "var(--amber-dot)" });
    if (bCounts.neutral) filters.push({ k: "neutral", label: "证据不足", cnt: bCounts.neutral, cls: "f-neutral", dot: "var(--muted)" });
    if (bCounts.credible) filters.push({ k: "credible", label: "可信", cnt: bCounts.credible, cls: "f-green", dot: "var(--green-dot)" });

    var listRowsHtml = buildClaimListRowsHtml(visibleClaims, activeItem);

    // Collapsible Allowed Rhetoric at bottom of Left Index (Zero-Count Silence: hide when empty)
    var allowed = report.allowed_rhetoric || [];
    var rhetoricHtml = allowed.length
      ? '<div class="rhetoric-foot">'
        + '<button type="button" class="rhetoric-trigger" id="rhetoricBtn" aria-expanded="' + String(state.rhetoricOpen) + '">'
        + '<span>已放行合理修辞 / 过渡表述</span><strong class="tnum">' + allowed.length + ' 条 <span class="rh-caret">' + (state.rhetoricOpen ? "▴" : "▾") + "</span></strong></button>"
        + '<div class="acc-body' + (state.rhetoricOpen ? " open" : "") + '"><div class="acc-inner">'
        + '<div class="rhetoric-list">'
        + allowed.map(function (a) {
            var tag = renderTsChip(a.timestamp);
            return '<div class="rhetoric-item"><div class="rh-head">' + tag + "<span>“" + esc(a.quote) + "”</span></div>"
              + '<div class="rh-why">' + esc(a.reason_allowed) + "</div></div>";
          }).join("")
        + "</div></div></div></div>"
      : "";

    // Optional Transcript Anomalies collapsible
    var anomalies = report.transcript_anomalies || [];
    var anomaliesHtml = anomalies.length
      ? '<div class="rhetoric-foot anomaly-warn">'
        + '<button type="button" class="rhetoric-trigger" id="anomaliesBtn" aria-expanded="' + String(state.anomaliesOpen) + '">'
        + '<span>字幕 / 转写疑误警示</span><strong class="tnum">' + anomalies.length + ' 处 <span class="rh-caret">' + (state.anomaliesOpen ? "▴" : "▾") + "</span></strong></button>"
        + '<div class="acc-body' + (state.anomaliesOpen ? " open" : "") + '"><div class="acc-inner">'
        + '<div class="rhetoric-list">'
        + anomalies.map(function (a) {
            var tag = renderTsChip(a.timestamp);
            return '<div class="rhetoric-item"><div class="rh-head">' + tag + "<span>“" + esc(a.quote) + "”</span></div>"
              + '<div class="rh-why">' + esc(a.note) + "</div></div>";
          }).join("")
        + "</div></div></div></div>"
      : "";

    var collapsiblesHtml = (anomaliesHtml || rhetoricHtml)
      ? '<div class="list-collapsibles">' + anomaliesHtml + rhetoricHtml + "</div>"
      : "";

    stage.innerHTML = '<section class="claims-stage page-animate" data-switch-dir="' + (state.claimSwitchDir >= 0 ? "down" : "up") + '">'
      + '<div class="claims-toolbar">'
      + '<div class="filter-pills" role="group" aria-label="按可信度筛选">'
      + filters.map(function (f) {
          var isOn = state.claimFilter === f.k;
          return '<button type="button" class="filter-pill tactile ' + f.cls + (isOn ? " active" : "") + '" data-filter="' + f.k + '" aria-pressed="' + String(isOn) + '">'
            + (f.dot ? '<span class="dot" style="background:' + f.dot + '"></span>' : "")
            + "<span>" + f.label + "</span>"
            + '<span class="cnt tnum">' + f.cnt + "</span>"
            + "</button>";
        }).join("")
      + "</div>"
      + "</div>"

      + '<div class="master-detail">'
      + '<aside class="claims-list-panel">'
      + '<div class="panel-header-row">'
      + "<span>分论点索引</span>"
      + '<span class="mono-meta tnum" id="listCount">' + visibleClaims.length + " / " + totalClaims + "</span>"
      + "</div>"
      + '<div class="claims-items-stack" id="indexList">' + listRowsHtml + '<div class="index-active-bar" id="indexActiveBar" aria-hidden="true"></div></div>'
      + collapsiblesHtml
      + "</aside>"

      + '<article class="detail-panel" id="readerPane">'
      + renderReaderHtml(report, activeItem ? activeItem.claim : null, activeItem ? (activeItem.idx + 1) : 0, totalClaims, false)
      + "</article>"
      + "</div></section>";

    syncIndexActiveBar(false);
    observeIndexResize();

    stage.querySelectorAll("[data-select-idx]").forEach(function (btn) {
      btn.onclick = function () {
        selectClaimSmooth(parseInt(btn.getAttribute("data-select-idx"), 10), { fromClick: true });
      };
    });

    stage.querySelectorAll("[data-filter]").forEach(function (btn) {
      btn.onclick = function () {
        applyClaimFilterSmooth(stage, report, btn.getAttribute("data-filter"));
      };
    });

    if ($("rhetoricBtn")) {
      $("rhetoricBtn").onclick = function () {
        state.rhetoricOpen = !state.rhetoricOpen;
        this.setAttribute("aria-expanded", String(state.rhetoricOpen));
        var caret = this.querySelector(".rh-caret");
        if (caret) caret.textContent = state.rhetoricOpen ? "▴" : "▾";
        this.nextElementSibling.classList.toggle("open", state.rhetoricOpen);
      };
    }
    if ($("anomaliesBtn")) {
      $("anomaliesBtn").onclick = function () {
        state.anomaliesOpen = !state.anomaliesOpen;
        this.setAttribute("aria-expanded", String(state.anomaliesOpen));
        var caret = this.querySelector(".rh-caret");
        if (caret) caret.textContent = state.anomaliesOpen ? "▴" : "▾";
        this.nextElementSibling.classList.toggle("open", state.anomaliesOpen);
      };
    }

    bindReaderAndTsActions(report, activeItem ? activeItem.claim : null);
  }

  function bindBannerActions(report, activeClaim) {
    if ($("methodToggleBtn")) {
      $("methodToggleBtn").onclick = function () {
        state.methodNoteOpen = !state.methodNoteOpen;
        renderReportStage($("stage"), report);
      };
    }
    if ($("bannerSubBtn")) {
      $("bannerSubBtn").onclick = function () {
        openFullTranscriptSheet(activeClaim && isValidTimestamp(activeClaim.timestamp) ? activeClaim.timestamp : null);
      };
    }
    if ($("bannerCopyPkgBtn")) {
      $("bannerCopyPkgBtn").onclick = function () {
        var btn = this;
        var src = activeSubtitleSource();
        if (src && src.origin === "extract" && state.lastExtractJob && (!report.meta || !report.meta.bvid || src.meta.bvid === report.meta.bvid)) {
          exportPromptPackage({ extract_job_id: src.jobId, result_index: src.resultIndex, track_index: src.trackIndex }, btn);
          return;
        }
        if (report.transcript && report.transcript.length) {
          var m = report.meta || {};
          exportPromptPackage({
            manual: {
              bvid: m.bvid || "",
              title: m.title || "视频字幕",
              owner: m.owner || "",
              url: m.url || "",
              duration: m.duration || 0,
              page: m.page || 1,
              part: m.part || "",
              lan: m.lan || "zh",
              lan_doc: m.lan_doc || "字幕",
              source: m.source || "manual",
              provenance: m.provenance || null,
              body: report.transcript.map(function (s) {
                return { from: Number(s.from || 0), to: Number(s.to || s.from || 0), content: s.content || "" };
              })
            }
          }, btn);
          return;
        }
        toast("当前报告不含原字幕正文，无法生成核查包", "info");
      };
    }
  }

  function bindReaderAndTsActions(report, activeClaim) {
    var openSubBtn = $("openFullSubBtn");
    if (openSubBtn) {
      openSubBtn.onclick = function () {
        openFullTranscriptSheet(activeClaim && isValidTimestamp(activeClaim.timestamp) ? activeClaim.timestamp : null);
      };
    }
    document.querySelectorAll("[data-jump-ts]").forEach(function (btn) {
      btn.onclick = function () {
        openFullTranscriptSheet(btn.getAttribute("data-jump-ts"));
      };
    });
  }

  var _indexResizeObserver = null;
  function observeIndexResize() {
    var listEl = $("indexList");
    if (!listEl) return;
    if (_indexResizeObserver) {
      _indexResizeObserver.disconnect();
      _indexResizeObserver = null;
    }
    if (typeof ResizeObserver !== "undefined") {
      _indexResizeObserver = new ResizeObserver(function () {
        syncIndexActiveBar(false);
      });
      _indexResizeObserver.observe(listEl);
    }
  }

  function scrollClaimRowIntoView(listEl, row, smooth) {
    if (!listEl || !row) return;
    if (listEl.scrollHeight <= listEl.clientHeight + 2) return;
    var rowTop = row.offsetTop;
    var rowBottom = rowTop + row.offsetHeight;
    var viewTop = listEl.scrollTop;
    var viewBottom = viewTop + listEl.clientHeight;
    var targetTop = null;
    if (rowTop < viewTop + 6) {
      targetTop = Math.max(0, rowTop - 6);
    } else if (rowBottom > viewBottom - 6) {
      targetTop = Math.max(0, rowBottom - listEl.clientHeight + 6);
    }
    if (targetTop !== null) {
      if (smooth && listEl.scrollTo) {
        listEl.scrollTo({ top: targetTop, behavior: "smooth" });
      } else {
        listEl.scrollTop = targetTop;
      }
    }
  }

  function syncIndexActiveBar(animate) {
    var bar = $("indexActiveBar");
    var row = document.querySelector("#indexList .claim-item.selected");
    if (!bar || !row) {
      if (bar) bar.style.opacity = "0";
      return;
    }
    var targetH = Math.max(18, row.offsetHeight - 30);
    var targetY = row.offsetTop + 15;
    if (!animate) {
      bar.style.transition = "none";
      bar.style.height = targetH + "px";
      bar.style.transform = "translate3d(0, " + targetY + "px, 0)";
      bar.style.opacity = "1";
      void bar.offsetWidth;
      bar.style.transition = "";
      return;
    }
    bar.style.height = targetH + "px";
    bar.style.transform = "translate3d(0, " + targetY + "px, 0)";
    bar.style.opacity = "1";
  }

  function selectClaimSmooth(idx, opts) {
    opts = opts || {};
    if (state.selectedClaimIdx === idx) return;
    var report = state.currentReport;
    if (!report || !report.claims || !report.claims[idx]) return;
    var dir = idx >= state.selectedClaimIdx ? 1 : -1;
    state.claimSwitchDir = dir;
    state.selectedClaimIdx = idx;

    var cs = document.querySelector(".claims-stage");
    if (cs) {
      cs.setAttribute("data-switch-dir", dir >= 0 ? "down" : "up");
    }

    var selectedRow = null;
    document.querySelectorAll("#indexList .claim-item").forEach(function (row) {
      var active = parseInt(row.getAttribute("data-select-idx"), 10) === idx;
      row.classList.remove("claim-just-selected");
      row.classList.toggle("selected", active);
      if (active) {
        selectedRow = row;
        row.setAttribute("aria-current", "true");
        void row.offsetWidth;
        row.classList.add("claim-just-selected");
      } else {
        row.removeAttribute("aria-current");
      }
    });

    var listEl = $("indexList");
    if (selectedRow) {
      scrollClaimRowIntoView(listEl, selectedRow, !opts.instantScroll);
    }
    syncIndexActiveBar(true);

    var pane = $("readerPane");
    if (pane) {
      var claim = report.claims[idx];
      pane.innerHTML = renderReaderHtml(report, claim, idx + 1, report.claims.length, true);
      bindReaderAndTsActions(report, claim);
      if (opts.fromClick && window.innerWidth <= 1080 && pane.scrollIntoView) {
        var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        requestAnimationFrame(function () {
          pane.scrollIntoView({ block: "start", behavior: reducedMotion ? "auto" : "smooth" });
        });
      }
    }
  }

  /* ========================================================================
     SLIDE-OVER SHEETS: HISTORY & FULL TRANSCRIPT
     ======================================================================== */
  function openSheet(mode, title) {
    state.sheetMode = mode;
    $("sheetTitle").textContent = title;
    $("sheetBackdrop").classList.add("open");
    var sh = $("sideSheet");
    sh.classList.add("open");
    sh.setAttribute("aria-hidden", "false");
  }

  function closeSheet() {
    state.sheetMode = null;
    $("sheetBackdrop").classList.remove("open");
    var sh = $("sideSheet");
    sh.classList.remove("open");
    sh.setAttribute("aria-hidden", "true");
  }

  function loadHistory(query) {
    var q = (query || "").trim();
    return fetch("/api/audit/history" + (q ? ("?q=" + encodeURIComponent(q)) : ""), { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        var items = d.items || [];
        if (!q) {
          state.historyItems = items;
          state.historyTotal = d.total || items.length;
          if ($("histCountPill")) $("histCountPill").textContent = String(state.historyTotal);
          if ($("mobHistCnt")) $("mobHistCnt").textContent = String(state.historyTotal);
          if (state.mode === "idle") renderStage();
        }
        return items;
      })
      .catch(function () { return []; });
  }

  function openHistorySheet() {
    state.sheetSearch = "";
    openSheet("history", "本地核查历史");
    var tb = $("sheetToolbar");
    tb.style.display = "flex";
    tb.innerHTML = '<input type="search" id="histSearchInput" placeholder="搜索标题、BV 号、UP 主或结论…">'
      + '<button type="button" class="soft-btn rect btn-danger tactile" id="histClearBtn" style="height:30px;">清空全部</button>';
    $("histSearchInput").oninput = function (ev) {
      state.sheetSearch = ev.target.value;
      renderHistorySheetBody();
    };
    $("histClearBtn").onclick = clearAllHistory;
    renderHistorySheetBody();
  }

  function renderHistorySheetBody() {
    loadHistory(state.sheetSearch).then(function (items) {
      if (state.sheetMode !== "history") return;
      var box = $("sheetBody");
      if (!items.length) {
        box.innerHTML = '<div style="padding:36px 16px;text-align:center;color:var(--sub);font-size:13px;">暂无本地核查历史记录</div>';
        return;
      }
      var activeId = state.currentReport ? state.currentReport.id : "";
      box.innerHTML = items.map(function (it) {
        var rid = encodeURIComponent(it.id);
        var bCls = riskBadgeClass(it.risk_level);
        var c = it.counts || {};
        var statBits = [];
        if (c.false_claim) statBits.push("虚假 " + c.false_claim);
        if (c.misleading_exaggeration) statBits.push("夸大 " + c.misleading_exaggeration);
        if (c.supported) statBits.push("可信 " + c.supported);
        return '<div class="hist-card' + (it.id === activeId ? " on" : "") + '">'
          + '<button type="button" class="hist-card-open" data-open-rep="' + esc(it.id) + '">'
          + '<div class="hist-card-top">'
          + '<span class="v-badge ' + bCls + '"><i></i>' + esc(it.risk_label || it.risk_level) + "</span>"
          + '<span class="tnum" style="font-size:11px;color:var(--muted);">' + esc(it.audit_date || "") + "</span>"
          + "</div>"
          + '<div class="hist-card-title">' + esc(it.title) + "</div>"
          + '<div class="hist-card-sub">'
          + [it.bvid || "-", it.engine_name || it.engine_id, statBits.join(" / ")].filter(Boolean).map(esc).join(" · ")
          + "</div></button>"
          + '<div class="hist-card-ops">'
          + '<a class="soft-btn rect btn-export tactile" style="height:26px;font-size:11.5px;" href="/api/audit/history/' + rid + '/export?fmt=md">' + ICON_DOWNLOAD + "<span>MD</span></a>"
          + '<a class="soft-btn rect btn-export tactile" style="height:26px;font-size:11.5px;" href="/api/audit/history/' + rid + '/export?fmt=html">' + ICON_DOWNLOAD + "<span>HTML</span></a>"
          + '<button type="button" class="soft-btn rect btn-danger tactile" style="height:26px;font-size:11.5px;margin-left:auto;" data-del-rep="' + esc(it.id) + '">删除</button>'
          + "</div></div>";
      }).join("");

      box.querySelectorAll("[data-open-rep]").forEach(function (b) {
        b.onclick = function () { openHistoryReport(b.getAttribute("data-open-rep")); };
      });
      box.querySelectorAll("[data-del-rep]").forEach(function (b) {
        b.onclick = function () { deleteHistoryReport(b.getAttribute("data-del-rep")); };
      });
    });
  }

  function openHistoryReport(reportId) {
    fetch("/api/audit/history/" + encodeURIComponent(reportId), { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (rep) {
        if (rep.error) { toast("报告不存在", "err"); return; }
        closeSheet();
        loadReportIntoStage(rep, { fromHistory: true });
        window.scrollTo({ top: 0, behavior: "smooth" });
      })
      .catch(function () { toast("读取报告失败", "err"); });
  }

  function deleteHistoryReport(reportId) {
    fetch("/api/audit/history/" + encodeURIComponent(reportId), { method: "DELETE" })
      .then(function () {
        toast("已删除该条历史记录", "info");
        loadHistory();
        if (state.sheetMode === "history") renderHistorySheetBody();
      });
  }

  function clearAllHistory() {
    if (!confirm("确定清空全部本地 AI 核查历史记录吗？此操作不可撤销。")) return;
    fetch("/api/audit/history", { method: "DELETE" })
      .then(function () {
        toast("已清空全部历史记录", "ok");
        loadHistory();
        if (state.sheetMode === "history") renderHistorySheetBody();
      });
  }

  function openFullTranscriptSheet(highlightTs) {
    var segs = (state.currentReport && state.currentReport.transcript) || [];
    if (!segs.length) {
      var src = activeSubtitleSource();
      segs = src ? src.lines : [];
    }
    if (!segs.length) {
      toast("当前暂无原字幕内容", "info");
      return;
    }
    state.sheetSearch = "";
    state.sheetHighlightTs = highlightTs || null;
    openSheet("transcript", "原字幕全文对照（" + segs.length + " 句）");
    var tb = $("sheetToolbar");
    tb.style.display = "flex";
    tb.innerHTML = '<input type="search" id="sheetSubSearch" placeholder="在全文中检索关键词…">'
      + '<button type="button" class="soft-btn rect btn-copy tactile" id="sheetCopySubBtn" style="height:30px;">' + ICON_COPY + '<span class="copy-lbl">复制</span></button>';
    var subSearchEl = $("sheetSubSearch");
    if (subSearchEl) {
      var sheetComposing = false;
      subSearchEl.addEventListener("compositionstart", function () { sheetComposing = true; });
      subSearchEl.addEventListener("compositionend", function (ev) {
        sheetComposing = false;
        state.sheetSearch = ev.target.value;
        renderTranscriptSheetBody(segs, false);
      });
      subSearchEl.oninput = function (ev) {
        if (sheetComposing || ev.isComposing) return;
        state.sheetSearch = ev.target.value;
        renderTranscriptSheetBody(segs, false);
      };
    }
    $("sheetCopySubBtn").onclick = function () {
      var plain = segs.map(function (s) { return "[" + (s.timestamp || fmtTsSec(s.from)) + "] " + s.content; }).join("\n");
      copyText(plain, this, "已复制全部原字幕", "已复制");
    };
    renderTranscriptSheetBody(segs, true);
  }

  function renderTranscriptSheetBody(segs, scrollAndPulse) {
    var q = state.sheetSearch.trim();
    var qLower = q.toLowerCase();
    var targetSec = state.sheetHighlightTs ? parseTsSec(state.sheetHighlightTs) : -1;
    var bestIdx = -1;
    if (targetSec >= 0) {
      var bestDiff = 1e9;
      segs.forEach(function (s, idx) {
        var d = Math.abs((Number(s.from) || parseTsSec(s.timestamp) || 0) - targetSec);
        if (d < bestDiff) { bestDiff = d; bestIdx = idx; }
      });
    }

    var box = $("sheetBody");
    var rows = [];
    segs.forEach(function (s, idx) {
      var ts = s.timestamp || fmtTsSec(s.from);
      if (qLower && String(s.content || "").toLowerCase().indexOf(qLower) < 0 && ts.indexOf(qLower) < 0) return;
      var isHit = idx === bestIdx;
      rows.push('<div class="ctx-row' + (isHit ? " focus" : "") + '" ' + (isHit ? 'id="sheetHitRow"' : "") + ' style="background:' + (isHit ? "var(--hit-bg)" : "var(--surface-2)") + ';">'
        + '<span class="ts tnum">' + esc(ts) + "</span><span>" + highlightSearch(s.content, q) + "</span></div>");
    });
    box.innerHTML = rows.length ? rows.join("") : '<div style="padding:28px;text-align:center;color:var(--sub);font-size:13px;">未匹配到对应字幕句</div>';

    if (scrollAndPulse) {
      var hitRow = $("sheetHitRow");
      if (hitRow) {
        setTimeout(function () {
          hitRow.scrollIntoView({ behavior: "smooth", block: "center" });
          hitRow.classList.remove("pulse-hit");
          void hitRow.offsetWidth;
          hitRow.classList.add("pulse-hit");
        }, 120);
      }
    }
  }

  /* ========================================================================
     LOCAL ENGINE & APPEARANCE SETTINGS MODAL (WITH FULL DRAFT ISOLATION)
     ======================================================================== */
  function cloneSettingsForDraft() {
    var base = state.settings || {
      enabled_by_default: false,
      engine_id: state.selectedEngine || "codex",
      strictness: state.strictness || "balanced",
      timeout_seconds: 300,
      history_limit: 50,
      engines: {}
    };
    var copy = JSON.parse(JSON.stringify(base));
    if (!copy.engines || typeof copy.engines !== "object") copy.engines = {};
    return copy;
  }

  function openSettingsModal(focusEngine) {
    closePopover();
    state.settingsDraft = cloneSettingsForDraft();
    state.themeDraft = state.themePref;
    state.settingsModalEngine = focusEngine || state.selectedEngine || "codex";
    renderSettingsModal();
    var m = $("aiSettingsMask");
    m.classList.add("open");
    m.setAttribute("aria-hidden", "false");
  }

  function closeSettingsModal(discardDraft) {
    if (discardDraft && state.themeDraft !== state.themePref) {
      // Theme preference was previewed inside modal; revert if user cancelled!
      applyTheme(state.themeDraft, { animate: false, skipPersist: true });
    }
    state.settingsDraft = null;
    var m = $("aiSettingsMask");
    m.classList.remove("open");
    m.setAttribute("aria-hidden", "true");
  }

  function syncSettingsThemeSeg(activePref) {
    document.querySelectorAll("#settingsThemeSeg [data-theme-pref]").forEach(function (b) {
      var on = b.getAttribute("data-theme-pref") === activePref;
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function renderSettingsModal() {
    var s = state.settingsDraft || cloneSettingsForDraft();
    state.settingsDraft = s;
    var eid = state.settingsModalEngine || s.engine_id || "codex";

    syncSettingsThemeSeg(state.themePref);

    var tabs = $("settingsEngineTabs");
    tabs.innerHTML = state.engines.map(function (e) {
      var on = e.id === eid ? " on" : "";
      var ready = e.installed ? " ready" : "";
      return '<button type="button" class="opt-chip tactile' + on + '" data-eid="' + esc(e.id) + '">'
        + '<span class="edot' + ready + '"></span>' + esc(e.short_name || e.name) + "</button>";
    }).join("");
    tabs.querySelectorAll("[data-eid]").forEach(function (b) {
      b.onclick = function () {
        captureSettingsModalDraft();
        state.settingsModalEngine = b.getAttribute("data-eid");
        renderSettingsModal();
      };
    });

    var info = engineInfo(eid);
    var ec = (s.engines && s.engines[eid]) || {};
    $("setEngineDesc").innerHTML = "<b>" + esc(info.name) + "</b> · "
      + (info.installed
          ? '<span style="color:var(--green);">已检测到：' + esc(info.executable) + "</span>"
          : '<span style="color:var(--amber);">未自动检测到</span> · ' + esc(info.install_hint || ""));

    $("setExe").value = ec.executable || "";
    $("setModel").value = ec.model || "";
    $("setProfile").value = ec.profile || (eid === "dsh" ? "headless" : "");
    $("setExtraArgs").value = ec.extra_args || "";
    $("setCustomCmd").value = ec.custom_command || "";
    $("setSandboxChk").checked = !!ec.enable_sandbox;
    $("setTimeout").value = s.timeout_seconds || 300;
    $("setHistoryLimit").value = s.history_limit || 50;
    $("setDefaultOnChk").checked = !!s.enabled_by_default;

    $("setCustomRow").style.display = eid === "custom" ? "flex" : "none";
    $("setExeRow").style.display = eid === "custom" ? "none" : "flex";
    $("setModelRow").style.display = (eid === "agy" || eid === "gemini" || eid === "codex") ? "flex" : "none";
    $("setProfileRow").style.display = eid === "dsh" ? "flex" : "none";
    $("setSandboxRow").style.display = (eid === "agy" || eid === "gemini") ? "flex" : "none";
    $("setSandboxLabel").textContent = eid === "agy"
      ? "启用 Antigravity CLI --sandbox 终端沙箱限制（可选）"
      : "启用 Gemini CLI --sandbox 沙箱参数（需本机已装 Docker/Podman 时再勾选）";

    var extraHint = $("setExtraArgsHint");
    if (eid === "agy") {
      $("setExtraArgs").placeholder = "例如：--effort high";
      extraHint.textContent = "支持 --effort low|medium|high 等 Antigravity CLI 参数。";
    } else if (eid === "dsh") {
      $("setExtraArgs").placeholder = "例如：--patch C:\\path\\to\\extra.yml";
      extraHint.textContent = "dsh 不支持 -m 参数，如需覆写模型或配置请通过 --patch <yaml路径> 传入（自动置于 --json 之前）。";
    } else if (eid === "codex") {
      $("setExtraArgs").placeholder = "例如：--reasoning-effort high";
      extraHint.textContent = "";
    } else if (eid === "gemini") {
      $("setExtraArgs").placeholder = "例如：--approval-mode default";
      extraHint.textContent = "";
    } else {
      $("setExtraArgs").placeholder = "可选附加参数";
      extraHint.textContent = "";
    }

    var sandboxNoteRow = $("setSandboxNoteRow");
    var sandboxNote = $("setSandboxNote");
    if (eid === "agy") {
      sandboxNoteRow.style.display = "flex";
      sandboxNote.textContent = "安全沙箱：Antigravity CLI 以无头 stream-json + --disable-slash-commands 在独立空临时目录运行，未授权时自动拒绝写文件与终端命令，仅允许联网查证与结构化输出。";
    } else if (eid === "codex") {
      sandboxNoteRow.style.display = "flex";
      sandboxNote.textContent = "安全沙箱：Codex CLI 始终强制启用 -s read-only 只读沙箱与独立空临时目录，无需手动开关。";
    } else if (eid === "dsh") {
      sandboxNoteRow.style.display = "flex";
      sandboxNote.textContent = "安全沙箱：DeepSeek Harness（dsh）调用时始终强制注入 DSH_PERMISSION_MODE=read-only 只读沙箱并在独立空临时目录运行。";
    } else if (eid === "custom") {
      sandboxNoteRow.style.display = "flex";
      sandboxNote.textContent = "安全隔离：自定义 CLI 将在独立空临时目录运行并剥离 BiliScribe 环境变量，如需只读沙箱请在命令模板中自行配置。";
    } else {
      sandboxNoteRow.style.display = "none";
      sandboxNote.textContent = "";
    }

    $("engineTestRes").className = "test-res";
    $("engineTestRes").textContent = "";
  }

  function captureSettingsModalDraft() {
    if (!state.settingsDraft) state.settingsDraft = cloneSettingsForDraft();
    var draft = state.settingsDraft;
    var eid = state.settingsModalEngine;
    if (!draft.engines || typeof draft.engines !== "object") draft.engines = {};
    var ec = draft.engines[eid] || {};
    ec.executable = $("setExe").value.trim();
    if (eid === "agy" || eid === "gemini" || eid === "codex") {
      ec.model = $("setModel").value.trim();
    }
    if (eid === "dsh") {
      ec.profile = $("setProfile").value.trim() || "headless";
    }
    ec.extra_args = $("setExtraArgs").value.trim();
    ec.custom_command = $("setCustomCmd").value.trim();
    if (eid === "agy" || eid === "gemini") {
      ec.enable_sandbox = $("setSandboxChk").checked;
    }
    draft.engines[eid] = ec;
    draft.timeout_seconds = parseInt($("setTimeout").value, 10) || 300;
    draft.history_limit = parseInt($("setHistoryLimit").value, 10) || 50;
    draft.enabled_by_default = $("setDefaultOnChk").checked;
  }

  function testModalEngine() {
    captureSettingsModalDraft();
    var eid = state.settingsModalEngine;
    var draft = state.settingsDraft || cloneSettingsForDraft();
    var ec = (draft.engines && draft.engines[eid]) || {};
    var box = $("engineTestRes");
    box.className = "test-res ok";
    box.textContent = "正在探测并测试启动本地 CLI…";
    fetch("/api/audit/engines/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        engine_id: eid,
        executable: ec.executable,
        model: ec.model,
        extra_args: ec.extra_args,
        profile: ec.profile,
        enable_sandbox: ec.enable_sandbox,
        custom_command: ec.custom_command
      })
    })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        box.className = "test-res " + (d.ok ? "ok" : "err");
        box.textContent = d.message || (d.ok ? "连接正常" : "连接失败");
      })
      .catch(function (e) {
        box.className = "test-res err";
        box.textContent = "测试请求失败：" + e.message;
      });
  }

  function saveSettingsModal() {
    captureSettingsModalDraft();
    var draft = state.settingsDraft || cloneSettingsForDraft();
    var chosenEngine = state.settingsModalEngine;
    var newDefaultOn = !!draft.enabled_by_default;

    // Persist chosen theme preference
    try { localStorage.setItem(THEME_STORAGE_KEY, state.themePref); } catch (e) {}
    state.themeDraft = state.themePref;

    var payload = {
      enabled_by_default: newDefaultOn,
      engine_id: chosenEngine,
      strictness: state.strictness,
      timeout_seconds: draft.timeout_seconds,
      history_limit: draft.history_limit,
      engines: draft.engines
    };
    fetch("/api/audit/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (d) {
        var prevDefaultOn = state.persistedDefaultOn;
        state.settings = d.settings;
        state.selectedEngine = d.settings.engine_id || chosenEngine;
        state.persistedDefaultOn = !!d.settings.enabled_by_default;
        if (state.persistedDefaultOn !== prevDefaultOn) {
          state.aiEnabled = state.persistedDefaultOn;
        }
        state.engines = d.engines || [];
        syncCommandUI();
        renderTopEnginePill();
        renderPopoverEnginePills();
        closeSettingsModal(false);
        renderStage();
        toast("已保存本地 AI 引擎与外观设置", "ok");
      })
      .catch(function (e) { toast("保存失败：" + e.message, "err"); });
  }

  function openOutputFolder() {
    fetch("/api/open-output", { method: "POST" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d && d.ok === false) toast("打开失败：" + (d.error || ""), "err");
        else toast("已打开本地输出目录", "info");
      })
      .catch(function () {});
  }

  /* ========================================================================
     GLOBAL EVENT WIRING & INITIALIZATION
     ======================================================================== */
  function init() {
    // 1. Top-left circular wave theme toggle
    $("themeWaveBtn").onclick = function () {
      var next = state.themeResolved === "dark" ? "light" : "dark";
      applyTheme(next, { animate: true });
    };

    // 2. Command capsule controls
    $("urlInput").addEventListener("input", function () { syncUrlInputs("single"); });
    $("urlInput").addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") { ev.preventDefault(); startExtract(); }
    });
    $("batchUrls").addEventListener("input", function () { syncUrlInputs("batch"); });
    $("exampleUrlBtn").onclick = function () {
      $("batchUrls").value = DEFAULT_EXAMPLE_URL;
      syncUrlInputs("batch");
    };
    $("clearUrlsBtn").onclick = function () {
      $("batchUrls").value = "";
      $("urlInput").value = "";
      syncUrlInputs("batch");
    };

    $("paramBtn").onclick = function (ev) {
      ev.stopPropagation();
      state.popOpen = !state.popOpen;
      syncCommandUI();
    };
    document.addEventListener("click", function (ev) {
      if (state.popOpen && !$("cmdAnchor").contains(ev.target)) {
        closePopover();
      }
    });

    // Export format multi-select chips
    document.querySelectorAll("#fmtChips [data-fmt]").forEach(function (btn) {
      btn.onclick = function () {
        var f = btn.getAttribute("data-fmt");
        var idx = state.fmts.indexOf(f);
        if (idx >= 0) {
          if (state.fmts.length === 1) { toast("至少保留一种导出格式", "info"); return; }
          state.fmts.splice(idx, 1);
        } else {
          state.fmts.push(f);
        }
        document.querySelectorAll("#fmtChips [data-fmt]").forEach(function (x) {
          var on = state.fmts.indexOf(x.getAttribute("data-fmt")) >= 0;
          x.classList.toggle("on", on);
          x.setAttribute("aria-pressed", on ? "true" : "false");
        });
        syncCommandUI();
      };
    });

    // Language single-select chips
    document.querySelectorAll("#langChips [data-lang]").forEach(function (btn) {
      btn.onclick = function () {
        state.langMode = btn.getAttribute("data-lang");
        document.querySelectorAll("#langChips [data-lang]").forEach(function (x) {
          var on = x.getAttribute("data-lang") === state.langMode;
          x.classList.toggle("on", on);
          x.setAttribute("aria-pressed", on ? "true" : "false");
        });
      };
    });

    // ASR toggle
    $("asrToggle").onchange = function (ev) {
      state.asrLocal = ev.target.checked;
      syncCommandUI();
    };

    // Strictness chips
    document.querySelectorAll("#strictChips [data-strict]").forEach(function (btn) {
      btn.onclick = function () {
        state.strictness = btn.getAttribute("data-strict");
        renderPopoverStrictness();
        saveQuickPref({ strictness: state.strictness });
      };
    });

    // Main AI toggle — STRICT ISOLATION & NEVER overwrites enabled_by_default!
    $("aiToggle").onchange = function (ev) {
      state.aiEnabled = ev.target.checked;
      if (!state.aiEnabled) {
        if (state.mode === "report" || state.mode === "audit_error") {
          state.mode = hasTranscriptAvailable() ? "subtitles" : "idle";
        }
        toast("已切换为纯字幕模式（无 AI 观点与裁决）", "info");
      } else {
        if (state.currentReport && (state.mode === "subtitles" || state.mode === "idle")) {
          state.mode = "report";
        } else if (state.auditError && (state.mode === "subtitles" || state.mode === "idle")) {
          state.mode = "audit_error";
        }
        toast("已开启 AI 论点可信度核查", "info");
      }
      syncCommandUI();
      renderStage();
    };

    $("goBtn").onclick = startExtract;
    $("cmdCancelBtn").onclick = cancelActiveAudit;
    $("popFolderBtn").onclick = openOutputFolder;
    $("popSettingsLink").onclick = function () { openSettingsModal(); };

    // 3. Topbar right, dual-page switcher & mobile bar buttons
    document.querySelectorAll("[data-report-page]").forEach(function (btn) {
      btn.onclick = function () {
        switchReportPage(btn.getAttribute("data-report-page"));
      };
    });
    $("openHistoryBtn").onclick = openHistorySheet;
    $("openSettingsBtn").onclick = function () { openSettingsModal(); };
    $("mobHistoryBtn").onclick = openHistorySheet;
    $("mobSettingsBtn").onclick = function () { openSettingsModal(); };
    $("mobLoginBtn").onclick = function () {
      openLogin(state.logged ? "重新扫码登录" : "扫码登录 B 站账号");
    };

    // 4. Slide-over sheet close
    $("closeSheetBtn").onclick = closeSheet;
    $("sheetBackdrop").onclick = closeSheet;

    // 5. QR login modal close
    $("loginCloseBtn").onclick = closeLogin;
    $("loginMask").addEventListener("click", function (ev) {
      if (ev.target === $("loginMask")) closeLogin();
    });

    // 6. Settings modal controls (Theme seg + engine controls + draft rollback)
    document.querySelectorAll("#settingsThemeSeg [data-theme-pref]").forEach(function (btn) {
      btn.onclick = function () {
        var pref = btn.getAttribute("data-theme-pref");
        syncSettingsThemeSeg(pref);
        applyTheme(pref, { animate: false, skipPersist: true });
      };
    });
    $("settingsCloseX").onclick = function () { closeSettingsModal(true); };
    $("settingsCancelBtn").onclick = function () { closeSettingsModal(true); };
    $("aiSettingsMask").addEventListener("click", function (ev) {
      if (ev.target === $("aiSettingsMask")) closeSettingsModal(true);
    });
    $("settingsTestBtn").onclick = testModalEngine;
    $("settingsSaveBtn").onclick = saveSettingsModal;

    // 7. Keyboard navigation: ↑ / ↓ for left claims index (Page 2), Escape to close popovers/drawers/modals
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") {
        if ($("aiSettingsMask").classList.contains("open")) { closeSettingsModal(true); return; }
        if ($("loginMask").classList.contains("open")) { closeLogin(); return; }
        if (state.sheetMode) { closeSheet(); return; }
        if (state.popOpen) { closePopover(); return; }
      }
      if (state.mode !== "report" || state.reportPage !== "claims" || state.sheetMode) return;
      if ($("aiSettingsMask").classList.contains("open") || $("loginMask").classList.contains("open")) return;
      if (ev.target && (ev.target.tagName === "INPUT" || ev.target.tagName === "TEXTAREA" || ev.target.isContentEditable)) return;
      if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;

      var rows = Array.prototype.slice.call(document.querySelectorAll("#indexList .claim-item"));
      if (!rows.length) return;
      ev.preventDefault();
      var curPos = rows.findIndex(function (r) { return r.classList.contains("selected"); });
      var nextPos = ev.key === "ArrowDown" ? Math.min(rows.length - 1, curPos + 1) : Math.max(0, curPos - 1);
      if (rows[nextPos]) {
        selectClaimSmooth(parseInt(rows[nextPos].getAttribute("data-select-idx"), 10), { instantScroll: true });
      }
    });

    // Initial render & async data hydration
    syncCommandUI();
    renderStage();
    loadStatus();
    loadAuditSettings();
    loadHistory();
  }

  // Expose minimal debug/integration hooks for testing if needed
  window.BiliScribeUI = {
    loadReport: loadReportIntoStage,
    setReportPage: switchReportPage,
    setRunningState: function (kind, payload) {
      if (kind === "audit") {
        state.aiEnabled = true;
        state.mode = "running_audit";
        state.auditRunning = payload;
        state.auditLastActivityAt = Date.now();
      } else if (kind === "extract") {
        state.mode = "running_extract";
        state.extractRunning = payload;
      }
      syncCommandUI();
      renderStage();
    },
    setPureSubtitles: function (job) {
      state.aiEnabled = false;
      state.lastExtractJob = job;
      state.activeResultIdx = 0;
      state.activeTrackIdx = 0;
      state.mode = "subtitles";
      syncCommandUI();
      renderStage();
    },
    openSettings: openSettingsModal,
    openHistory: openHistorySheet,
    applyTheme: applyTheme
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
