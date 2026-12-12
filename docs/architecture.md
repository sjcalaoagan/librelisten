# Architecture specification

**Status:** Approved architecture with a native development build  
**Runtime:** Python services, Qt Quick shell, local WebEngine reader, and Qt Multimedia

## Application boundaries

```mermaid
flowchart LR
    QML["Qt Quick shell and view models"] --> App["Application services"]
    QML --> Media["Qt Multimedia on UI thread"]
    App --> Library["Import and library"]
    App --> Queue["Generation queue"]
    App --> DB[("SQLite")]
    App --> Sync["Playback and alignment"]
    Library --> Content["Normalized book and safe local assets"]
    Content --> DOM["WebEngine chapter"]
    DOM <-->|Stable anchors and scroll events| QML
    Media --> Sync
    Sync --> QML
    Queue --> Provider["Kokoro or speech API adapter"]
    Queue <--> Cache[("Audio and timing cache")]
    Cache --> Media
```

| Area | Responsibility |
| --- | --- |
| `main.py`, `ui/` | Initialize Qt and WebEngine, load QML, adapt application state to Qt properties and list models, manage navigation, dialogs, focus, and accessibility. |
| `parsers/`, `core/document.py` | Import source formats, normalize structure, inventory local assets, derive anchors, and build versioned chapter markup. |
| `core/playback.py`, `core/alignment.py` | Own playback intent, map media time to source spans, apply seek or rate changes, and publish state. Qt media objects stay on their owning thread. |
| `core/generation_queue.py`, `core/cache.py` | Schedule bounded audio jobs, verify and publish cache entries, maintain free space and pins, and recover after an interruption. |
| `providers/` | Convert synthesis requests to audio and timing results. Own model, network, backend, and transport details. |
| `services/`, `database/` | Store library metadata and progress, manage model manifests and installation, enforce remote consent, and use a credential vault. |

## Import and rendering

1. Inspect format and size before expanding the source. For paste, treat the clipboard as plain text and apply the same chapter and sentence model. The development build commits normalized chapters, metadata, and selected image bytes in one SQLite transaction. The original document stays in place.
2. EPUB uses spine order and navigation. Rebuild trusted markup from supported elements and app-owned image references. Bounded ZIP reads, restricted XML, and a path resolver prevent archive entries from reaching outside the book. Ignore publisher scripting and tracking resources. Report omitted formats, unavailable images, and fidelity limits.
3. TXT has paragraphs and a single chapter unless a recognized structure is added later. Markdown preserves structural markup with raw HTML disabled. Handle links through the trusted reader UI with an external-open confirmation.
4. Use an off-the-record WebEngine profile, dedicated `librelisten://` scheme, and exact request allowlist. Keep app-owned scripts and sanitized chapter content in separate responsibilities. Block external requests, arbitrary local paths, popups, and downloads. Set a restrictive CSP. Register the narrow bridge in QML through QtWebChannel and attach it to the chapter view. It accepts validated anchor IDs and manual scroll signals. It owns no file, network, or provider operations.
5. The chapter model contains an ordered spine and an anchor map. Render stored chapters on demand. Use one WebEngine view per reader session. The renderer reports a chapter-ready epoch before applying highlights and scroll commands. Reject callbacks from stale epochs.

## Stable locations and synchronization

A span has `{document_revision, spine_item_id, block_id, start_codepoint, end_codepoint}`. A document revision is derived from source content and a parser/normalization schema version. Block IDs use deterministic source-order or source anchors. Store offsets in Unicode code points. Generate sentence/word spans server side or convert explicitly when using DOM APIs that count UTF-16 units. Store a many-to-many source map for normalized narration text, including whitespace, punctuation, abbreviation, numeric expansion, and inline markup changes. An uncertain map falls back to its containing sentence. The development build computes text progress from the saved sentence index across the normalized book, independently of playback rate. Track completion separately. Preserve both last reading position and audio resume position.

A narration segment usually holds one sentence for the MVP. Split oversize sentences into ordered fragments below the provider's input limit, preserving the parent sentence ID and source ranges. Attach timing provenance (`native`, `forced`, `sentence`) and model revision to cached cues. Validate monotonic starts, end bounds within decoded audio, usable word-to-source mappings, and coverage before accepting word cues. For word lookup use the media clock within the current segment, with elapsed media offsets spanning preceding segments as available. Rate changes adjust the media clock. They do not modify stored cues.

Preference order is validated native word timing, validated forced alignment, then sentence-level segments or provider sentence cues. One-to-many verbalizations highlight the original source span. Both quality labels and visible controls follow the best valid timing for the current segment. If a user seeks into uncached material, seek by the nearest known sentence, prioritize that segment, and retain the user's play/pause intent. A precise time seek is offered across a continuous known timeline. Chapter and book progress stay available as text-based estimates until the complete audio timeline is known.

## Provider contract

```text
initialize(config, device) -> capabilities
availability() -> status and recovery details
list_voices(language?) -> voice records or a manually configured identifier
supported_languages() -> known, declared, or unknown language coverage
synthesize(request, cancellation) -> audio metadata, optional cues, timing provenance
close() -> release model, client, worker, and temporary files
```

A request includes segment ID, normalized text and language, provider-qualified voice, model/revision, format, and supported synthesis parameters. Capabilities expose devices, supported audio formats, whether voices are enumerated or manually configured, expressive parameters, language coverage, cancellation behavior, and native timing precision. Synthesis returns source sample rate, decoded length, and a committed or disposable audio handle. Normalize errors into actionable types including missing dependency, unavailable device, invalid voice, quota, timeout, cancellation, incompatible audio, and cache/storage failures.

Kokoro owns its ONNX session and voice manifests. It disables ONNX Runtime telemetry before opening the CPU session. The API adapter uses `POST /audio/speech` relative to the configured versioned base and verifies the configured model and voice by decoding the result of a fixed-text test. Voice and model IDs are entered manually. It accepts mono 16-bit WAV or 24 kHz raw PCM and splits oversize passages into bounded requests. Captions use sentence timing for remote speech.

API keys stay in session memory or in the desktop Secret Service through `secret-tool`. SQLite stores the profile and random vault reference. The adapter requires HTTPS for authenticated non-loopback endpoints, and HTTP to a literal private address requires explicit opt-in and an unauthenticated profile. It rejects redirects and embedded URL credentials. Network I/O runs on the narration worker with socket timeouts, response size limits, content checks, and cancellation checks. The worker checks a session grant keyed to book revision and profile identity before sending each chunk. Revocation blocks further dispatch for that book and profile. Cached audio remains accessible locally.

## Playback, queue, cache

- **Playback states:** Ready → Generating → Playing when the first segment is ready. If the queue drains, present Buffering and retain intent. Pause stops automatic restart. Fatal or persistent recoverable failures show Error with retry. Seek or chapter change begins a new generation epoch.
- **Workers:** Use an off-GUI worker per active local model with bounded concurrency and an async or worker-thread HTTP client. Queue foreground preview and playing segment work ahead of offline downloads. Tag all results with a generation ID. Abort requests where supported. Discard stale deliveries and allow valid finished caches to be reused. Native CPU kernels may finish the current inference call after cancellation. Disable their UI delivery immediately.
- **Buffer:** Target 45 seconds by default, adjustable 15–120 seconds. Bound pending text and HTTP memory. Measure time-to-first segment, real-time factor, peak RSS, and audible gaps. Prototype QMediaPlayer source changes first. If gaps exceed acceptance targets, queue decoded PCM by sample and use a single `QAudioSink` stream. If that path needs independent speed control, evaluate an optional time-stretch backend before replacing the media adapter.
- **Cache key:** Hash content revision and normalized text, span identity, provider config identity, model revision, voice, language, synthesis parameters, audio encoding, and alignment schema. Keep secrets and playback-only controls out of the key. Write audio and timing to a temporary sibling and publish after validation in one cache directory rename, then index it in SQLite. At startup prune abandoned staging files and reconcile published entries with the index.
- **Cache controls:** Track byte size, last use, pins, and open handles. Evict least recently used unpinned/unleased entries within limits. Moving the cache uses copy, verification, and a transactional active-path switch. Reading and queue operations pause or continue against the old location until the switch commits. Removing a book clears applicable local records and cache references without deleting original source files. A pinned remote download can play offline from its cached assets.

## Data ownership and failure recovery

SQLite stores books, chapters, collections, bookmarks, positions, and preferences. Speech profiles and the active selection are committed together as preferences. Consent and session keys live in memory. The SQLite library has a single writer and the app keeps a lock for each data directory. Cache metadata identifies the book revision so deletion can clean up speech generated by previously edited or removed profiles.

Checkpoint on pause, chapter/location changes, periodic playback, and ordered shutdown. Save anchor and segment offset together. When a revision changes, relocate via source ID or nearby context when unambiguous. Otherwise restore the matching chapter start and explain the change. On desktop crash, reconcile staged imports, model and cache files, and SQLite references; keep the last committed position. Logs carry error classes and opaque IDs so users can report issues without including document text.
