#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
network="$root/meta-beaglev-rt/recipes-core/network/files"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

sudo -n unshare --net -- nft -c -f "$network/bv-firewall.nft"
printf '%s\n' 'Firewall: nft checked bv-firewall.nft in an isolated network namespace'

sshd=${SSHD:-$(command -v sshd)}
ssh-keygen -q -t ecdsa -b 521 -N '' -f "$work/host-key"
for address in 192.0.2.2 2001:db8::2; do
    "$sshd" -T -f "$network/90-bv-hardening.conf" -h "$work/host-key" \
        -C "user=beagle-admin,host=client.example,addr=$address" > "$work/sshd-effective"
    grep -Fxq 'addressfamily any' "$work/sshd-effective"
done
printf '%s\n' 'SSH: sshd checked 90-bv-hardening.conf for IPv4 and IPv6'
