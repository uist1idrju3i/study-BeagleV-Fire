SUMMARY = "Unpinned C and WAMR 100 ms BeagleV-Fire RT LED demos"
LICENSE = "MIT & Apache-2.0 & BSD-3-Clause"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302 \
    file://${UNPACKDIR}/wasm-micro-runtime-WAMR-2.4.6/LICENSE;md5=9bac531f750f8b679d03181996ba09a1"

SRC_URI = "https://codeload.github.com/bytecodealliance/wasm-micro-runtime/tar.gz/refs/tags/WAMR-2.4.6;downloadfilename=wasm-micro-runtime-2.4.6.tar.gz;name=wamr \
    file://CMakeLists.txt file://beaglev-rt-led.c file://rt-led-wamr.c file://rt-led-wamr.h"
SRC_URI[wamr.sha256sum] = "6a8de3f74671a72698b4bd61a96c1ce8966db077b2adad7b720757cfd9caff62"
S = "${UNPACKDIR}"

inherit cmake pkgconfig
require rt-led-comparison-units.inc

DEPENDS = "libgpiod systemd"
RDEPENDS:${PN} += "beaglev-rt-led-wasm"
SYSTEMD_SERVICE:${PN} = "beaglev-rt-led-unpinned-c.service beaglev-rt-led-unpinned-wamr.service"

EXTRA_OECMAKE = "-DWAMR_ROOT_DIR=${S}/wasm-micro-runtime-WAMR-2.4.6 -DWAMR_BUILD_TARGET=RISCV64 \
    -DBV_WASM_FILE=${datadir}/beaglev-rt-led/rt-led-cycle.wasm"

do_install() {
    for variant in beaglev-rt-led-unpinned-c beaglev-rt-led-unpinned-wamr; do
        install -D -m 0755 "${B}/$variant" "${D}${bindir}/$variant"
        bv_install_comparison_unit "$variant" ""
    done
}
