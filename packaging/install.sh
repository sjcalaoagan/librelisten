#!/bin/sh
set -eu

fail() { printf 'LibreListen: %s\n' "$*" >&2; exit 1; }
bundle=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
[ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || fail "This installer requires x86-64 Linux."
[ -x "$bundle/payload/librelisten" ] || fail "Extract the full installer archive before running install.sh."

prefix=${LIBRELISTEN_PREFIX:-"$HOME/.local"}
apps=${XDG_DATA_HOME:-"$HOME/.local/share"}/applications
mkdir -p -- "$prefix/opt" "$prefix/bin" "$apps"
parent=$(CDPATH='' cd -- "$prefix/opt" && pwd -P)
root=$parent/librelisten
bin=$(CDPATH='' cd -- "$prefix/bin" && pwd -P)/librelisten
desktop=$(CDPATH='' cd -- "$apps" && pwd -P)/io.github.librelisten.LibreListen.desktop
entry="X-LibreListen-Install=$root"
case "$root$bin$desktop" in *'
'*) fail "Installation paths cannot contain newlines.";; esac

if [ -e "$root" ] || [ -L "$root" ]; then
    [ ! -L "$root" ] && [ -f "$root/.librelisten-install" ] || fail "The app directory is already in use: $root"
fi
if [ -e "$bin" ] || [ -L "$bin" ]; then
    [ -L "$bin" ] && [ "$(readlink -- "$bin")" = "$root/librelisten" ] || fail "The launcher path is already in use: $bin"
fi
if [ -e "$desktop" ] || [ -L "$desktop" ]; then
    [ ! -L "$desktop" ] && grep -Fqx -- "$entry" "$desktop" || fail "The desktop entry path is already in use: $desktop"
fi

work=$(mktemp -d -- "$parent/.librelisten.XXXXXX")
cleanup() {
    if [ -d "$work/previous" ] && [ ! -e "$root" ]; then mv -- "$work/previous" "$root"; fi
    rm -rf -- "$work"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir -- "$work/payload"
cp -a -- "$bundle/payload/." "$work/payload/"
printf '%s\n' "$bin" "$desktop" > "$work/payload/.librelisten-install"
qt_exec=$(printf '%s' "$root/librelisten" | sed 's/[%]/%%/g; s/[\\"$`]/\\\\&/g')
desktop_icon=$(printf '%s' "$root/app/librelisten/ui/logo.png" | sed 's/\\/\\\\/g')
cat > "$work/desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=LibreListen
Comment=Read and listen to books
Exec="$qt_exec"
Icon=$desktop_icon
Categories=Office;Literature;
Terminal=false
$entry
EOF
if [ -d "$root" ]; then mv -- "$root" "$work/previous"; fi
mv -- "$work/payload" "$root"
if [ ! -L "$bin" ]; then ln -s -- "$root/librelisten" "$bin"; fi
install -m 644 -- "$work/desktop" "$desktop"
printf 'Installed LibreListen. Start it from the application menu or run:\n  %s\nUninstaller:\n  %s\n' "$bin" "$root/uninstall.sh"
