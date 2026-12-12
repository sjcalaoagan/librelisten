#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
stamp="$root/.librelisten-install"
if [ "${root##*/}" != librelisten ] || [ ! -f "$stamp" ]; then
    printf 'Run uninstall.sh from an installed LibreListen directory.\n' >&2
    exit 1
fi
IFS= read -r bin < "$stamp"
desktop=$(sed -n '2p' "$stamp")
if [ -L "$bin" ] && [ "$(readlink -- "$bin")" = "$root/librelisten" ]; then rm -- "$bin"; fi
if [ ! -L "$desktop" ] && [ -f "$desktop" ] && grep -Fqx -- "X-LibreListen-Install=$root" "$desktop"; then
    rm -- "$desktop"
fi
rm -rf -- "$root"
printf 'LibreListen was uninstalled. Your library, settings, models, and audio cache are still available.\n'
