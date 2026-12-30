#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
network="$root/meta-beaglev-rt/recipes-core/network/files"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

if unshare -rn -- true 2>/dev/null; then
    set -- unshare -rn --
elif sudo -n unshare -n -- true 2>/dev/null; then
    set -- sudo -n unshare -n --
else
    printf '%s\n' 'Firewall: skipped; cannot create an isolated network namespace' >&2
    set --
fi
if [ "$#" -gt 0 ]; then
    "$@" sh -eu -c '
        nft -c -f "$1"
        nft -f "$1"
        nft -f "$1"
        for chain in input forward output; do
            nft list chain inet bv_firewall "$chain" | grep -Fq "policy drop"
        done
        nft list set inet bv_firewall ssh_v4 | grep -Fq "type ipv4_addr"
        nft list set inet bv_firewall ssh_v6 | grep -Fq "type ipv6_addr"
    ' -- "$network/bv-firewall.nft"
    printf '%s\n' 'Firewall: dual-stack rules applied twice in an isolated network namespace'
fi

sshd=${SSHD:-$(command -v sshd)}
ssh-keygen -q -t ecdsa -b 521 -N '' -f "$work/host-key"
for address in 192.0.2.2 2001:db8::2; do
    "$sshd" -T -f "$network/90-bv-hardening.conf" -h "$work/host-key" \
        -C "user=beagle-admin,host=client.example,addr=$address" > "$work/sshd-effective"
    grep -Fxq 'addressfamily any' "$work/sshd-effective"
    grep -Fxq 'ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com,aes256-ctr' "$work/sshd-effective"
    grep -Fxq 'macs hmac-sha2-512-etm@openssh.com' "$work/sshd-effective"
done
printf '%s\n' 'SSH: sshd checked IPv4/IPv6 and effective ciphers and MACs'
