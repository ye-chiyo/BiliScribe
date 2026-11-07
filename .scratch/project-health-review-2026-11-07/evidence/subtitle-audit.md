# Subtitle / API / Auth Extraction Audit

Date: 2026-11-07 (Asia/Shanghai)
Audit object: current working tree at HEAD `6a8e4323dd16c8925c7bc7629f9f7b9e2b14a55a`
Scope: Python subtitle discovery, API/auth behavior, ownership, cache/export correctness, language matching, names, timestamps, and local/Worker parity. ASR internals and Web UX were excluded.

## Working-tree and method

- Pre-existing dirty files at audit time: `AGENTS.md`, `biliscribe/asr.py`, `biliscribe/audio.py`, `biliscribe/service.py`, `biliscribe/web/server.py`, `biliscribe/web/static/index.html`, `tests/test_audio_source.py`, `tests/test_core.py`, plus untracked `.scratch/progress-observability/` and `.scratch/project-health-review-2026-11-07/`.
- `biliscribe/api.py`, `biliscribe/auth.py`, `biliscribe/subtitles.py`, `site/worker.mjs`, `tests/test_ownership_extraction.py`, `tests/test_subtitle_guard.py`, and both Worker ownership suites were unchanged from HEAD. `biliscribe/service.py` is dirty, so its current worktree version was reviewed.
- No product file, commit, branch, cache, credential file, or real Bilibili endpoint was changed or accessed. Focused repros used mocked HTTP or in-memory fake clients and OS temporary directories.
- The `improve-codebase-architecture` workflow calls for a scoped exploration subagent. Two scoped reviewers were launched, but the nested Codex runtime rejected its own exec bridge before either read the repository (`runtime registration requires a client in the service's installed package family`). The parent therefore completed two equivalent read-only passes: API/auth/language/error behavior, then ownership/cache/export/naming/timestamp behavior. This is a tooling limitation, not a code finding.
- The parent reports its test run as 97 pytest tests, 5 maintenance tests, and 39 Node tests passing. They are useful regression evidence but do not cover the cases below. This audit did not rerun those broad suites.

## Verdict

| ID | Class | Impact | Matrix |
|---|---|---|---|
| F01 | Confirmed bug | Local subtitle-list cache persists signed subtitle URLs, contrary to the stated cache/diagnostic privacy rule. | SEC01, S02, S05 |
| F02 | Confirmed bug | Two selected tracks with the same `lan` address one local filename; the later body overwrites the earlier one. Worker emits duplicate names. | S04, X01, X03, X04 |
| F03 | Confirmed bug | A later per-track failure leaves an earlier successful file on disk while the job result records `files: []`. | S07, Q03 |
| F04 | Confirmed bug | A non-list subtitle `body` is accepted and cached locally; JSON export can then report success with an object-valued body. | S03, S05, X01, X04 |
| F05 | Confirmed bug | Zero-byte or field-incomplete modern Protobuf metadata is treated like a successful empty result and can become `subtitle_absent`. | S03, S06 |
| F06 | Confirmed bug | Invalid local export format names are silently removed and can be mislabeled `subtitle_absent`; the Worker rejects them. | X01, X04, U03 |
| F07 | Confirmed bug | Cloud `/api/status` reports an explicit invalid-login API response as offline instead of logged out/expired. | S06 |
| R01 | Risk | Python and Worker round exact half-milliseconds differently, so timestamp output can differ by 1 ms for non-integer-millisecond inputs. | X02, X04 |

## Confirmed bugs

### F01 — Signed subtitle URLs are persisted in the local metadata cache

**Evidence:** `docs/spec-subtitle-ownership.md:58` says diagnostic/cache material must not contain a complete signed URL. Modern parsing puts the complete `subtitle_url` into a track (`biliscribe/api.py:204-209`), and `_cache_tracks` serializes the complete track with `_atomic_json_write` (`biliscribe/api.py:520-530`). The cached envelope therefore contains the URL's query signature. The body-cache key correctly excludes the query (`biliscribe/api.py:693-700`), but the metadata cache does not.

**Focused repro:** a `BiliClient` with mocked modern metadata and an obviously synthetic `auth_key` populated an isolated temporary cache. Observable result: `synthetic_signature_persisted=True`. No signature value, cookie, credential file, or real URL was printed.

**Affected rule:** SEC01 and the existing ownership spec's cache/diagnostic rule. This is a local at-rest exposure; it does not invalidate the ownership decision itself.

**Limit:** file ACLs were not inspected. Worker keeps a copy in its documented in-memory cache (`site/worker.mjs:431-434`) rather than durable storage, so this finding is confirmed for the Python disk cache.

### F02 — Same-language tracks overwrite one another

**Evidence:** local filenames use only the selected track's `lan` (`biliscribe/service.py:303-311`). The loop writes every selected track with `write_text`, so another valid resource with the same language code targets the same file. Worker constructs the same stem at `site/worker.mjs:631-638`; two resources produce duplicate `files[].name` entries there.

**Focused repro:** a mocked single-page video returned two ownership-approved tracks, both `ai-zh`, with different resource IDs and bodies A/B. Observable result:

```text
tracks= 2
files= ['duplicate-test_BV1234567890.ai-zh.txt', 'duplicate-test_BV1234567890.ai-zh.txt']
contents= ['TRACK-B', 'TRACK-B']
unique_paths= 1
```

The first body is lost while the result still counts two tracks. Existing fixtures cover multiple distinct languages, but none exercises two distinct resources with the same exact language code.

**Limit:** no real duplicate-language upstream sample was requested or accessed. Local overwrite is deterministic for the mocked response. The Worker's duplicate-name consequence depends on the excluded Web download UX.

### F03 — Partial file output is hidden when a later track fails

**Evidence:** successful tracks are written immediately (`biliscribe/service.py:302-312`). A later non-signature body error is re-raised (`biliscribe/service.py:264-269`), so `extract_one` never returns the accumulated result. `JobManager` catches the exception and appends an error result with an empty file list (`biliscribe/service.py:502-506`).

**Focused repro:** track A returned a valid body and track B raised a mocked `network_error`. Observable result:

```text
raised= network_error
files_after_error= ['partial-test_BV1234567890.ai-zh.txt']
contents= ['EXPORTED-BEFORE-FAILURE']
```

This violates the requirement to expose partial failure truthfully. Existing tests cover all-or-nothing cases, not output written before a later failure.

### F04 — Invalid subtitle-body shape can be cached and exported as success

**Evidence:** local download executes `r.json().get("body", []) or []` without checking that the value is a list (`biliscribe/api.py:728-737`) and caches any truthy result (`biliscribe/api.py:745-747`). Cache hits return any truthy JSON value (`biliscribe/api.py:702-706`). `to_json` then serializes that value directly (`biliscribe/subtitles.py:63-65`), while the service treats the export loop as successful (`biliscribe/service.py:302-316`).

**Focused repros:** a mocked HTTP 200 response with `body: {"unexpected":"object"}` was returned and re-read from cache as a `dict`; a mocked extraction with that body and JSON output produced `status=ok tracks=1 files=1 body_type_in_export=dict`.

The Worker checks `Array.isArray(data.body)` (`site/worker.mjs:543-547`), so it does not export this shape, but it classifies it as empty body instead of `subtitle_parse_error`. Existing tests cover network failure and empty array, not schema-invalid body values.

### F05 — Malformed or missing modern metadata can be reported as confirmed absence

**Evidence:** local `parse_web_subtitle_response` returns `[]` when field 1 is absent (`biliscribe/api.py:187-192`) and silently skips track entries missing `lan` or URL (`biliscribe/api.py:204-206`). Worker does the same (`site/worker.mjs:290-306`). With no legacy tracks and no earlier exception, `get_subtitle_list` reaches `return []` (`biliscribe/api.py:661-663`), which the service maps to absent subtitle (`biliscribe/service.py:333-338`).

**Focused repro:** exact observations from the owning local parser:

```text
zero_bytes= []
missing_fields= []
```

The researched valid empty sample is a two-byte `0a00`; a zero-byte or structurally incomplete response is not equivalent to that confirmation. Existing malformed-Protobuf tests use a truncated varint (`0a80`) and therefore miss zero-byte/missing-field cases (`tests/test_ownership_extraction.py:125-139`, `site/tests/ownership.test.mjs:113-127`).

**Limit:** real upstream HTTP-200 empty/incomplete frequency was not tested because live Bilibili access was prohibited.

### F06 — Invalid local format names become `subtitle_absent`

**Evidence:** the service silently filters formats to known converters (`biliscribe/service.py:147`) instead of rejecting the request. If subtitle data exists but every requested format was filtered out, no file is written; final status logic then falls through to `subtitle_absent` (`biliscribe/service.py:328-338`). Local Web accepts an unconstrained string list (`biliscribe/web/server.py:21-28`), as do CLI/MCP request paths. Worker rejects unsupported formats (`site/worker.mjs:666-668`).

**Parent probe evidence:** an invalid format request was confirmed to return `subtitle_absent`. The passing suites do not change that result because they exercise valid formats.

### F07 — Cloud status conflates invalid login with offline state

**Evidence:** `biliJson` correctly turns auth error codes into an `auth_required` exception (`site/worker.mjs:118-127`). However, `/api/status` catches every exception and returns `offline: true` (`site/worker.mjs:164-173`). Local `nav()` instead maps auth codes to `isLogin: false` and reserves `None` for transport failure (`biliscribe/api.py:750-760`).

**Focused repro:** mocked QR login succeeded, then mocked nav returned API code `-101`. `/api/status` returned:

```text
status= {"logged_in":false,"offline":true,"uname":"","error":"not logged in"}
```

No real credential, cookie value, environment value, or Bilibili request was used. The Worker tests do not cover a nav API error response.

## Risk and unverified items

### R01 — Cross-adapter half-millisecond rounding differs

Python uses `round(float(seconds) * 1000)` (`biliscribe/subtitles.py:16-26`), while Worker uses `Math.round(... * 1000)` (`site/worker.mjs:556-563`). Exact half-millisecond repro:

```text
1.2345 -> Python 00:00:01,234; Worker 00:00:01,235
1.2335 -> Python 00:00:01,234; Worker 00:00:01,234
```

Common existing samples use millisecond-or-coarser values and remain aligned. No valid current upstream sample with half-millisecond precision was accessed, so this remains a parity risk rather than a proven live-content defect. A shared explicit rounding rule or validated timestamp precision would remove it.

### Unverified, not counted as bugs

- Short-link redirects, av/BV equivalence, live P selection, and real response precision were not exercised against Bilibili.
- Live retry counts, latency distributions, and whether upstream can emit zero-byte metadata were not measured.
- Long Windows paths, locale behavior, and the effect of duplicate Worker filenames in a browser remain unverified.
- The parent-reported custom Web output-directory download 403 belongs to the Web/security audit, not this subtitle report.

## Verified behavior and test coverage

- **Ownership ordering is sound in the production local path:** `fetch_track` validates before download and again before return (`biliscribe/api.py:512-518`); metadata cache writes require stored client-created approvals (`biliscribe/api.py:520-530`). `tests/test_ownership_extraction.py:101-139,188-236,250-274` and Worker ownership tests exercise rejection without body download/export.
- **Cache scope is video/page/resource-aware:** list keys include bvid/aid/cid (`biliscribe/api.py:574-579`); body keys include scope and stable URL (`biliscribe/api.py:693-700`); Worker uses equivalent scoped keys (`site/worker.mjs:457-459,528-532`). The isolation tests at `tests/test_ownership_extraction.py:295-345` and `site/tests/ownership.test.mjs:240-296` are substantive.
- **Empty body is not cached and invalid metadata cache evidence is re-queried:** `biliscribe/api.py:702-747`, `tests/test_ownership_extraction.py:250-292`, `tests/test_subtitle_guard.py:311-399`. F04 remains because the successfully decoded value's schema is not validated.
- **Language-family matching is aligned:** local `_lang_match` and `_pick_tracks` (`biliscribe/service.py:74-94`) match Worker (`site/worker.mjs:352-360`); tests cover `ai-zh`, `zh-CN`, `cmn`, `all`, and mismatch (`tests/test_core.py:83-94`, `tests/test_ownership_extraction.py:150-160`). A non-empty track list with no matching language does not trigger ASR because fallback tests `not all_tracks` (`biliscribe/service.py:157-170`).
- **HTTP transport errors retain their main categories in current tests:** local mapping is at `biliscribe/api.py:238-244,417-446` and is exercised by `tests/test_ownership_extraction.py:125-139,373-393`; Worker mapping is at `site/worker.mjs:85-127` and is exercised by `site/tests/ownership.test.mjs:113-127,319-337`. F07 is the status endpoint exception.

## Recommended handling order

1. Remove full signed URLs from durable metadata cache while retaining the fields needed for source/context/fingerprint validation.
2. Prevent same-language filename collisions and make partial failure results enumerate already-written files.
3. Reject non-list bodies, zero-byte/incomplete Protobuf metadata, and unsupported local output formats as explicit errors.
4. Correct Cloud status classification for explicit auth failures.
5. Decide and test one timestamp rounding contract; add half-millisecond and malformed-timestamp fixtures.

No product fix was implemented in this audit.
