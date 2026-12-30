SUMMARY = "Shared bare WebAssembly module for the BeagleV-Fire RT LED comparison"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

BV_WASM_RUST = "1.94.1"
BV_WASM_HOST = "${BUILD_ARCH}-unknown-linux-gnu"
BV_WASM_TARGET = "wasm32v1-none"
BV_BINARYEN_VERSION = "133"
SRC_URI = "https://static.rust-lang.org/dist/rustc-${BV_WASM_RUST}-${BV_WASM_HOST}.tar.xz;name=compiler \
    https://static.rust-lang.org/dist/rust-std-${BV_WASM_RUST}-${BV_WASM_TARGET}.tar.xz;name=wasmstd \
    https://github.com/WebAssembly/binaryen/releases/download/version_${BV_BINARYEN_VERSION}/binaryen-version_${BV_BINARYEN_VERSION}-${BUILD_ARCH}-linux.tar.gz;name=binaryen \
    file://rt-led-cycle.rs"
SRC_URI[compiler.sha256sum] = "${BV_WASM_COMPILER_SHA256}"
BV_WASM_COMPILER_SHA256 = "${@{'x86_64': '0a6b16ca476461c6238f48efcb74a7aa08a3983e61adf587f208ba48504d87e1', 'aarch64': 'fb4ff31b71d7a2b6a793fb88fac18429befe807ddab3472bf87cbf92b6e5fbf6'}.get(d.getVar('BUILD_ARCH'), '')}"
SRC_URI[wasmstd.sha256sum] = "bccd849b5fc6424002648e02103fefd0f4dd60f12475b5b3101457c82534598a"
SRC_URI[binaryen.sha256sum] = "${BV_BINARYEN_SHA256}"
BV_BINARYEN_SHA256 = "${@{'x86_64': '2dc9c7813f5375db93d96ead4b78222fcc3e2677bbb832297af4797782a37489', 'aarch64': '89c07ea56faf38d0fbecf36ca8ec0721756716185f265b568e133d427f299bf8'}.get(d.getVar('BUILD_ARCH'), '')}"
S = "${UNPACKDIR}"

inherit allarch

python () {
    if not d.getVar("BV_WASM_COMPILER_SHA256") or not d.getVar("BV_BINARYEN_SHA256"):
        raise bb.parse.SkipRecipe("BeagleV-Fire LED Wasm requires an x86_64 or aarch64 Linux build host")
}

do_compile() {
    compiler="${S}/rustc-${BV_WASM_RUST}-${BV_WASM_HOST}/rustc"
    wasmstd="${S}/rust-std-${BV_WASM_RUST}-${BV_WASM_TARGET}/rust-std-${BV_WASM_TARGET}"
    binaryen="${S}/binaryen-version_${BV_BINARYEN_VERSION}"
    install -d "${B}/sysroot/lib/rustlib"
    cp -R "$wasmstd/lib/rustlib/${BV_WASM_TARGET}" "${B}/sysroot/lib/rustlib/"
    "$compiler/bin/rustc" --sysroot "${B}/sysroot" --target "${BV_WASM_TARGET}" \
        --edition=2024 --crate-type=cdylib -C opt-level=3 -C lto=fat -C codegen-units=1 \
        -C panic=abort -C strip=symbols -C overflow-checks=yes -C debug-assertions=no \
        "--remap-path-prefix=${S}=." -C link-arg=--gc-sections -C link-arg=--strip-all \
        -C "linker=$compiler/lib/rustlib/${BV_WASM_HOST}/bin/rust-lld" \
        "${S}/rt-led-cycle.rs" -o "${B}/rt-led-cycle.raw.wasm"
    "$binaryen/bin/wasm-opt" --mvp-features -O4 --converge --strip-debug --strip-producers --strip-target-features \
        "${B}/rt-led-cycle.raw.wasm" -o "${B}/rt-led-cycle.wasm"
}

do_install() {
    install -D -m 0644 "${B}/rt-led-cycle.wasm" "${D}${datadir}/beaglev-rt-led/rt-led-cycle.wasm"
}

FILES:${PN} += "${datadir}/beaglev-rt-led/rt-led-cycle.wasm"
