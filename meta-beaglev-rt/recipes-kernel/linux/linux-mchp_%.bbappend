FILESEXTRAPATHS:prepend := "${THISDIR}/files:${THISDIR}/../../recipes-core/storage/files:"
SRC_URI:append:beaglev-fire = " file://bv-rt.cfg file://bv-peripherals.cfg file://bv-hardening.cfg file://bv-storage.cfg"
SRC_URI:append:beaglev-fire = " file://bv-apparmor.cfg"
SRC_URI:append:beaglev-fire = " file://0001-riscv-dts-beaglev-fire-reserve-ramoops.patch"
SRC_URI:append:beaglev-fire = " file://bv-seu-sefi.cfg file://bv-diagnostics.cfg file://bv-ubsan.cfg file://bv-kdump.cfg file://bv-emmc-io.cfg"
SRC_URI:append:beaglev-fire = " file://0002-kbuild-relative-source-paths.patch"
SRC_URI:append:beaglev-fire:sgl = " file://bv-sgl-audit.cfg"
KERNEL_EXTRA_ARGS:append:beaglev-fire = " KCFLAGS=-mtune=sifive-5-series"
EXTRA_OEMAKE:append:beaglev-fire = " KBUILD_RELATIVE_SRCTREE=1"
DEPENDS:append:beaglev-fire = " lz4-native"
FIT_KERNEL_COMP_ALG:beaglev-fire = "none"

kernel_do_deploy:append:beaglev-fire() {
    lz4 -f -12 -BI "$deployDir/linux.bin" "$deployDir/linux.bin.lz4"
    mv -f "$deployDir/linux.bin.lz4" "$deployDir/linux.bin"
    printf '%s' lz4 > "$deployDir/linux_comp"
}
