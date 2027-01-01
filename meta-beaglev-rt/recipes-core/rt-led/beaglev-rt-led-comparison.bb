SUMMARY = "Unpinned C and WAMR 100 ms BeagleV-Fire RT LED demos"
LICENSE = "MIT & Apache-2.0 & BSD-3-Clause"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302 \
    file://${UNPACKDIR}/wasm-micro-runtime/LICENSE;md5=9bac531f750f8b679d03181996ba09a1"

SRC_URI = "file://wasm-micro-runtime \
    file://CMakeLists.txt file://beaglev-rt-led.c file://rt-led-wamr.c file://rt-led-wamr.h file://71-bv-rt-led-comparison.rules"
S = "${UNPACKDIR}"

do_fetch[file-checksums] += "${THISDIR}/../../../vendor/wasm-micro-runtime:True ${THISDIR}/../../../.git/index:True"

python do_fetch:prepend() {
    import os
    import subprocess

    repo_root = os.path.normpath(os.path.join(d.getVar("THISDIR"), "..", "..", ".."))
    submodule_dir = os.path.join(repo_root, "vendor", "wasm-micro-runtime")

    try:
        listing = subprocess.check_output(
            ["git", "-c", f"safe.directory={repo_root}", "ls-files", "-s", "--", "vendor/wasm-micro-runtime"],
            cwd=repo_root, stderr=subprocess.DEVNULL, text=True)
    except (OSError, subprocess.CalledProcessError):
        listing = ""
    fields = listing.splitlines()[0].split() if listing.splitlines() else []
    expected = fields[1] if len(fields) >= 3 and fields[0] == "160000" else ""

    try:
        actual = subprocess.check_output(
            ["git", "-c", f"safe.directory={submodule_dir}", "rev-parse", "HEAD"], cwd=submodule_dir,
            stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        actual = ""

    if not expected:
        bb.fatal("WAMR gitlink is missing; initialize vendor/wasm-micro-runtime as a submodule")
    if actual != expected:
        shown = actual or "missing"
        bb.fatal(f"WAMR submodule is checked out at {shown}, but the superproject pins {expected}; run: git submodule update --init --depth 1 vendor/wasm-micro-runtime")
}

inherit cmake pkgconfig
require rt-led-comparison-units.inc

DEPENDS = "libgpiod systemd"
RDEPENDS:${PN} += "beaglev-rt-led-wasm"

EXTRA_OECMAKE = "-DWAMR_ROOT_DIR=${S}/wasm-micro-runtime -DWAMR_BUILD_TARGET=RISCV64 \
    -DBV_WASM_FILE=${datadir}/beaglev-rt-led/rt-led-cycle.wasm"

do_install() {
    for variant in beaglev-rt-led-unpinned-c beaglev-rt-led-unpinned-wamr; do
        install -D -m 0755 "${B}/$variant" "${D}${bindir}/$variant"
        bv_install_comparison_unit "$variant" ""
    done
    install -D -m 0644 "${UNPACKDIR}/71-bv-rt-led-comparison.rules" \
        "${D}${nonarch_base_libdir}/udev/rules.d/71-bv-rt-led-comparison.rules"
}

FILES:${PN} += "${nonarch_base_libdir}/udev/rules.d/71-bv-rt-led-comparison.rules ${systemd_system_unitdir}/beaglev-rt-led-unpinned-c.service ${systemd_system_unitdir}/beaglev-rt-led-unpinned-wamr.service"
