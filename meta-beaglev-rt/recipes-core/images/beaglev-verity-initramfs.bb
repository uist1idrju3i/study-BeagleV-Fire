SUMMARY = "Minimal initramfs for BeagleV-Fire verified slots"
LICENSE = "MIT"

PACKAGE_INSTALL = "beaglev-verity-init base-files base-passwd"
IMAGE_FEATURES = ""
IMAGE_LINGUAS = ""
IMAGE_FSTYPES = "cpio.gz"
IMAGE_NAME_SUFFIX = ""
IMAGE_ROOTFS_SIZE = "8192"
IMAGE_ROOTFS_EXTRA_SPACE = "0"
IMAGE_OVERHEAD_FACTOR = "1.0"

inherit core-image
