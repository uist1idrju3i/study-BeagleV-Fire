IMAGE_FEATURES += "read-only-rootfs"
IMAGE_FSTYPES = "squashfs-zst wic wic.bmap"
IMAGE_BOOT_FILES = "bv-ab-boot.scr;boot.scr"
WKS_FILE = "beaglev-fire-emmc-ab.wks.in"
WKS_SEARCH_PATH:prepend := "${THISDIR}/../storage/wic:"
WKS_FILE_DEPENDS:append = " btrfs-tools-native"
WIC_CREATE_EXTRA_ARGS:append = " --no-fstab-update"
BV_SQUASHFS_READ_ORDER_DEFAULT := "${THISDIR}/../../files/bv-emmc-read-order"
BV_SQUASHFS_READ_ORDER ?= "${BV_SQUASHFS_READ_ORDER_DEFAULT}"
BV_SQUASHFS_SORT_FILE ?= ""
BV_SQUASHFS_SORT_SCRIPT := "${THISDIR}/../../scripts/bv-squashfs-sort.py"
BV_SQUASHFS_SORT_INPUT = "${@d.getVar('BV_SQUASHFS_SORT_FILE') or d.getVar('BV_SQUASHFS_READ_ORDER')}"
EXTRA_IMAGECMD:squashfs-zst:append = " -Xcompression-level 22${@' -sort ${T}/bv-squashfs.sort' if d.getVar('BV_SQUASHFS_SORT_INPUT') else ''}"
do_image_squashfs_zst[file-checksums] += "${@d.getVar('BV_SQUASHFS_SORT_INPUT') + ':True' if d.getVar('BV_SQUASHFS_SORT_INPUT') else ''}"
do_image_squashfs_zst[file-checksums] += "${BV_SQUASHFS_SORT_SCRIPT}:True"
do_image_squashfs_zst[prefuncs] += "bv_stage_squashfs_sort"

bv_stage_squashfs_sort() {
    if [ -n "${BV_SQUASHFS_SORT_FILE}" ]; then
        install -m 0644 "${BV_SQUASHFS_SORT_FILE}" "${T}/bv-squashfs.sort"
    elif [ -n "${BV_SQUASHFS_READ_ORDER}" ]; then
        python3 "${BV_SQUASHFS_SORT_SCRIPT}" "${IMAGE_ROOTFS}" "${BV_SQUASHFS_READ_ORDER}" "${T}/bv-squashfs.sort"
    fi
}

do_image_wic[depends] += "beaglev-ab-boot:do_deploy u-boot-mchp:do_deploy util-linux-native:do_populate_sysroot"
do_bv_slot[depends] += "cryptsetup-native:do_populate_sysroot dtc-native:do_populate_sysroot linux-yocto-fitimage:do_deploy"
BV_SLOT_SCRIPT := "${THISDIR}/../storage/files/bv-slot.py"
do_bv_slot[file-checksums] += "${BV_SLOT_SCRIPT}:True"

do_bv_slot() {
    python3 "${BV_SLOT_SCRIPT}" "${IMGDEPLOYDIR}/${IMAGE_NAME}.squashfs-zst" \
        "${DEPLOY_DIR_IMAGE}/fitImage" "${IMGDEPLOYDIR}/${IMAGE_LINK_NAME}.slot"
}

addtask bv_slot after do_image_squashfs_zst before do_image_wic do_image_complete
