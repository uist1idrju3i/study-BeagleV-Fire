#!/usr/bin/env python3
"""Check BeagleV-Fire package policy using product settings, recipe dumps, or image manifests."""

import argparse
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "kas/product/beaglev-fire-rt.yml"
SYSTEMD_APPEND = ROOT / "meta-beaglev-rt/recipes-core/systemd/systemd_%.bbappend"
REQUIRED = {"systemd": set("audit no-dns-fallback no-ntp-fallback pni-names pstore resolved seccomp zstd".split())}
FORBIDDEN = {
    "systemd": set("timesyncd rfkill xkbcommon backlight binfmt hibernate hostnamed idn localed machined "
                   "nss-mymachines quotacheck timedated userdb vconsole".split()),
    "nftables": {"python", "readline", "json"},
    "btrfs-tools": {"python", "convert", "zoned"},
    "dbus": {"traditional-activation", "user-session"},
    "glib-2.0": {"introspection"},
}
SETTINGS = {"nftables": ("PTEST_ENABLED", "0"), "glib-2.0": ("GI_DATA_ENABLED", "False")}
SYSTEMD_DEPS = {"libseccomp", "libacl", "libzstd", "audit"}


def variables(path):
    return dict(re.findall(r'^\s*(?:export )?([\w:.${}-]+)\s*=\s*"([^"\n]*)"$', path.read_text(), re.MULTILINE))


def need_tokens(source, key, actual, *, allowed=(), blocked=()):
    missing = set(allowed) - actual
    unexpected = set(blocked) & actual
    if missing:
        raise ValueError(f"{source}: {key} missing: {', '.join(sorted(missing))}")
    if unexpected:
        raise ValueError(f"{source}: {key} forbidden: {', '.join(sorted(unexpected))}")


def audit_product():
    env = variables(PRODUCT)
    key = "RDEPENDS:${PN}:append:class-target:beaglev-fire"
    need_tokens(SYSTEMD_APPEND, key, set(variables(SYSTEMD_APPEND).get(key, "").split()), allowed=SYSTEMD_DEPS)
    for package, forbidden in FORBIDDEN.items():
        add, remove = (f"PACKAGECONFIG:{op}:pn-{package}" for op in ("append", "remove"))
        appended = set(env.get(add, "").split())
        removed = set(env.get(remove, "").split())
        required = REQUIRED.get(package, ())
        need_tokens(PRODUCT, add, appended, allowed=required, blocked=forbidden)
        need_tokens(PRODUCT, remove, removed, allowed=forbidden, blocked=required)
    for package, (key, value) in SETTINGS.items():
        if env.get(f"{key}:pn-{package}") != value:
            raise ValueError(f"{PRODUCT}: {key}:pn-{package} must be {value}")


def audit_environment(package, path):
    env = variables(path)
    if env.get("MACHINE") != "beaglev-fire" or env.get("PN") != package:
        raise ValueError(f"{path}: expected bitbake -e {package} for MACHINE=beaglev-fire")
    if "PACKAGECONFIG" not in env:
        raise ValueError(f"{path}: PACKAGECONFIG is missing")
    need_tokens(path, "PACKAGECONFIG", set(env["PACKAGECONFIG"].split()),
                allowed=REQUIRED.get(package, ()), blocked=FORBIDDEN[package])
    if package == "systemd":
        need_tokens(path, "RDEPENDS:systemd", set(env.get("RDEPENDS:systemd", "").split()), allowed=SYSTEMD_DEPS)
    if package in SETTINGS:
        key, value = SETTINGS[package]
        if env.get(key) != value:
            raise ValueError(f"{path}: {key} must be {value}")


def manifest_packages(path):
    packages = set()
    for number, line in enumerate(path.read_text().splitlines(), 1):
        columns = line.split()
        if not columns:
            continue
        if len(columns) != 3:
            raise ValueError(f"{path}:{number}: expected a package, architecture, and version")
        packages.add(columns[0])
    if not packages:
        raise ValueError(f"{path}: image manifest has no packages")
    return packages


def compare_manifests(dev, release):
    dev_packages, release_packages = manifest_packages(dev), manifest_packages(release)
    if dev_packages != release_packages:
        dev_only = ", ".join(sorted(dev_packages - release_packages)) or "none"
        release_only = ", ".join(sorted(release_packages - dev_packages)) or "none"
        raise ValueError(f"image packages differ: dev-only: {dev_only}; release-only: {release_only}")
    print(f"Image manifests: dev and release contain the same {len(dev_packages)} packages")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for package in FORBIDDEN:
        parser.add_argument(f"--{package}-env", dest=package, type=Path,
                            help=f"bitbake -e {package} output")
    parser.add_argument("--dev-manifest", type=Path)
    parser.add_argument("--release-manifest", type=Path)
    args = vars(parser.parse_args())
    dev, release = args.pop("dev_manifest"), args.pop("release_manifest")
    if bool(dev) != bool(release):
        parser.error("--dev-manifest and --release-manifest must be supplied together")
    try:
        audit_product()
        for package, path in args.items():
            if path is not None:
                audit_environment(package, path)
        if dev:
            compare_manifests(dev, release)
    except (OSError, ValueError) as error:
        sys.exit(f"Package policy: {error}")
    print("Package policy: BeagleV-Fire systemd, nftables, Btrfs, D-Bus and GLib settings passed")


if __name__ == "__main__":
    main()
