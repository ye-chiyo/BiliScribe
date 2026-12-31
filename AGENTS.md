# BiliScribe Agent Context

## Agent skills

### Issue tracker

Issues are tracked as local Markdown files under `.scratch/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Use the default labels `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

This repository uses a single-context domain document and ADRs at the repository root. See `docs/agents/domain.md`.

### Design system

Local Web UI layout, tokens, dark/light theming, motion physics, and component rules are defined in `DESIGN.md` at the repository root. Read `DESIGN.md` before changing files under `biliscribe/web/static/`.

## Engineering rules

- The product extracts existing Bilibili CC/AI subtitle tracks and includes local ASR as a supported capability with optional dependencies, plus a stdio MCP interface.
- Local Web and CLI extraction prefer existing subtitle tracks. Automatic ASR fallback requires ASR to be enabled and a successful subtitle lookup confirming no tracks; CLI force mode explicitly skips subtitle lookup. Network, login, rate-limit, parsing, and ownership-validation errors must remain errors rather than trigger automatic ASR fallback. A language-filter mismatch alone is not subtitle absence.
- Preserve entry-point-specific ASR settings: local Web enables fallback by default, while CLI extraction and MCP transcription require explicit opt-in. Keep ASR dependencies lazily loaded so subtitle-only use remains available.
- The cloud Worker extracts existing subtitles only. MCP `extract_subtitles` also extracts existing tracks only; `transcribe_local_audio` handles allowed local audio files separately. When changing MCP tools, audio access policy, or setup, read `docs/mcp-local-ai.md`.
- Label ASR output as machine transcription and preserve its source, model, device, and timestamp provenance. Keep temporary audio cleanup and audio size/duration limits intact.
- Keep Bilibili requests mocked in tests. Never place real credentials or cookies in fixtures, logs, or benchmark output.
- Preserve subtitle ownership validation before caching or exporting a track.
- Keep local and cloud language matching, timestamp rendering, filename sanitization, and ownership rules behaviorally aligned for shared subtitle-extraction behavior; local ASR and MCP capabilities do not imply cloud feature parity.
- Prefer the existing Python/httpx/FastAPI and native Worker stack unless a measured requirement proves it insufficient.

