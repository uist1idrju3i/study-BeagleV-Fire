SUMMARY = "Shared bare WebAssembly module for the BeagleV-Fire RT LED comparison"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

BV_WASM_RUST = "1.94.1"
BV_WASM_HOST = "${BUILD_ARCH}-unknown-linux-gnu"
BV_WASM_TARGET = "wasm32v1-none"
SRC_URI = "https://static.rust-lang.org/dist/rustc-${BV_WASM_RUST}-${BV_WASM_HOST}.tar.xz;name=compiler \
    https://static.rust-lang.org/dist/rust-std-${BV_WASM_RUST}-${BV_WASM_TARGET}.tar.xz;name=wasmstd \
    file://rt-led-cycle.rs"
SRC_URI[compiler.sha256sum] = "${BV_WASM_COMPILER_SHA256}"
BV_WASM_COMPILER_SHA256 = "${@{'x86_64': '0a6b16ca476461c6238f48efcb74a7aa08a3983e61adf587f208ba48504d87e1', 'aarch64': 'fb4ff31b71d7a2b6a793fb88fac18429befe807ddab3472bf87cbf92b6e5fbf6'}.get(d.getVar('BUILD_ARCH'), '')}"
SRC_URI[wasmstd.sha256sum] = "bccd849b5fc6424002648e02103fefd0f4dd60f12475b5b3101457c82534598a"
S = "${UNPACKDIR}"

inherit allarch

python () {
    if not d.getVar("BV_WASM_COMPILER_SHA256"):
        raise bb.parse.SkipRecipe("BeagleV-Fire LED Wasm requires an x86_64 or aarch64 Linux build host")
}

do_compile() {
    compiler="${S}/rustc-${BV_WASM_RUST}-${BV_WASM_HOST}/rustc"
    wasmstd="${S}/rust-std-${BV_WASM_RUST}-${BV_WASM_TARGET}/rust-std-${BV_WASM_TARGET}"
    install -d "${B}/sysroot/lib/rustlib"
    cp -R "$wasmstd/lib/rustlib/${BV_WASM_TARGET}" "${B}/sysroot/lib/rustlib/"
    "$compiler/bin/rustc" --sysroot "${B}/sysroot" --target "${BV_WASM_TARGET}" \
        --edition=2024 --crate-type=cdylib -C opt-level=3 -C lto=fat -C codegen-units=1 \
        -C panic=abort -C strip=symbols -C overflow-checks=yes -C debug-assertions=no \
        -C "linker=$compiler/lib/rustlib/${BV_WASM_HOST}/bin/rust-lld" \
        "${S}/rt-led-cycle.rs" -o "${B}/rt-led-cycle.wasm"
}

do_install() {
    install -D -m 0644 "${B}/rt-led-cycle.wasm" "${D}${datadir}/beaglev-rt-led/rt-led-cycle.wasm"
}

FILES:${PN} += "${datadir}/beaglev-rt-led/rt-led-cycle.wasm"
