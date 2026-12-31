#!/usr/bin/env python3
"""Check BeagleV-Fire package policy using product settings, recipe dumps, or image manifests."""

import argparse
from pathlib import Path
import re
import sys

from bv_image_packages import compare_manifests


ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "kas/product/beaglev-fire-rt.yml"
SYSTEMD_APPEND = ROOT / "meta-beaglev-rt/recipes-core/systemd/systemd_%.bbappend"
REQUIRED = {"systemd": set("apparmor coredump default-compression-zstd audit no-dns-fallback "
                           "no-ntp-fallback pni-names pstore resolved seccomp zstd".split())}
FORBIDDEN = {
    "systemd": set("timesyncd rfkill xkbcommon backlight binfmt hibernate hostnamed idn localed machined "
                   "nss-mymachines quotacheck timedated userdb vconsole".split()),
    "nftables": {"python", "readline", "json"},
    "btrfs-tools": {"python", "convert", "zoned"},
    "dbus": {"traditional-activation", "user-session"},
    "glib-2.0": {"introspection"},
    "apparmor": {"python", "aa-decode"},
    "cryptsetup": {"cryptsetup", "integritysetup", "luks2-reencryption", "ssh-token"},
}
SETTINGS = {"glib-2.0": ("GI_DATA_ENABLED", "False"), "apparmor": ("SYSTEMD_AUTO_ENABLE", "disable")}
DERIVED_SETTINGS = {"nftables": ("PTEST_ENABLED", "0")}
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
    need_tokens(PRODUCT, "DISTRO_FEATURES:remove", set(env.get("DISTRO_FEATURES:remove", "").split()),
                allowed={"ptest"})
    key = "RDEPENDS:${PN}:append:class-target:beaglev-fire"
    need_tokens(SYSTEMD_APPEND, key, set(variables(SYSTEMD_APPEND).get(key, "").split()), allowed=SYSTEMD_DEPS)
    for package, forbidden in FORBIDDEN.items():
        add, remove = (f"PACKAGECONFIG:{op}:pn-{package}" for op in ("append", "remove"))
        if package == "cryptsetup":
            remove += ":class-target"
        appended = set(env.get(add, "").split())
        removed = set(env.get(remove, "").split())
        required = REQUIRED.get(package, ())
        need_tokens(PRODUCT, add, appended, allowed=required, blocked=forbidden)
        need_tokens(PRODUCT, remove, removed, allowed=forbidden, blocked=required)
    for package, (key, value) in SETTINGS.items():
        if env.get(f"{key}:pn-{package}") != value:
            raise ValueError(f"{PRODUCT}: {key}:pn-{package} must be {value}")


def audit_task_graph(path):
    graph = path.read_text()
    for forbidden in ("do_compile_ptest_base", "do_install_ptest_base", "ptest-runner"):
        if forbidden in graph:
            raise ValueError(f"{path}: dependency graph contains {forbidden}")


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
    if "ptest" in env.get("DISTRO_FEATURES", "").split():
        raise ValueError(f"{path}: DISTRO_FEATURES must not contain ptest")
    for source in (SETTINGS, DERIVED_SETTINGS):
        if package in source:
            key, value = source[package]
            if env.get(key) != value:
                raise ValueError(f"{path}: {key} must be {value}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for package in FORBIDDEN:
        parser.add_argument(f"--{package}-env", dest=package, type=Path,
                            help=f"bitbake -e {package} output")
    parser.add_argument("--dev-manifest", type=Path)
    parser.add_argument("--release-manifest", type=Path)
    parser.add_argument("--task-graph", action="append", type=Path, default=[])
    args = vars(parser.parse_args())
    dev, release, graphs = args.pop("dev_manifest"), args.pop("release_manifest"), args.pop("task_graph")
    if bool(dev) != bool(release):
        parser.error("--dev-manifest and --release-manifest must be supplied together")
    try:
        audit_product()
        for package, path in args.items():
            if path is not None:
                audit_environment(package, path)
        for graph in graphs:
            audit_task_graph(graph)
        if dev:
            compare_manifests(dev, release)
    except (OSError, ValueError) as error:
        sys.exit(f"Package policy: {error}")
    print("Package policy: BeagleV-Fire recipe settings passed")


if __name__ == "__main__":
    main()
