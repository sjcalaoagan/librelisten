# Contributing to LibreListen

Use Python 3.12 and uv from the repository root. The optional narration extra supplies the Kokoro adapter. The app downloads the model and voices separately through Voice Studio. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uv sync --locked --python 3.12 --extra narration
uv run --locked --no-sync librelisten --data-dir build/dev-library
```

## Checks

```sh
uv run --locked --no-sync python -m unittest discover -s tests -v
uv run --locked --no-sync python docs/mockups/check_contrast.py
uv run --locked --no-sync python tests/qt_smoke.py --speech-api --updates
uv build --wheel
```

Run the Qt smoke test in a graphical session. On Linux, run it with `QT_QPA_PLATFORM=wayland` and again with `QT_QPA_PLATFORM=xcb`. On Windows, let Qt select the native platform. Add `--model PATH` and `--timed-model PATH` to use local bundles for muted narration checks. The speech API checks bind loopback servers. The TLS unit test uses OpenSSL if it is available.

For interface changes, include the exact window size, platform, and theme in your report. Check keyboard focus, standard and high contrast, and reduced motion. Use public or synthetic fixture text. For narration and performance regressions, include the model variant, playback rate, and whether the audio was already cached.

## Build installers

The build script uses the pinned portable CPython runtime, the locked dependency wheels, and a wheel built from the checkout. The Windows package needs the NSIS compiler on the build machine. Set `MAKENSIS` to its executable path when it is outside `PATH`. [NSIS documentation](https://nsis.sourceforge.io/Docs/)

```sh
uv run --no-project --python 3.12.14 python packaging/build.py linux
uv run --no-project --python 3.12.14 python packaging/build.py windows
uv build --sdist
```

Installers and SHA-256 files are written under `dist/`. The **LibreListen installers** GitHub Actions workflow builds and checks packages on Ubuntu and Windows and saves them as workflow artifacts. Include the matching source distribution and dependency notices when distributing a binary. The builder leaves the native libraries and their bundled licenses in the payload.

For an update notification, bump the version in `pyproject.toml`, build the installers, and publish a stable GitHub Release with the matching `vMAJOR.MINOR.PATCH` tag. Attach the platform installers and their checksums to the release. The desktop checker reads published releases through GitHub’s latest-release endpoint. [GitHub Releases API](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)

Use a fresh account or disposable VM for installer verification. Install, run `--check-installation`, open a book with the network disconnected, upgrade over the installation, and uninstall. Verify that the library, settings, models, and audio cache are still present. Use a real Windows session with NVDA and a Linux session with Orca for screen-reader release testing. [Installation guide](docs/installation.md)
