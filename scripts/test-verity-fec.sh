#!/bin/sh
set -eu
export LC_ALL=C

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
data=$work/rootfs
hash=$work/verity
blocks=2048
offset=$((blocks * 4096))
dd if=/dev/urandom of="$data" bs=4096 count="$blocks" status=none
truncate -s 64M "$hash"
set -- --hash=sha256 --data-block-size=4096 --hash-block-size=4096 --data-blocks="$blocks"
veritysetup format "$@" --fec-device="$data" --fec-offset="$offset" --fec-roots=24 \
    "$data" "$hash" >"$work/format"
digest=$(awk '$1 == "Root" && $2 == "hash:" {print $3}' "$work/format")
[ "${#digest}" -eq 64 ]
veritysetup verify "$@" --fec-device="$data" --fec-offset="$offset" --fec-roots=24 "$data" "$hash" "$digest"

dd if=/dev/zero of="$data" bs=4096 count=1 seek=4 conv=notrunc status=none
if veritysetup verify "$@" "$data" "$hash" "$digest" >"$work/no-fec" 2>&1; then
    printf 'dm-verity: corrupted data unexpectedly verified without FEC\n' >&2
    exit 1
fi
veritysetup verify "$@" --fec-device="$data" --fec-offset="$offset" --fec-roots=24 "$data" "$hash" "$digest"
printf 'dm-verity: SHA-256 with separate hash device and 24-root FEC repaired one damaged block\n'

dd if=/dev/zero of="$data" bs=4096 count=1536 conv=notrunc status=none
if veritysetup verify "$@" --fec-device="$data" --fec-offset="$offset" --fec-roots=24 \
    "$data" "$hash" "$digest" >"$work/uncorrectable" 2>&1; then
    printf 'dm-verity: excessive corruption unexpectedly verified\n' >&2
    exit 1
fi
grep -Eiq 'verification failed|uncorrectable' "$work/uncorrectable"
printf 'dm-verity: 24-root FEC rejected uncorrectable corruption\n'
