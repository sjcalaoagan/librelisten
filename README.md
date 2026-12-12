# LibreListen

**Your books. Your voices. Your pace.**

LibreListen is a local-first desktop app for reading EPUB, TXT, Markdown, and pasted text. Kokoro provides optional English narration on the CPU.

## Run on Linux

With Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, run:

```sh
uv run --locked --python 3.12 --extra narration librelisten
```

For reading without the narration dependencies, omit `--extra narration`. In **Voice Studio**, select a Kokoro model and choose **Download model**. You can also use **Use local model files** with a folder containing `kokoro-v1.0.int8.onnx` and `voices-v1.0.bin` from the matching release. Both models run offline on the CPU.

- **Fast** is the default. Its 115 MiB bundle supports sentence highlighting. [Kokoro ONNX v1.0 assets](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0)
- **Timed** uses a 136 MiB bundle and adds word highlighting in **Aa → Highlight**. The reader uses sentence highlighting whenever it cannot match the model's timing to the book text. The timed model generated more slowly than real time on the reference CPU. Use the player menu to download a chapter or book in advance. [Kokoro ONNX v1.1 assets](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1)

- Choose **Paste text** from Home or Library, or press **Ctrl+Shift+V**. Add an optional title, paste the text, and select **Open in reader**. LibreListen saves the text on this device.
- Choose **Settings → Appearance → Reading paper → Sepia** or open **Aa** in the reader. The preview and active reading page update immediately. The app theme and reader paper are independent.
- Click a passage or use **Play** to start listening. With the page focused, **Space** toggles playback, **Left/Right** seek by ten seconds, and **Alt+Left/Right** move by sentence. The seek slider covers the audio available around the current sentence. Scroll to suspend following, then choose **Return to narration** to rejoin. Linux media controls are available through MPRIS.

### Find and organize books

- In the reader, choose **Find** or press **Ctrl+F** to search across chapters. Select a result to jump to the matching passage.
- In **Library**, use **New collection** to create an empty collection, then assign books from **Book details**.
- To delete a book, open its **⋯** menu in the grid or list and choose **Delete book…**. Confirm to remove its library copy, bookmarks, progress, and cached narration. Imported files stay at their original locations. Deleting a pasted book removes its saved text from LibreListen.

TXT and Markdown support UTF-8 and UTF-16 with a byte order mark.

LibreListen stores its database, model, and audio cache in the platform's application directories. Pass `--data-dir PATH` to use a separate local library and cache. Use **Settings → Storage → Move audio cache…** to move generated audio and offline downloads to another folder. The original source files stay in place.

## Development status

The native development build has the local library, reader, Kokoro CPU playback, cached seeking, and sentence and optional word highlighting. Custom speech endpoints, expanded EPUB fidelity, and desktop installers remain scheduled in the [MVP roadmap](docs/roadmap.md).

Run the parser and library checks with:

```sh
uv run --locked --python 3.12 python -m unittest discover -s tests -v
```

In a graphical session, run the native reader smoke test. Supply the Fast model directory to exercise real, muted Kokoro playback. Add `--timed-model /path/to/timed-bundle` to verify native word cues and sentence fallback.

```sh
uv run --locked --python 3.12 --extra narration python tests/qt_smoke.py --model /path/to/kokoro-bundle
```

## Design and architecture

| Deliverable | Open |
| --- | --- |
| Product requirements and first-launch flow | [Product requirements](docs/product-requirements.md) |
| Technology evaluation and measured CPU feasibility | [Technical feasibility](docs/technical-feasibility.md) |
| Document, playback, provider, and storage contracts | [Architecture](docs/architecture.md) |
| Material 3 Expressive colors, typography, and components | [Design system](docs/design-system.md) |
| Implementation and acceptance criteria | [MVP roadmap](docs/roadmap.md) |
| Browser preview with light and dark desktop screens | [Interactive prototype](docs/mockups/index.html) · [Screen gallery](docs/mockups/README.md) |

LibreListen is available under the GNU General Public License, version 3 or later. [License](LICENSE)
