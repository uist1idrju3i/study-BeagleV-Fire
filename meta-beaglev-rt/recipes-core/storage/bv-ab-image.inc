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

do_bv_slot() {
    export LC_ALL=C
    base="${IMGDEPLOYDIR}/${IMAGE_LINK_NAME}"
    cp "${IMGDEPLOYDIR}/${IMAGE_NAME}.squashfs-zst" "$base.rootfs.img"
    truncate -s '>4096' "$base.rootfs.img"
    fec_offset=$(stat -c '%s' "$base.rootfs.img")
    [ "$fec_offset" -lt 2147483648 ] || bbfatal "SquashFS leaves no room for FEC"
    salt=$(sha256sum "$base.rootfs.img" | cut -d ' ' -f 1)
    rm -f "$base.verity.img"
    # With a separate hash device, FEC covers its full partition, including padding.
    truncate -s 67108864 "$base.verity.img"
    veritysetup format --salt="$salt" --data-block-size=4096 --hash-block-size=4096 \
        --fec-device="$base.rootfs.img" --fec-offset="$fec_offset" --fec-roots=24 \
        "$base.rootfs.img" "$base.verity.img" > "${T}/bv-verity"
    [ "$(stat -c '%s' "$base.rootfs.img")" -le 2147483648 ] || bbfatal "SquashFS and FEC exceed their slot"
    [ "$(stat -c '%s' "$base.verity.img")" -le 67108864 ] || bbfatal "Verity tree exceeds its slot"
    digest=$(awk '/^Root hash:/ { print $3 }' "${T}/bv-verity")
    [ "${#digest}" -eq 64 ] || bbfatal "Invalid verity root hash"

    cp "${DEPLOY_DIR_IMAGE}/fitImage" "$base.boot.img"
    fdtput -t s "$base.boot.img" / bv,root-hash "$digest"
    [ "$(stat -c '%s' "$base.boot.img")" -le 67108864 ] || bbfatal "FIT exceeds its slot"
}

addtask bv_slot after do_image_squashfs_zst before do_image_wic do_image_complete
