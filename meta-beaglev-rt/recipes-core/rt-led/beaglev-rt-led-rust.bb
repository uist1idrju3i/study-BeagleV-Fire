SUMMARY = "Unpinned native Rust and Wasmi 100 ms BeagleV-Fire RT LED demos"
LICENSE = "MIT & Apache-2.0 & Unicode-3.0 & Zlib"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://Cargo.toml file://Cargo.lock file://rt-led-rust.rs file://rt-led-cycle.rs file://72-bv-rt-led-rust.rules"
S = "${UNPACKDIR}"

inherit cargo cargo-update-recipe-crates
require beaglev-rt-led-rust-crates.inc
require rt-led-comparison-units.inc

DEPENDS += "libgpiod systemd"
RDEPENDS:${PN} += "beaglev-rt-led-wasm"

RUSTFLAGS:append = " -C relocation-model=pic -C relro-level=full -C link-arg=-Wl,-z,relro,-z,now -C link-arg=-Wl,-z,noexecstack \
    -C link-arg=-Wl,--as-needed -C link-arg=-Wl,--gc-sections -C force-frame-pointers=yes \
    -C symbol-mangling-version=v0 --remap-path-prefix=${S}=."
RUSTFLAGS:append:riscv64 = " -C target-cpu=sifive-u54"
export CARGO_NET_OFFLINE = "true"
export CARGO_INCREMENTAL = "0"
export CARGO_BUILD_JOBS = "1"

INHIBIT_PACKAGE_STRIP = "1"
INHIBIT_PACKAGE_DEBUG_SPLIT = "1"

do_compile() {
    unset CARGO_ENCODED_RUSTFLAGS RUSTC_WRAPPER RUSTC_WORKSPACE_WRAPPER
    oe_cargo_build
    cp "${B}/target/${CARGO_TARGET_SUBDIR}/beaglev-rt-led-rust" "${B}/beaglev-rt-led-unpinned-rust"
    oe_cargo_build --features wasmi
    cp "${B}/target/${CARGO_TARGET_SUBDIR}/beaglev-rt-led-rust" "${B}/beaglev-rt-led-unpinned-wasmi"
}

do_install() {
    for variant in beaglev-rt-led-unpinned-rust beaglev-rt-led-unpinned-wasmi; do
        install -D -m 0755 "${B}/$variant" "${D}${bindir}/$variant"
    done
    bv_install_comparison_unit beaglev-rt-led-unpinned-rust ""
    bv_install_comparison_unit beaglev-rt-led-unpinned-wasmi " --wasm ${datadir}/beaglev-rt-led/rt-led-cycle.wasm"
    install -D -m 0644 "${UNPACKDIR}/72-bv-rt-led-rust.rules" \
        "${D}${nonarch_base_libdir}/udev/rules.d/72-bv-rt-led-rust.rules"
}

FILES:${PN} += "${nonarch_base_libdir}/udev/rules.d/72-bv-rt-led-rust.rules ${systemd_system_unitdir}/beaglev-rt-led-unpinned-rust.service ${systemd_system_unitdir}/beaglev-rt-led-unpinned-wasmi.service"
