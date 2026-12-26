SUMMARY = "Early userspace for BeagleV-Fire verified slots"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://bv-verity-init"
S = "${UNPACKDIR}"

inherit allarch

RDEPENDS:${PN} = "busybox cryptsetup util-linux-blkid"
FILES:${PN} = "/init"

do_install() {
    install -D -m 0755 ${UNPACKDIR}/bv-verity-init ${D}/init
}
