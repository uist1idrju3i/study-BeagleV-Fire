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
