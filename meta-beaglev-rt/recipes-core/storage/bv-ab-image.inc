IMAGE_FEATURES += "read-only-rootfs"
IMAGE_FSTYPES = "squashfs-zst wic wic.bmap"
IMAGE_BOOT_FILES = "bv-ab-boot.scr;boot.scr"
WKS_FILE = "beaglev-fire-emmc-ab.wks.in"
WKS_SEARCH_PATH:prepend := "${THISDIR}/../storage/wic:"
WKS_FILE_DEPENDS:append = " btrfs-tools-native"
WIC_CREATE_EXTRA_ARGS:append = " --no-fstab-update"
BV_SQUASHFS_SORT_FILE ?= ""
EXTRA_IMAGECMD:squashfs-zst:append = " -Xcompression-level 22${@' -sort ${T}/bv-squashfs.sort' if d.getVar('BV_SQUASHFS_SORT_FILE') else ''}"
do_image_squashfs_zst[file-checksums] += "${@d.getVar('BV_SQUASHFS_SORT_FILE') + ':True' if d.getVar('BV_SQUASHFS_SORT_FILE') else ''}"
do_image_squashfs_zst[prefuncs] += "bv_stage_squashfs_sort"

bv_stage_squashfs_sort() {
    if [ -n "${BV_SQUASHFS_SORT_FILE}" ]; then
        install -m 0644 "${BV_SQUASHFS_SORT_FILE}" "${T}/bv-squashfs.sort"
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
