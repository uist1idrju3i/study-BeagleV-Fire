FILESEXTRAPATHS:prepend := "${THISDIR}/files:${THISDIR}/../../recipes-core/storage/files:"
SRC_URI:append:beaglev-fire = " file://bv-rt.cfg file://bv-peripherals.cfg file://bv-hardening.cfg file://bv-storage.cfg"
SRC_URI:append:beaglev-fire = " file://0001-riscv-dts-beaglev-fire-reserve-ramoops.patch"
SRC_URI:append:beaglev-fire:sgl = " file://bv-sgl-audit.cfg"
