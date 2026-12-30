#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
test "$#" -eq 1
dest=$1
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

version=1.15.2
archive=$work/rauc.tar.xz
curl --fail --silent --show-error --location --retry 3 \
    "https://github.com/rauc/rauc/releases/download/v$version/rauc-$version.tar.xz" -o "$archive"
printf '%s  %s\n' 127a24cde208c65b837ae978c695a00730f1094ee8b6c7d48cf58ef846eae340 "$archive" \
    | sha256sum --check
tar -xJf "$archive" -C "$work"
source=$work/rauc-$version
patch --batch --forward -d "$source" -p1 \
    < "$root/meta-beaglev-rt/recipes-core/rauc/files/0001-signature-use-sha512-for-mldsa.patch"
meson setup "$work/build" "$source" -Dservice=false -Dnetwork=false -Dstreaming=false -Dpkcs11_engine=false -Dtests=false
meson compile -C "$work/build" rauc:executable
install -D -m 0755 "$work/build/rauc" "$dest"
