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
FIT_KERNEL_COMP_ALG:beaglev-fire = "lz4"
FIT_KERNEL_COMP_ALG_EXTENSION:beaglev-fire = ".lz4"

uboot_prep_kimage:beaglev-fire() {
    output_dir="${1:-.}"
    rm -f "$output_dir/linux_comp" || return 1
    linux_bin="$output_dir/linux.bin"
    vmlinux_path="vmlinux"
    if [ "${INITRAMFS_IMAGE_BUNDLE}" = "1" ] && [ -e vmlinux.initramfs ]; then
        vmlinux_path="vmlinux.initramfs"
    fi
    ${KERNEL_OBJCOPY} -O binary -R .note -R .comment -S "$vmlinux_path" "$linux_bin" || return 1
    lz4 -f -12 -BI "$linux_bin" "$linux_bin${FIT_KERNEL_COMP_ALG_EXTENSION}" || return 1
    mv -f "$linux_bin${FIT_KERNEL_COMP_ALG_EXTENSION}" "$linux_bin" || return 1
    printf '%s' "${FIT_KERNEL_COMP_ALG}" > "$output_dir/linux_comp"
}
