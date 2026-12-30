#!/usr/bin/env python3
"""Audit recipe graphs, resolved package requests, or installed image manifests."""

import argparse
from pathlib import Path
import re
import sys

from bv_image_packages import compare_manifests, compare_packages


IMAGES = {"dev": "beaglev-rt-image-dev", "release": "beaglev-rt-image"}
RECIPES = {
    "apparmor", "audit", "beaglev-ab-boot", "beaglev-network", "beaglev-rt-apparmor",
    "beaglev-rt-config", "beaglev-rt-led", "beaglev-rt-led-comparison",
    "beaglev-rt-led-rust", "beaglev-rt-led-wasm", "beaglev-rt-storage",
    "beaglev-verity-initramfs", "btrfs-tools-native", "cryptsetup-native",
    "kexec-tools", "linux-mchp", "linux-yocto-fitimage", "mmc-utils", "nftables", "openssh",
    "openssl-native", "rauc", "rauc-conf", "rt-tests", "systemd", "tmux",
}


def audit_graph(path, image):
    recipes = set()
    for line in path.read_text().splitlines():
        recipe = line.strip()
        if not recipe:
            continue
        if not re.fullmatch(r"[\w.+:-]+", recipe, re.ASCII):
            raise ValueError("pn-buildlist contains an invalid recipe name")
        recipes.add(recipe)
    missing = (RECIPES | {image}) - recipes
    if missing:
        raise ValueError("pn-buildlist missing recipes: " + ", ".join(sorted(missing)))
    print(f"Dependency graph: {image} includes all required recipes")


def package_requests(path, image):
    settings = dict(re.findall(r'^(?:export )?([A-Z_]+)="([^"\n]*)"$', path.read_text(), re.MULTILINE))
    if settings.get("PN") != image or settings.get("MACHINE") != "beaglev-fire":
        raise ValueError(f"expected a BeagleV-Fire environment for {image}")
    if not settings.get("PACKAGE_INSTALL", "").split():
        raise ValueError(f"{image}: PACKAGE_INSTALL is missing or empty")
    if settings.get("NO_RECOMMENDATIONS") != "1":
        raise ValueError(f"{image}: NO_RECOMMENDATIONS must be 1")
    return {name: set(settings.get(name, "").split())
            for name in ("PACKAGE_INSTALL", "PACKAGE_INSTALL_ATTEMPTONLY", "PACKAGE_EXCLUDE")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    graph = modes.add_parser("graph", help="check required recipes in BitBake pn-buildlist")
    graph.add_argument("variant", choices=IMAGES)
    graph.add_argument("buildlist", type=Path)
    for mode, help_text in (("requests", "compare resolved dev/release image package requests"),
                            ("manifests", "compare package names from built dev/release images")):
        command = modes.add_parser(mode, help=help_text)
        command.add_argument("dev", type=Path)
        command.add_argument("release", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "graph":
            audit_graph(args.buildlist, IMAGES[args.variant])
        elif args.mode == "requests":
            dev, release = (package_requests(getattr(args, variant), image) for variant, image in IMAGES.items())
            for name, packages in dev.items():
                try:
                    compare_packages(packages, release[name])
                except ValueError as error:
                    raise ValueError(f"{name}: {error}") from error
            print("Image package requests: dev and release match (installed manifests not checked)")
        else:
            compare_manifests(args.dev, args.release)
    except (OSError, ValueError) as error:
        sys.exit(f"Image package audit: {error}")


if __name__ == "__main__":
    main()
