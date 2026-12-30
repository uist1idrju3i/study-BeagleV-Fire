SUMMARY = "BeagleV-Fire 100 ms real-time LED demo"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://beaglev-rt-led.c file://beaglev-rt-led.service file://70-bv-rt-led-gpio.rules"
S = "${UNPACKDIR}"

inherit pkgconfig systemd useradd

DEPENDS = "libgpiod systemd"
RDEPENDS:${PN} = "beaglev-rt-config libgcc"
SYSTEMD_SERVICE:${PN} = "beaglev-rt-led.service"
USERADD_PACKAGES = "${PN}"
GROUPADD_PARAM:${PN} = "--system beaglev-rt-led"
USERADD_PARAM:${PN} = "--system --gid beaglev-rt-led --home-dir / --no-create-home --shell /sbin/nologin beaglev-rt-led"
FILES:${PN} += "${nonarch_base_libdir}/udev/rules.d/70-bv-rt-led-gpio.rules"

do_compile() {
    ${CC} ${CFLAGS} -std=c11 -O2 -Wall -Wextra -Werror -pthread "${S}/beaglev-rt-led.c" \
        ${LDFLAGS} $(pkg-config --cflags --libs libgpiod libsystemd) -o beaglev-rt-led
}

do_install() {
    install -D -m 0755 beaglev-rt-led "${D}${bindir}/beaglev-rt-led"
    install -D -m 0644 "${S}/70-bv-rt-led-gpio.rules" \
        "${D}${nonarch_base_libdir}/udev/rules.d/70-bv-rt-led-gpio.rules"
    install -d "${D}${systemd_system_unitdir}"
    sed 's|@BINDIR@|${bindir}|g' "${S}/beaglev-rt-led.service" \
        > "${D}${systemd_system_unitdir}/beaglev-rt-led.service"
}
