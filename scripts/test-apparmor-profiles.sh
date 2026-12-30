#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

for profile in \
    "$root/meta-beaglev-rt/recipes-core/apparmor/files/bv-applications.apparmor" \
    "$root/meta-beaglev-rt/recipes-core/network/files/bv-network-drops.apparmor"; do
    for libexecdir in /usr/libexec /usr/lib; do
        sed -e "s|@LIBEXECDIR@|$libexecdir|g" -e 's|@BINDIR@|/usr/bin|g' \
            -e 's|@SBINDIR@|/usr/sbin|g' "$profile" > "$work/profile"
        apparmor_parser -Q -K "$work/profile"
    done
    printf 'AppArmor: %s parsed for both libexec layouts\n' "${profile##*/}"
done

for variant in c rust wasmi wamr; do
    wasm_rule=
    case "$variant" in
        wasmi|wamr) wasm_rule="  /usr/share/beaglev-rt-led/rt-led-cycle.wasm r," ;;
    esac
    {
        printf '%s\n' '#include <tunables/global>'
        sed -e "s|@VARIANT@|beaglev-rt-led-unpinned-$variant|g" \
            -e 's|@BINDIR@|/usr/bin|g' -e "s|@WASM_RULE@|$wasm_rule|g" \
            "$root/meta-beaglev-rt/recipes-core/apparmor/files/bv-rt-led-comparison.apparmor"
    } > "$work/profile"
    apparmor_parser -Q -K "$work/profile"
done
printf '%s\n' 'AppArmor: all four RT LED comparison profiles parsed'
