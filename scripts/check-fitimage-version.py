#!/usr/bin/env python3
"""Check BeagleV-Fire FIT version and compression settings, optionally against bitbake -e dumps."""

import argparse
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
FIT_APPEND = "recipes-kernel/linux/linux-yocto-fitimage.bbappend"
FIT_RECIPE = ROOT / "meta-beaglev-buildfix" / FIT_APPEND
PRODUCT_RECIPE = ROOT / "meta-beaglev-rt" / FIT_APPEND
KERNEL_RECIPE = PRODUCT_RECIPE.with_name("linux-mchp_%.bbappend")
KERNEL_COMPRESSION = {"FIT_KERNEL_COMP_ALG": "lz4", "FIT_KERNEL_COMP_ALG_EXTENSION": ".lz4"}
INITRAMFS = {"INITRAMFS_IMAGE": "beaglev-verity-initramfs",
             "FIT_SUPPORTED_INITRAMFS_FSTYPES": "cpio.lz4",
             "FIT_HASH_ALG": "sha256"}


def require(condition, error):
    if not condition:
        raise ValueError(error)


def assignments(text):
    return dict(re.findall(r'^(?:export )?([\w:]+)="([^"\n]*)"$', text, re.MULTILINE))


def check_recipe():
    recipe = FIT_RECIPE.read_text()
    for line in (
        'KERNEL_PACKAGE_NAME ??= "kernel"',
        """PKGV = "${@bv_fitimage_kernel_version(d.getVar('PKGDATA_DIR'), d.getVar('KERNEL_PACKAGE_NAME'))}" """.strip(),
        'do_compile[depends] += "virtual/kernel:do_packagedata"',
        'do_compile[prefuncs] += "bv_require_fitimage_kernel_version"',
    ):
        require(line in recipe.splitlines(), f"FIT recipe is missing: {line}")
    require("STAGING_KERNEL_BUILDDIR" not in recipe, "FIT version must not use the kernel shared workdir")
    product = PRODUCT_RECIPE.read_text().splitlines()
    for name, value in INITRAMFS.items():
        line = f'{name}:beaglev-fire = "{value}"'
        require(line in product, f"FIT product recipe is missing: {line}")
    kernel = KERNEL_RECIPE.read_text().splitlines()
    for name, value in KERNEL_COMPRESSION.items():
        line = f'{name}:beaglev-fire = "{value}"'
        require(line in kernel, f"FIT kernel recipe is missing: {line}")


def check_env(kernel_path, fit_path, strict):
    kernel = assignments(kernel_path.read_text())
    fit = assignments(fit_path.read_text())
    require(kernel.get("MACHINE") == fit.get("MACHINE") == "beaglev-fire",
            "kernel and FIT must both target MACHINE=beaglev-fire")
    require(kernel.get("DISTRO") and kernel["DISTRO"] == fit.get("DISTRO"),
            "kernel and FIT must have matching DISTRO")
    require(fit.get("KERNEL_PACKAGE_NAME") and
            fit["KERNEL_PACKAGE_NAME"] == kernel.get("KERNEL_PACKAGE_NAME"),
            "kernel and FIT must have matching KERNEL_PACKAGE_NAME")
    for name, value in INITRAMFS.items():
        require(fit.get(name) == value, f"FIT {name} must be {value}")
    for name, value in KERNEL_COMPRESSION.items():
        require(kernel.get(name) == value, f"FIT kernel {name} must be {value}")

    version = fit.get("PKGV")
    if version in (None, "", "None"):
        require(not strict, "FIT PKGV is missing; restore kernel depmod packagedata before auditing")
    else:
        kernel_version = kernel.get("KERNEL_VERSION")
        if kernel_version not in (None, "", "None"):
            require(version == kernel_version, f"FIT PKGV {version!r} does not match kernel ABI {kernel_version!r}")
        else:
            base = kernel.get("LINUX_VERSION")
            require(base and (version == base or version.startswith(base + "-")),
                    f"FIT PKGV {version!r} does not match kernel LINUX_VERSION {base!r}")
        for key in ("KERNEL_ARTIFACT_NAME", "KERNEL_FIT_NAME"):
            require(version in fit.get(key, ""), f"FIT {key} does not contain PKGV {version!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-env", type=Path)
    parser.add_argument("--fitimage-env", type=Path)
    parser.add_argument("--require-version", action="store_true",
                        help="require both dumps to contain a usable FIT version")
    args = parser.parse_args()
    if bool(args.kernel_env) != bool(args.fitimage_env) or (args.require_version and not args.kernel_env):
        parser.error("--kernel-env and --fitimage-env must be supplied together for an environment audit")
    try:
        check_recipe()
        if args.kernel_env:
            check_env(args.kernel_env, args.fitimage_env, args.require_version)
    except (OSError, ValueError) as error:
        sys.exit(f"FIT image: {error}")
    print("FIT image: packagedata version and BeagleV-Fire LZ4 kernel/initramfs policy passed")


if __name__ == "__main__":
    main()
