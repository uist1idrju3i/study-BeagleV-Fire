SUMMARY = "Minimal initramfs for BeagleV-Fire verified slots"
LICENSE = "MIT"

PACKAGE_INSTALL = "beaglev-verity-init base-files base-passwd"
IMAGE_FEATURES = ""
IMAGE_LINGUAS = ""
IMAGE_FSTYPES = "cpio.zst"
ZSTD_COMPRESSION_LEVEL = "22"
ZSTD_DEFAULTS = "--threads=${ZSTD_THREADS} --ultra -${ZSTD_COMPRESSION_LEVEL} --zstd=wlog=27"
IMAGE_NAME_SUFFIX = ""
IMAGE_ROOTFS_SIZE = "8192"
IMAGE_ROOTFS_EXTRA_SPACE = "0"
IMAGE_OVERHEAD_FACTOR = "1.0"

inherit core-image
