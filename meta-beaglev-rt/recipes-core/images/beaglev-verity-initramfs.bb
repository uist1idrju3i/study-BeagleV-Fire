SUMMARY = "Minimal initramfs for BeagleV-Fire verified slots"
LICENSE = "MIT"

PACKAGE_INSTALL = "beaglev-verity-init base-files base-passwd"
IMAGE_FEATURES = ""
IMAGE_LINGUAS = ""
NO_RECOMMENDATIONS = "1"
IMAGE_FSTYPES = "cpio.lz4"
IMAGE_NAME_SUFFIX = ""
IMAGE_ROOTFS_SIZE = "8192"
IMAGE_ROOTFS_EXTRA_SPACE = "0"
IMAGE_OVERHEAD_FACTOR = "1.0"

inherit core-image

CONVERSION_CMD:lz4 = "lz4 -f -12 -z -l ${IMAGE_NAME}.${type} ${IMAGE_NAME}.${type}.lz4"
