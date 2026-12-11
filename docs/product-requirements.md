# Product requirements

**Status:** Approved design baseline  
**Audience:** Design, engineering, and release contributors

## Purpose

LibreListen lets readers open a book, switch between reading and listening, and continue from the same passage. People can use a local narrator without creating an account, or choose a self-hosted or cloud speech API with clear control over which text leaves the device.

- **Primary users:** readers who alternate between reading and listening, including people who need larger type, clearer controls, or less visual motion.
- **Secondary users:** privacy-conscious readers and people who already run a speech server.
- **Primary platform:** Linux desktop. Validate Niri Wayland on the target setup and X11 on a separate session. Windows is a secondary packaging and compatibility target. Assess macOS separately.
- **Success journey:** import a supported file, open it, start a local voice, pause or switch modes, restart, and continue at the saved reading or listening position.

## MVP user journeys

| Journey | Requirements |
| --- | --- |
| **Start** | Open without sign-in. Import and read before installing a narrator. Show the size and source of optional model files before downloading. Support skip, cancel, retry, and an empty library with separate import and paste actions. |
| **Return** | Home shows the last reading location, recently opened books, book progress, import, and the current narrator. A first launch without books shows an import action. |
| **Organize** | Import EPUB, TXT, Markdown, or pasted plain text with an optional title. Search title and author. Switch between cover grid and list. Sort by title, author, date added, last opened, or progress. Filter by format, progress, or collection. Create and filter collections, edit metadata, open book details and chapters, and confirm deletion from the book’s Library menu. Delete the library copy and associated reading data while keeping the original file. State when deletion removes the only app copy of pasted text. |
| **Read** | Open reflowable reading content with chapter navigation, text search across chapters, bookmarks, and saved position. Preserve headings, paragraphs, lists, quotes, tables where supported, inline emphasis, local illustrations, cover and author/title metadata, and TOC. Report unsupported or missing content at import. Provide Read & Listen, Listen Only, and Focus modes. |
| **Customize** | Offer light, dark, and sepia reading palettes, a reduced-motion option, visible focus, high contrast, and configurable font family, size, weight, line height, spacing, and measure. Offer a wider-spaced sans preset and accept installed fonts. |
| **Listen** | Play, pause, sentence and chapter navigation, ±10-second skip, playback speed, volume, chapter and book progress, and a sleep timer. Distinguish Ready, Generating, Buffering, Playing, Paused, and Error. Expose retry without losing place. Keep generation off the GUI thread. |
| **Follow along** | Click a sentence to begin there. Highlight sentence or paragraph, or turn highlight off. Offer word and combined highlighting for timing-capable voices only. Use a structural underline or edge alongside the chosen color. Suspend automatic following after manual movement and offer **Return to narration**. |
| **Choose a voice** | Install and remove Kokoro‑82M, select a voice, preview a fixed sample, and set a default. Summarize local or remote execution and disclose hardware requirements. Add an OpenAI-compatible endpoint with URL, model, key, voice, timeout, and audio format. Test with an explicit, fixed sample request. |
| **Listen offline** | Cache audio and timing together. Configure cache path, limit, and generation buffer. Clear unused audio. Use pinned chapters or books for intentional offline downloads. Show download progress and size. |
| **Manage preferences** | Group Appearance, Reading, Playback, AI and narration, Hardware acceleration, Storage and caching, Accessibility, Advanced, and About. Prefer the OS key store for credentials. Remember reading preferences locally. |

Proposed sequencing puts the Kokoro CPU and sentence-sync loop first, then brings the remaining MVP journeys into the release candidate. Word-level alignment for providers without verified timestamps, optional personal activity goals and analytics, additional engines, and additional document formats can follow release. Activity has a review mockup. Enable the production destination when there is a local opt-in history feature behind it.

## First-launch flow

1. **Welcome.** Explain supported formats, offline reading, and optional narration. **Get started** advances. **Exit setup** opens the empty Home screen. The user can reopen setup from Settings.
2. **Choose a narrator.** Offer Kokoro on CPU with a one-time download. Display measured size, edition, and source. **Install Kokoro** opens a confirmation. Download progress is announced and can be cancelled or retried. **Set up later** advances with the reader available. API setup is available in Voice Studio.
3. **Bring your first book.** Offer a native file picker, **Paste text**, and **Open library**. Cancelling the picker returns to this step. On a valid import, focus the title and offer **Open reader**. On failure, show the offending file and a recoverable explanation.
4. **Later sessions** start at Home. Resume prefers the most recent valid anchor. Restore the selected narrator if it is still available. If it was removed, present the replacement choice before generating audio.

## Content and privacy

Imported files, progress, settings, and playback history are local. Model downloads and optional speech API calls are visible and user initiated. Before a remote provider receives document text, show the destination host and ask for consent for that book and endpoint. Remember or revoke the choice. The connection test uses a fixed sample, including when called from an open book. API keys go in the OS key store or remain in memory for the session. Logs omit credentials and document text.

## Release exclusions and supported edges

- Initial reading support is DRM-free, reflowable EPUB, TXT, and Markdown with UTF-8 or BOM-marked UTF-16 encoding. Preserve common structures and give actionable errors for encrypted, damaged, or unsupported content. Fixed-layout EPUB warrants a readable notice and a separate fidelity pass before claiming support.
- The defaults should work with the target CPU. GPU devices appear only after a local capability and synthesis test. A remote server is an optional path for users who want other hardware or engines.
- PDF, DOCX, HTML import, MOBI, web articles, OPDS, export, sync, cloning, and summaries remain on the longer-term roadmap.
- English is the initial narration test corpus. Add other local languages as their phonemization and voice packs pass verification. Documents retain their original language metadata.
