def bv_fitimage_kernel_version(pkgdata_dir, kernel_package_name):
    from pathlib import Path

    package = kernel_package_name or "kernel"
    version_file = Path(pkgdata_dir) / (package + "-depmod") / (package + "-abiversion")
    try:
        with version_file.open() as source:
            return source.readline().strip() or None
    except OSError:
        return None

python bv_require_fitimage_kernel_version() {
    pkgdata = d.getVar("PKGDATA_DIR")
    package = d.getVar("KERNEL_PACKAGE_NAME") or "kernel"
    if not bv_fitimage_kernel_version(pkgdata, package):
        bb.fatal(f"FIT kernel ABI version is missing or empty: {pkgdata}/{package}-depmod/{package}-abiversion")
}

# Kernel packagedata survives sstate restoration when the kernel build directory does not.
KERNEL_PACKAGE_NAME ??= "kernel"
PKGV = "${@bv_fitimage_kernel_version(d.getVar('PKGDATA_DIR'), d.getVar('KERNEL_PACKAGE_NAME'))}"
do_compile[depends] += "virtual/kernel:do_packagedata"
do_compile[prefuncs] += "bv_require_fitimage_kernel_version"

INITRAMFS_IMAGE:beaglev-fire = "beaglev-verity-initramfs"
FIT_SUPPORTED_INITRAMFS_FSTYPES:beaglev-fire = "cpio.zst"
