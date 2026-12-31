SUMMARY = "BeagleV-Fire A/B update bundle"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit bundle

DEPENDS += "openssl-native"

RAUC_BUNDLE_COMPATIBLE = "${BV_RAUC_COMPATIBLE}"
RAUC_BUNDLE_FORMAT = "verity"
# The product kernel enables only LZ4 for SquashFS, including the filesystem RAUC mounts for bundles.
BUNDLE_ARGS += ' --mksquashfs-args="-comp lz4" '
RAUC_BUNDLE_SLOTS = "rootfs verity boot"

RAUC_SLOT_rootfs = "${BV_RAUC_IMAGE}"
RAUC_SLOT_rootfs[file] = "${BV_RAUC_IMAGE}-${MACHINE}.rootfs.slot/rootfs.img"
RAUC_SLOT_verity = "${BV_RAUC_IMAGE}"
RAUC_SLOT_verity[file] = "${BV_RAUC_IMAGE}-${MACHINE}.rootfs.slot/verity.img"
RAUC_SLOT_boot = "${BV_RAUC_IMAGE}"
RAUC_SLOT_boot[file] = "${BV_RAUC_IMAGE}-${MACHINE}.rootfs.slot/boot.img"

do_bundle:prepend() {
    LC_ALL=C openssl x509 -in "${RAUC_CERT_FILE}" -noout -text |
        grep -Eq '^[[:space:]]*Public Key Algorithm: ML-DSA-87$' ||
        bbfatal "The RAUC signer must use an ML-DSA-87 certificate"
}
