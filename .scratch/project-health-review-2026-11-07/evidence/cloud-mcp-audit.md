# Cloud Worker and MCP Contract Audit

Date: 2026-11-07 (Asia/Shanghai)
Auditor scope: `site/` Worker, local MCP server, shared extraction/export rules, security, session/cache isolation, allowed paths, and the cloud/MCP extraction-only boundary.
Result vocabulary: **confirmed bug**, **risk**, and **unverified**. These are not implementation priorities; impact and evidence confidence are stated separately.

## 1. Checked object and method

- Repository: `D:\AI\BiliScribe`
- HEAD: `6a8e4323dd16c8925c7bc7629f9f7b9e2b14a55a`
- Current-tree product files dirty before this audit: `AGENTS.md`, `biliscribe/asr.py`, `biliscribe/audio.py`, `biliscribe/service.py`, `biliscribe/web/server.py`, `biliscribe/web/static/index.html`, `tests/test_audio_source.py`, and `tests/test_core.py`.
- The audit included those current-tree files, especially dirty `biliscribe/service.py`. `site/worker.mjs`, `biliscribe/mcp_server.py`, and `docs/mcp-local-ai.md` are clean relative to HEAD. Relevant SHA-256 digests were recorded during the audit; no product file was changed.
- Required context read: root `AGENTS.md`, `.scratch/project-health-review-2026-11-07/plan.md`, and `docs/mcp-local-ai.md`.
- `codebase-design` was applied as the architecture vocabulary and review skill. Its parallel scoped-exploration workflow was unavailable in this session, so the audit used separate Worker, MCP, and shared-rule evidence passes and then cross-checked the call seams.
- No real Bilibili request was made. No real cookie, environment secret, cloud secret, or deployed session was read or printed. No live cloud request or deployment inspection was performed.
- No full automated suite, build, deployment, or GPU job was run. Parent owns those checks. Focused repros used synthetic data in OS temporary directories and mocked external responses.
- Environment used by the focused repros: Windows, Node `v24.16.0`, Python `3.13.13`.
- Runnable evidence artifacts:
  - `evidence/cloud-session-repro.mjs` with compact result `evidence/cloud-session-repro.json`.
  - `evidence/cloud-mcp-repro.py` with compact result `evidence/cloud-mcp-repro.json`.

## 2. Confirmed bugs

### CB-01: Worker subtitle bodies are cached across user sessions

**Impact:** potentially high when multiple authenticated sessions share one Worker isolate. The repro demonstrates that restricted, session-derived data can be read from an account-independent cache without reaching the second session's denied body endpoint. This establishes a cache-scope **authorization-check bypass possibility**; it does **not** claim or observe a leak in the deployed Site.
**Evidence confidence:** high; reproduced through the public Worker request path with two synthetic sessions.

Owning source:

- `site/worker.mjs:14` creates one module-global `subtitleCache` for all requests.
- `site/worker.mjs:459` scopes track metadata only by `bvid`, `aid`, and `cid`.
- `site/worker.mjs:531` scopes body cache only by `bvid`, `aid`, `cid`, and the normalized URL origin/path. It omits a session or account identity.
- `site/worker.mjs:532` returns that cached body before any authenticated request at `site/worker.mjs:536`.
- `site/worker.mjs:547` stores the body globally.
- `site/worker.mjs:155-156` and `site/worker.mjs:661-662` show that extraction otherwise carries a session-specific `SESSDATA`; that identity is not propagated into either cache key.

Exact runnable repro:

```powershell
node .scratch\project-health-review-2026-11-07\evidence\cloud-session-repro.mjs --json .scratch\project-health-review-2026-11-07\evidence\cloud-session-repro.json
```

The script copies `site/worker.mjs` into an OS temporary directory, replaces only the HTML placeholder in that temporary build, mocks every Bilibili endpoint, and removes the temporary build afterward. It uses two synthetic sessions. The synthetic body endpoint permits `user1` and returns HTTP 403 for `user2`.

Observed result from `cloud-session-repro.json`:

- Control: direct `user2` extraction remains an error after the mocked body endpoint denies all six retry attempts.
- After `user1` caches the body: `user2` extraction returns `ok`.
- `user2` makes zero body requests.
- `user2` receives the `user1` restricted synthetic body.

Limitation: the site is described as private, but privacy does not establish single-user/no-session-sharing in a Worker isolate. No deployed account topology or real subtitle visibility was inspected, so this is not a report of an observed production leak.

Matrix: **SEC02 fail; S05 fail for cross-session cache isolation.**

### CB-02: MCP accepts invalid formats and reports an existing subtitle as absent

**Impact:** medium; callers receive a false no-subtitle result after subtitle lookup and body download already succeeded.
**Evidence confidence:** high; reproduced through the registered MCP tool.

Owning source:

- Generated MCP schema exposes `formats` as an unconstrained `list[str]` (`biliscribe/mcp_server.py:140-142`; confirmed with `mcp.list_tools()`).
- `biliscribe/mcp_server.py:156-157` passes the list directly to `extract_one`.
- `biliscribe/service.py:147` silently drops unknown formats into `valid_fmts`.
- `biliscribe/service.py:311` is entered only for `valid_fmts`, so all-invalid input writes nothing.
- `biliscribe/service.py:328-338` then classifies the no-file result as `no_subtitle`/`subtitle_absent` even though the lookup and body fetch succeeded.

Exact runnable repro:

```powershell
.\.venv\Scripts\python.exe .scratch\project-health-review-2026-11-07\evidence\cloud-mcp-repro.py --json .scratch\project-health-review-2026-11-07\evidence\cloud-mcp-repro.json
```

The script mocks the registered MCP tool's Bilibili client and ASR engine. No external request, credential, audio decoder, model, or GPU is used.

Observed result from `cloud-mcp-repro.json`: subtitle body fetches = `1`, status = `no_subtitle`, reason = `subtitle_absent`, file count = `0`.

Limitation: this proves wrong error semantics for invalid caller input. It does not show that a valid language-selected extraction fails.

Matrix: **S03 fail; U03 fail; X01 fail for format-parameter validation.**

### CB-03: MCP subtitle exports overwrite despite the documented no-overwrite contract

**Impact:** medium; a repeated extraction can replace an existing export.
**Evidence confidence:** high; reproduced through the registered MCP tool.

Owning source:

- `docs/mcp-local-ai.md:101-105` says the export directory defaults to `output` and states, “Exports never replace an existing file.” The following example describes numbered ASR output names.
- `biliscribe/mcp_server.py:149-150` resolves/creates the subtitle output directory and passes it to the shared extractor.
- `biliscribe/service.py:311` uses `Path.write_text`, which truncates and replaces an existing target. It does not use the collision-avoiding `_write_asr_export` path.
- By contrast, `biliscribe/mcp_server.py:123-136` implements exclusive `x` creation for ASR exports.

The same exact `cloud-mcp-repro.py` runnable above calls the registered tool twice with the same mocked video, format, output directory, and filename while changing the synthetic body.

Observed result: both calls return the same path and the second call replaces the first content (`sameOutputPath=true`, `firstContentReplaced=true`). The script's caller-selected output directory lives under an OS temporary directory.

Limitation: the documentation's final example is ASR-specific. If the intended guarantee applies only to `transcribe_local_audio`, the documentation needs to state that boundary. The current unqualified sentence does not.

Matrix: **X03 fail; U03 fail.**

### CB-04: MCP ASR responses omit timestamp-source provenance unless an export is requested

**Impact:** medium; a transcript returned through MCP retains model/device/source but loses the timestamp provenance required by the engineering rules.
**Evidence confidence:** high; reproduced through the registered MCP tool with a synthetic engine.

Owning source:

- Every internal `Segment` carries `timestamp_source` at `biliscribe/asr.py:21-28`.
- `biliscribe/asr.py:162-164` converts segments into body dictionaries with only `from`, `to`, and `content`, dropping `timestamp_source`.
- `biliscribe/mcp_server.py:184-186` restores timestamp provenance only inside the optional file metadata.
- The direct MCP return at `biliscribe/mcp_server.py:191-195` has `source`, `model_id`, and `device`, but no `timestamp_source` or per-segment provenance.

The same exact `cloud-mcp-repro.py` runnable above replaces `ASR_ENABLED`, audio-path validation, probing, conversion, and engine with synthetic in-memory implementations. No model or audio decoder runs. The compact result records the returned top-level keys and segment keys.

Observed result: top-level keys are `audio_path`, `device`, `duration_seconds`, `model_id`, `output_path`, `segments`, and `source`; every returned segment has only `content`, `from`, and `to`.

Matrix: **A05 fail; H04 risk for future history/re-export if only the MCP response is stored.**

### CB-05: Python and Worker timestamp rendering differ at half-millisecond boundaries

**Impact:** low-to-medium; shared subtitle timestamp semantics can differ for inputs whose fractional-second precision reaches an exact half millisecond.
**Evidence confidence:** high in the implementation difference; reachability in ordinary Bilibili data is unverified.

Owning source:

- Python uses `round(float(seconds) * 1000)` at `biliscribe/subtitles.py:21`. Python rounds the exact tie to even.
- Worker uses `Math.round(Number(value) * 1000)` at `site/worker.mjs:557`. JavaScript rounds the tie upward.

Controlled result:

- Input segment: `from=0.0005`, `to=1.0005`.
- Python SRT cue: `00:00:00,000 --> 00:00:01,000`.
- Worker SRT cue: `00:00:00,001 --> 00:00:01,001`.

Limitation: both implementations round total milliseconds first and avoid `59,1000`; the defect is the tie rule, not the carry structure. No real Bilibili fixture with a half-millisecond value was inspected.

Matrix: **X02 fail at tie boundary; X04 fail for shared timestamp parity.**

## 3. Risks

### R-01: `extract_subtitles` accepts an unrestricted caller-selected output path

`biliscribe/mcp_server.py:149-150` resolves arbitrary `output_dir` input and creates it. The generated MCP schema exposes this string without path constraints. A local MCP client can therefore direct subtitle exports to any directory writable by the Python process.

Repro evidence: the registered tool created a requested directory outside the project output directory and wrote a valid mocked subtitle there. This is an authorized local-client capability, not a remote privilege escalation. No junction/symlink output escape was tested.

The ASR output path is different: `biliscribe/mcp_server.py:181-183` takes it only from operator configuration/environment. `BILISCRIBE_MCP_AUDIO_DIRS` governs input audio, not output.

Matrix: **SEC03 risk; SEC04 output-path risk.**

### R-02: local track caches persist signed subtitle URLs

`biliscribe/api.py:88-90` says the signed `auth_key` remains in the query and is “never logged or persisted separately.” However, `biliscribe/api.py:526` serializes each full track dictionary, including `track["subtitle_url"]`, into `*_list.json`.

A temp-cache repro with a synthetic signed query confirmed that the query string was present in the cache file. The cache is local and normally expires after the cache TTL, but it is a signed-URL artifact covered by the SEC01 review category.

Matrix: **SEC01 risk; H09 risk if future history reuses the same serializer.**

### R-03: the Worker's stated 30-day session lifetime is not enforced server-side

The login creates `savedAt` and sets a 30-day browser cookie at `site/worker.mjs:156-159`. `site/worker.mjs:170` only reports the computed expiry. `unseal` at `site/worker.mjs:60-67` does not check `savedAt`, and `extract` at `site/worker.mjs:661-662` accepts any decryptable session containing `SESSDATA`.

A synthetic session whose `savedAt` was advanced by 31 days was still accepted and reached a mocked Bilibili body fetch (`staleSessionAccepted=true`). A normal browser should discard the `Max-Age` cookie; this risk requires a copied/replayed cookie or a client that ignores the browser expiry. Bilibili itself may reject the embedded session earlier.

Matrix: **SEC02 risk.**

### R-04: MCP tools expose no output schema and no enumerated format contract

`mcp.list_tools()` reports `outputSchema: null` for all three tools. `extract_subtitles.formats` is an arbitrary string array, and `output_format` on the ASR tool is a bare string constrained only at execution time. This makes successful outputs and parameter errors harder for clients to validate consistently and directly contributes to CB-02.

Matrix: **U03 risk; B01 risk for documented/help/generated-interface alignment.**

## 4. Unverified or limited findings

### U-01: ownership author-id normalization differs, but upstream reachability is unknown

Worker requires `author_mid` to match `/^\d+$/` and then compares string equality (`site/worker.mjs:366-370`). Python converts both values with `int()` (`biliscribe/api.py:270-276`). Consequently, an upstream string value such as `"00123"` would match owner `123` locally but be an ownership conflict in the Worker; `"+123"` would match locally and be unverified in the Worker.

Normal Bilibili JSON appears to represent `mid` as a number, so this is not confirmed reachable from the normal API. If malformed or string-typed metadata must be handled, the shared ownership decision table is not aligned.

Matrix: **S02 unverified; X04 unverified.**

### U-02: audio-input path checks are structurally safe, but symlink-escape runtime was not completed

`biliscribe/mcp_server.py:53-59` calls `Path.resolve(strict=True)`, verifies the resolved object is a file, and then checks exact root equality or ancestor membership. This rejects direct sibling-prefix paths and symlink targets that resolve outside configured roots. `tests/test_mcp.py:40-52` covers direct allowed/denied paths, but that test was not rerun by this audit.

The attempted Windows directory-symlink repro could not create the symlink under the available privilege (`symlinkEscapeReproRan=false`). Source evidence strongly favors rejection, but no executed junction/symlink result exists here. Output-directory policy remains the separate risk R-01.

Matrix: **SEC04 mostly pass by source; symlink/junction execution unverified.**

### U-03: no live deployment identity, platform limit, or cloud secret strength was verified

No live cloud request was made, so deployed code revision, instance reuse, account topology, and platform request limits are unknown. The Worker expects a 32-byte AES-GCM key (`site/README.md:11`), but Web Crypto also accepts 16- and 24-byte AES keys, and `site/worker.mjs:46-49` does not reject those lengths. This is only an external-configuration risk because no deployment secret was inspected.

Matrix: **B01 unverified; O02 unverified; SEC01/SEC02 deployment limit.**

## 5. Boundary and shared-rule conclusions

- **Extraction-only Worker boundary: pass by source.** The Worker has no audio download, ASR import, or ASR endpoint. Its extraction path fetches metadata and subtitle bodies only (`site/worker.mjs:457-548`, `site/worker.mjs:589-657`). Cloud outputs are returned as browser-download content rather than Worker filesystem writes.
- **MCP `extract_subtitles` boundary: pass by source.** `biliscribe/mcp_server.py:156-157` calls `extract_one` without an ASR engine or audio source; `force_asr` remains false. This prevents audio/ASR fallback even when subtitle tracks are absent.
- **MCP ASR separation: pass by source.** `biliscribe/mcp_server.py:166-174` handles a local allowlisted file, creates a temporary WAV, and does not create a Bilibili client. ASR dependency imports remain lazy in `biliscribe/asr.py:90-102`.
- **Explicit opt-in/default boundary: pass by source.** `docs/mcp-local-ai.md:61-69,95-99` describes MCP ASR as disabled by default; `biliscribe/mcp_server.py:24-25,164-165` enforces that. No argument on `extract_subtitles` can enable ASR.
- **Language matching: pass by source for the inspected aliases.** Worker `site/worker.mjs:352-359` and Python `biliscribe/service.py:74-94` both canonicalize `cmn`, `zh-cn`, `zh-hans`, and `zh-hant`, normalize case/underscore, and allow hyphen-part matching. No task history requires cloud/MCP language behavior to imply ASR parity.
- **Ownership validation: pass by source for the normal numeric-metadata path.** Both implementations require request-created approval for the exact track/context, bind it to video and page, reject explicit conflicts before caching/fetching, and allow opaque modern resources only with modern-request provenance (`site/worker.mjs:389-455`; `biliscribe/api.py:476-518`). U-01 is the malformed-author-id exception.
- **Filename sanitization: pass by source for controlled forbidden characters.** Worker `site/worker.mjs:551-553` and Python `biliscribe/subtitles.py:11-13` replace the same Windows-forbidden characters, trim, and fall back to `untitled`; their differing maximum lengths are explicit call-site choices. Output collision behavior does not align for MCP subtitle repeats (CB-03).
- **URL and rendering safety: no confirmed injection or host-allowlist bypass found.** Worker subtitle URLs require HTTPS, no credentials/port override, and Bilibili/hdslb domain membership (`site/worker.mjs:227-249`). Dynamic titles, errors, names, and subtitle-adjacent client fields are escaped before HTML interpolation (`site/client.js:4-5,152-168`). Format values are Worker-validated at `site/worker.mjs:666-668`.
- **Credential handling: no confirmed response/log leak.** Worker site cookies are `HttpOnly; Secure; SameSite=Strict` (`site/worker.mjs:31-32`); no cookie value is returned by the status/extract response paths. MCP returns paths and transcript metadata, not the local cookie file. R-02 remains an internal local cache risk for signed subtitle URLs.

## 6. Matrix summary

| Matrix ID | Result | Evidence summary | Limitation |
|---|---|---|---|
| S02 | Pass by source for normal metadata | Approval/context/fingerprint checks before cache/export | U-01 string author-id normalization not live-tested |
| S03 | **Fail** | CB-02: invalid format after successful track/body fetch becomes `subtitle_absent` | MCP-focused mock |
| S04 | Pass by source | Shared Chinese alias logic in Worker and service | No cross-entry execution fixture run |
| S05 | **Fail** | CB-01: cache lacks session/account scope | Actual deployed multi-user topology unknown |
| S06 | Partially checked | Both adapters have finite retry loops and classify 401/403/429 sources | No timed network/retry sequence repro |
| S07 | Pass by source | Worker `MAX_URLS=3`, `MAX_PAGES=8`; partial per-URL results are retained | No live batch request |
| A02 | Pass by source | MCP ASR explicit env opt-in; extract tool cannot pass ASR dependencies | No real ASR environment run |
| A03 | Pass by source | Size, duration, temporary directory, ffprobe/ffmpeg checks precede inference | No ffmpeg/model execution; symlink runtime incomplete |
| A05 | **Fail** | CB-04: direct MCP ASR response loses timestamp provenance | Synthetic engine only |
| X01 | **Fail** | CB-02 silently drops invalid formats | Valid formats inspected by source |
| X02 | **Fail** | CB-05 half-millisecond tie differs | Ordinary upstream precision not proven |
| X03 | **Fail** | CB-03 repeat MCP subtitle export overwrites | Docs sentence boundary ambiguity noted |
| X04 | **Fail** | CB-05 timestamp tie; U-01 author-id normalization | Same |
| SEC01 | Risk | R-02 signed query persisted in local list cache | Local cache only; 24h TTL |
| SEC02 | **Fail / risk** | CB-01 cross-session body reuse; R-03 no server age enforcement | Deployed sessions not accessed |
| SEC03 | Risk | Worker URL/rendering controls pass; R-01 unrestricted MCP output dir | No output symlink/junction repro |
| SEC04 | Mostly pass by source, limited | Resolved audio path must be inside configured root | Symlink repro blocked by Windows privilege; output policy risk R-01 |
| U03 | **Fail** | CB-02, CB-03; no MCP output schemas | Protocol suite not run by this agent |
| O02 | Unverified | Worker source is extraction-only; build/current deployment not checked | No live cloud/build request, per scope |
| T01 | Focused mock evidence only | All audit repros mocked external calls | Parent owns full suites |
| D01 | No refactor conclusion | Evidence is confined to the cache seam, parameter boundary, and shared formatter | No implementation requested |

## 7. Recommended handling order

1. Make cloud subtitle and track caching depend on an authorization/session scope and ensure cached bodies cannot cross sessions. (CB-01)
2. Enforce the MCP format contract before subtitle lookup and return a parameter error without misclassifying subtitle absence. (CB-02)
3. Restore the documented no-overwrite behavior for MCP subtitle exports and define whether arbitrary `output_dir` is an intended tool capability or an operator-only setting. (CB-03, R-01)
4. Preserve ASR timestamp provenance in direct MCP responses and reconcile Python/Worker millisecond tie rounding. (CB-04, CB-05)
5. Review local signed-URL cache storage and server-side session age enforcement. (R-02, R-03)
6. Add MCP output schemas/enumerations and a junction/symlink authorization-path fixture after the behavior is fixed. (R-04, U-02)

No product code, issue ticket, history implementation, or Git state was changed by this audit. This report and the standalone repro scripts/results above were the only files written.
