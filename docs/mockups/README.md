# Desktop mockups

[Open the clickable design preview](index.html) in a desktop browser. It uses local assets and opens directly from disk. Switch themes from the rail or from the first-launch header. In the reader, the appearance dialog includes light, dark, and sepia.

## Screen gallery

![LibreListen Home in light mode and Reader in dark mode](previews/desktop-overview.webp)

The images are 1440×900 desktop captures. The cover artwork and book excerpts are fictional, and narration, downloads, cache actions, and API requests are simulated in the preview.

| Screen | Light | Dark |
| --- | --- | --- |
| Home | [Light](previews/home-light.webp) | [Dark](previews/home-dark.webp) |
| Library | [Light](previews/library-light.webp) | [Dark](previews/library-dark.webp) |
| Reader · Read & Listen | [Light](previews/reader-light.webp) | [Dark](previews/reader-dark.webp) |
| Reader · Listen Only | [Light](previews/reader-listen-light.webp) | [Dark](previews/reader-listen-dark.webp) |
| Reader · Focus | [Light](previews/reader-focus-light.webp) | [Dark](previews/reader-focus-dark.webp) |
| Voice Studio | [Light](previews/voices-light.webp) | [Dark](previews/voices-dark.webp) |
| Settings | [Light](previews/settings-light.webp) | [Dark](previews/settings-dark.webp) |
| Settings · Sepia preview | [Light app](previews/settings-sepia-light.webp) | [Dark app](previews/settings-sepia-dark.webp) |
| Paste text | [Light](previews/paste-light.webp) | [Dark](previews/paste-dark.webp) |
| Activity · optional | [Light](previews/activity-light.webp) | [Dark](previews/activity-dark.webp) |
| First launch · Welcome | [Light](previews/onboarding-light.webp) | [Dark](previews/onboarding-dark.webp) |
| First launch · Narrator | [Light](previews/onboarding-voice-light.webp) | [Dark](previews/onboarding-voice-dark.webp) |
| First launch · Import | [Light](previews/onboarding-import-light.webp) | [Dark](previews/onboarding-import-dark.webp) |

## Try the main flows

- **Resume:** Home → Resume reading → play the simulated timeline. Click a passage to start there. Scroll away while the preview is playing and use **Return to narration**. Try Listen Only and Focus.
- **Find a book:** Library → search or filter → Grid/List → open a book's details.
- **Set an appearance:** Settings → Appearance or Reading. Open the reader to see type and highlight changes.
- **Configure a voice:** Voice Studio → Add connection. Enter a sample URL, model, and voice, then simulate the connection test. The preview makes no network request.
- **Start fresh:** First launch → Get started → install the simulated narrator or skip → choose a file or enter the library. File import previews the selected file name. Paste text opens the supplied content in the tab.

The preview was run in Qt WebEngine on Wayland. The checks exercised all routes at 1440×900 and verified no horizontal overflow on the primary routes at 1024×768. They also exercised search, list view, the book detail dialog, first-launch steps, skip-to-content and Space playback, click-to-read, manual scroll suspension, reader modes, and the simulated connection test. The [contrast check](check_contrast.py) examines the preview's semantic color pairings.

## Cover artwork

The four display covers use one contact sheet from the built-in ImageGen tool. The quadrants were saved as [Pines](assets/covers-0.webp), [Harbors](assets/covers-1.webp), [Moss](assets/covers-2.webp), and [Orbit](assets/covers-3.webp). The browser overlays the sample title and author.

<details>
<summary>Image generation prompt</summary>

A square contact sheet with four original full-bleed literary book cover ARTWORKS as an exactly aligned 2 by 2 grid. Each quadrant has art edge-to-edge, with zero gutters, zero borders, perfectly straight centered divisions. Each artwork uses a moody risograph-like gouache and subtle textured paper treatment, highly designed indie literary publisher aesthetic. No text, no letters, no book mockups, no logos. Reserve dark relatively simple negative space in the upper third of each artwork for title overlay. TOP LEFT: blue-green pine forest and its reflection in a broad alpine lake, a pink low sun over layered mountains, dusky deep petrol and faded plum sky. TOP RIGHT: coral cliffs and a small cream lighthouse on a dark island, dusty terracotta and muted indigo. BOTTOM LEFT: foggy sage hills and silhouettes of a small cabin, dark muted forest green and flax. BOTTOM RIGHT: astronomical moon over stark hills, warm tobacco gold and deep brown. This is a desktop reading application design asset, art only.

</details>
