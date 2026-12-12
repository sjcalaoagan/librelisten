# Install LibreListen

Use the package for your operating system and architecture. The desktop packages include Python, Qt, and the CPU narration runtime. You can open books offline after installation. Download a Kokoro model from Voice Studio when you want local narration.

## Linux x86-64

Extract `LibreListen-VERSION-linux-x86_64.tar.gz` and run the installer as your normal user.

```sh
tar -xzf LibreListen-VERSION-linux-x86_64.tar.gz
cd LibreListen
./install.sh
```

Open **LibreListen** from your application menu, or run `~/.local/bin/librelisten`. Installations use `~/.local/opt/librelisten` by default. Set `LIBRELISTEN_PREFIX` to use a different per-user prefix. The installer registers the desktop entry under `$XDG_DATA_HOME/applications` or `~/.local/share/applications`.

Run the installed `uninstall.sh` to remove the application and its launchers.

```sh
~/.local/opt/librelisten/uninstall.sh
```

The Linux package targets glibc 2.34 or newer. Qt still uses your distribution's graphics, X11 or Wayland, and audio libraries. On Debian or Ubuntu, the X11 stack may need `libxcb-cursor0`. On Arch-based systems it is provided by `xcb-util-cursor`. For a diagnostic run, use `QT_QPA_PLATFORM=xcb ~/.local/bin/librelisten --check-installation` from an X11-capable session. [Qt Linux requirements](https://doc.qt.io/qtforpython-6/overviews/qtdoc-linux-requirements.html)

## Windows x64

Run `LibreListen-VERSION-windows-x86_64-setup.exe` and launch **LibreListen** from Start. The installer runs per user and places the application under `%LOCALAPPDATA%\Programs\LibreListen`. A clean machine may need the Microsoft Visual C++ x64 Redistributable for Qt WebEngine. [Microsoft Visual C++ runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) · [Qt WebEngine deployment requirements](https://doc.qt.io/qt-6/qtwebengine-deploying.html)

To remove LibreListen, open **Settings → Apps → Installed apps**, choose **LibreListen → Uninstall**, or run `Uninstall LibreListen.exe` in the installation folder. The installer build is unsigned. See the release checksum before running a downloaded file.

## Upgrades and user files

LibreListen checks GitHub for a newer stable release when it starts and up to once per day while it is open. When an update is available, the notification links to the release page. Use **Settings → About** to check manually, reopen an available release, or turn off automatic checks.

For a private repository, use **Use GitHub token…** in **Settings → About**. Choose a fine-grained token limited to this repository with **Contents: Read**. LibreListen keeps tokens entered in the app for the session. It can also read the `LIBRELISTEN_GITHUB_TOKEN` environment variable at launch. [GitHub token setup](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)

Close LibreListen and run the installer again to upgrade. Both uninstallers preserve the library database, preferences, downloaded models, and audio cache. Back up your library before moving it to another computer. Open **Settings → Storage** for the active audio cache path. The default data location is `~/.local/share/LibreListen/LibreListen` on Linux and `%LOCALAPPDATA%\LibreListen\LibreListen` on Windows. Custom data directories and source books remain in their chosen locations.

See the [README](../README.md) for reading, narration, accessibility shortcuts, and speech endpoint setup.
