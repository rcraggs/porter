# music-samples Copilot instructions

## Project
- Personal music-sample library for ingesting, browsing, tagging, playing and grouping recordings into songs.
- Repo root: `/Users/rc340/git/2026/linkus/music-samples`.
- Backend: Python 3.14, FastAPI, SQLAlchemy, SQLite, Alembic.
- Frontend: React/Vite, Mantine, PWA/IndexedDB offline cache.
- Application code belongs in Git. Database, audio library, runtime config, caches and virtual environments do not.

## Working rules
- Treat current repository files and command output as authoritative. Never reconstruct from an older copy when a current file is available.
- Before editing, inspect every current file directly involved. Preserve unrelated behaviour.
- For code changes, prefer complete replacement files when requested and verify requested behaviour is present before delivery.
- When referencing code, always name the file.
- For terminal commands, always state the directory to run them from.
- Download filenames must exactly match filenames used in copy commands.
- Do not provide installer scripts for project changes. Provide direct commands.
- Troubleshoot incrementally: a few diagnostic commands, interpret output, then continue. Do not guess.
- Run focused tests first, then the full suite. Do not claim success without verification.
- Never use bold in email/report/document-ready prose unless explicitly requested.

## Data and migrations
- Audio/database data must remain outside Git.
- Preserve existing user data during migrations. Abort rather than guess when migration input is ambiguous.
- Never edit historical Alembic revisions to change deployed schema; add a new revision from the current head.
- Back up the production SQLite database before destructive migrations.
- Stored `Sample.time_signature` is manual/inherited metadata. Do not infer time signatures automatically.
- BPM analysis stores `duration_seconds`, `bpm`, `beat_confidence`, and `analysis_error`.

## BPM worker
- Beat This! must not run in the main Python 3.14 backend environment.
- Worker project lives at `tools/bpm-worker/` in the same Git repository.
- Worker uses its own Python 3.12 `.venv`, created by `uv sync --locked`; never commit `.venv`.
- Commit `tools/bpm-worker/worker.py`, `pyproject.toml`, `.python-version`, and `uv.lock`.
- `backend/app/analyse.py` is a lightweight adapter that calls `tools/bpm-worker/.venv/bin/python tools/bpm-worker/worker.py` once per ingest batch and consumes JSON.
- Worker/process/protocol failure must fail analysis clearly; per-audio analysis failure may be represented by that file's `analysis_error`.
- Do not add Beat This!, PyTorch, TorchAudio or SoundFile back to the main backend unless another backend feature independently needs them.
- The worker must not infer or overwrite time signatures.

## BPM matching
- BPM estimates may represent 1x, 1/2x or 1/3x the perceived tempo.
- For membership and creative suggestions, compare BPM using ratios `1`, `2`, `3`, `1/2`, `1/3` and use the closest interpretation.
- Apply existing exact/close/near/loose thresholds to that closest BPM difference.
- Do not rewrite the stored analysed BPM merely to normalize its metrical interpretation.
- BPM alone must not establish song membership.

## Song membership vs creative suggestions
- Keep these as separate concepts, algorithms, API/UI flows and feedback.
- Membership asks: "Does this sample already belong to this song?"
- Creative suggestions ask: "Could this sample be useful in this song?"

### Membership
- Candidate population: Inbox and Unassigned samples only.
- Same matcher powers song -> possible samples and sample -> possible songs.
- Name evidence is required for eligibility; session/day/BPM/time signature only rank an eligible name match.
- Name matching: strip configured terms/patterns; ignore words shorter than configured `minimum_word_length` (default 3); compare candidate title and filename against song title plus title and filename of every existing song sample; use the maximum meaningful word overlap.
- Rejected sample/song pairs are persisted and must not be suggested again.
- Song UI: show `N other possible matches` only when results exist; expandable cards allow play, accept (+), reject (x).
- Sample drawer uses the same matcher to rank possible songs.

### Creative suggestions
- Open explicitly from `Find suggested samples`; do not conflate with membership.
- Default eligibility requires compatible time signature: equal known values pass; unknown/missing on either side also passes; different known values fail. User can disable this filter.
- Time signature is a filter only, not a score.
- Score with BPM compatibility, purpose, quality, mood, shared tags and unassigned/pinned bonuses as configured.
- Do not use filename similarity, recording session or recording day as creative-scoring evidence.
- No persistent reject action is required for creative suggestions unless intentionally designed later.

## Song/sample rhythm metadata
- Songs and samples both retain editable BPM and time signature.
- A sample may explicitly inherit BPM or time signature from its song.
- Inheritance is a one-time copy, not a permanent live link.
- Missing song values must never erase sample values.
- Inheriting/overwriting BPM clears stale BPM analysis confidence where applicable.
- Song page supports bulk application of song BPM/time signature to all member samples with confirmation.
- Sample drawer supports independent per-field inheritance buttons beside BPM/time-signature controls.

## Playback
- Desired direction: one application-wide audio transport rather than independent card and WaveSurfer players.
- Playback should always honor the effective preview range: `preview_start ?? 0` to `preview_end ?? duration`.
- A sample without explicit preview markers plays its full effective range.
- WaveSurfer should primarily visualize/edit waveform and preview range and reflect/control the shared transport rather than create competing playback state.
- Opening a drawer for a currently playing sample should show the same current playback position without restarting it.
- Preserve `audio_version` cache-busting and offline/PWA audio behaviour.

## Offline/PWA
- Offline mode is read-only: browse cached samples/songs and play eligible cached audio; no editing.
- Cache audio for Inbox/Unassigned samples and samples in Current/no-status songs.
- Exclude Redundant samples and samples in Finished, Recorded or Abandoned songs.
- Production/PWA changes must be checked for stale frontend/service-worker caching before diagnosing source code.

## UI conventions
- Preserve existing Mantine visual language and current functionality.
- `Song.status` is lifecycle status: `Current`, `Finished`, `Recorded`, `Abandoned`, or unset.
- Do not reintroduce the old Song Status tag category or provisional/confirmed reconciliation state.
- Song card shows BPM and known time signature together with a Tabler metronome icon.
- Bulk song metadata inheritance uses a compact metronome/down-arrow action near the song edit control.
- Per-sample inheritance uses the established arrow-badge icon convention beside each field.

## Reconciliation
- Reconciliation/AI-song-reconciliation has been removed. Do not reintroduce its models, jobs, configuration, confidence fields or provisional/confirmed song semantics.

## Testing expectations
- Add regression tests for bug fixes and important behaviour changes.
- Backend: run focused `pytest` target(s), then `pytest -q`.
- Frontend: run relevant Vitest target(s), then `npm test -- --run` and build when frontend/build behaviour changes.
- Test BPM worker independently on both architectures with known MP3/AAC recordings before relying on ingest.
- Never weaken tests merely to make an implementation pass; update tests only when the agreed behaviour changed.
