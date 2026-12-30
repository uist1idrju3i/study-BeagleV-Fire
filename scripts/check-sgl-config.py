#!/usr/bin/env python3

from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
KAS = ROOT / "kas"
LAYER = ROOT / "meta-beaglev-rt"
TARGET = "beaglev-rt-image-sgl"


def require_lines(content, *lines):
    for line in lines:
        if line not in content:
            raise ValueError(f"missing configuration: {line}")


def check():
    variant = (KAS / "beaglev-fire-rt-sgl.yml").read_text().splitlines()
    require_lines(variant, "    - kas/product/beaglev-fire-rt.yml", "    - kas/product/sgl.yml",
                  "distro: sgl", f"target: {TARGET}", '    TMPDIR = "${TOPDIR}/tmp-rt-sgl"',
                  '    DISTRO_FEATURES:remove = "ptest zeroconf"', '    SGL_DEFAULT_EXTRA_RRECOMMENDS = ""',
                  '    BV_RAUC_COMPATIBLE = "beaglev-fire-rt-sgl"',
                  f'    BV_RAUC_IMAGE = "{TARGET}"')
    base = (KAS / "product/beaglev-fire-rt.yml").read_text().splitlines()
    require_lines(base, "machine: beaglev-fire", "    - kas/yocto/wrynose.yml")
    layer = (KAS / "product/sgl.yml").read_text().splitlines()
    require_lines(layer, "  meta-sgl:", "    path: layers/meta-sgl",
                  "    url: https://github.com/space-grade-linux/meta-sgl.git", "      meta-sgl-core:")
    pins = [line.strip() for line in layer if line.strip().startswith("commit:")]
    if len(pins) != 1 or not re.fullmatch(r"commit: [0-9a-f]{40}", pins[0]):
        raise ValueError("meta-sgl needs one full Git commit pin")
    lock = (KAS / "beaglev-fire-rt-sgl.lock.yml").read_text().splitlines()
    rt_lock = (KAS / "product/beaglev-fire-rt.lock.yml").read_text().splitlines()
    if lock != rt_lock + ["    meta-sgl:", f"      {pins[0]}"]:
        raise ValueError("SGL lock must preserve the RT lock and match the meta-sgl pin")

    image = (LAYER / f"recipes-core/images/{TARGET}.bb").read_text().splitlines()
    require_lines(image, "require beaglev-rt-image.bb",
                  "inherit_defer ${@'sgl-image-common' if d.getVar('DISTRO') == 'sgl' else ''}",
                  'COMPATIBLE_MACHINE:sgl = "^beaglev-fire$"')
    if any(line.startswith("IMAGE_INSTALL:remove") for line in image):
        raise ValueError("SGL must preserve the common RT tools")
    common_image = (LAYER / "recipes-core/images/beaglev-rt-image.bb").read_text().splitlines()
    require_lines(common_image, "    auditd \\", "    tmux \\")
    removed = next((line.split('"')[1].split() for line in image
                    if re.fullmatch(r'IMAGE_FEATURES:remove = "[^"]+"', line)), [])
    if not {"debug-tweaks", "allow-empty-password", "allow-root-login", "empty-root-password",
            "package-management", "zeroconf-networking"}.issubset(removed):
        raise ValueError("SGL image exposes development or discovery features")
    kernel = LAYER / "recipes-kernel/linux"
    require_lines((kernel / "linux-mchp_%.bbappend").read_text().splitlines(),
                  'SRC_URI:append:beaglev-fire:sgl = " file://bv-sgl-audit.cfg"')
    require_lines((kernel / "files/bv-sgl-audit.cfg").read_text().splitlines(),
                  "CONFIG_AUDIT=y", "CONFIG_AUDITSYSCALL=y")
    require_lines((kernel / "files/bv-kdump.cfg").read_text().splitlines(),
                  "CONFIG_KEXEC=y", "# CONFIG_KEXEC_FILE is not set", "CONFIG_CRASH_DUMP=y", "CONFIG_PROC_VMCORE=y")
    require_lines((LAYER / "recipes-kernel/kexec/kexec-tools_%.bbappend").read_text().splitlines(),
                  'SYSTEMD_AUTO_ENABLE:kdump:beaglev-fire = "disable"')


if __name__ == "__main__":
    try:
        check()
    except (OSError, ValueError) as error:
        sys.exit(f"SGL config: {error}")
    print("SGL config: Wrynose/BeagleV-Fire, pinned layer, image hardening, and audit checks passed")
