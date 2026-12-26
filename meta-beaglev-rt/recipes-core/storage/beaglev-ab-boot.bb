SUMMARY = "BeagleV-Fire U-Boot A/B boot script"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://bv-ab-boot.cmd"
S = "${UNPACKDIR}"
DEPENDS = "u-boot-tools-native"

inherit deploy nopackages

do_deploy() {
    install -d "${DEPLOYDIR}"
    mkimage -A riscv -T script -C none -n "BeagleV-Fire A/B" \
        -d "${UNPACKDIR}/bv-ab-boot.cmd" "${DEPLOYDIR}/bv-ab-boot.scr"
}

addtask deploy after do_compile before do_build
