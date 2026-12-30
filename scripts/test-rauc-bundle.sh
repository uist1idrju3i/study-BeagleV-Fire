#!/bin/sh
set -eu
export LC_ALL=C

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
umask 077
mkdir "$work/input"

for name in trusted wrong; do
    openssl req -new -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes \
        -days 1 -subj "/CN=BeagleV-Fire test $name CA" \
        -addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign' \
        -keyout "$work/$name.key" -out "$work/$name.pem" >"$work/openssl.log" 2>&1
done
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes \
    -subj '/CN=BeagleV-Fire test bundle signer' -keyout "$work/signer.key" \
    -out "$work/signer.csr" >"$work/openssl.log" 2>&1
printf '%s\n' 'basicConstraints=critical,CA:FALSE' 'keyUsage=critical,digitalSignature' >"$work/signer.ext"
openssl x509 -req -days 1 -in "$work/signer.csr" -CA "$work/trusted.pem" -CAkey "$work/trusted.key" \
    -CAcreateserial -extfile "$work/signer.ext" -out "$work/signer.pem" >"$work/openssl.log" 2>&1

printf '%s\n' '[update]' 'compatible=beaglev-fire-test' 'version=1' '' '[bundle]' 'format=verity' \
    '' '[image.rootfs]' 'filename=rootfs.img' >"$work/input/manifest.raucm"
dd if=/dev/urandom of="$work/input/rootfs.img" bs=4096 count=4 status=none
rauc --cert="$work/signer.pem" --key="$work/signer.key" bundle --mksquashfs-args='-processors 1' \
    "$work/input" "$work/test.raucb"
rauc --keyring="$work/trusted.pem" info "$work/test.raucb" >"$work/trusted.info"
grep -Fq beaglev-fire-test "$work/trusted.info"
printf 'RAUC: trusted ECDSA CA accepted the signed verity bundle\n'
if rauc --keyring="$work/wrong.pem" info "$work/test.raucb" >"$work/wrong.info" 2>&1; then
    printf 'RAUC: unrelated CA unexpectedly accepted the bundle\n' >&2
    exit 1
fi
grep -Eiq 'verification failed|unable to get local issuer' "$work/wrong.info"
printf 'RAUC: unrelated ECDSA CA rejected the signed verity bundle\n'
