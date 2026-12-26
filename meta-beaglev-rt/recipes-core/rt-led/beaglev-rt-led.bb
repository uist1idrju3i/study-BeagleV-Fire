SUMMARY = "BeagleV-Fire 100 ms real-time LED demo"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://beaglev-rt-led.c file://beaglev-rt-led.service"
S = "${UNPACKDIR}"

inherit pkgconfig systemd

DEPENDS = "libgpiod systemd"
RDEPENDS:${PN} = "beaglev-rt-config libgcc"
SYSTEMD_SERVICE:${PN} = "beaglev-rt-led.service"

do_compile() {
    ${CC} ${CFLAGS} -std=c11 -O2 -Wall -Wextra -Werror -pthread "${S}/beaglev-rt-led.c" \
        ${LDFLAGS} $(pkg-config --cflags --libs libgpiod libsystemd) -o beaglev-rt-led
}

do_install() {
    install -D -m 0755 beaglev-rt-led "${D}${bindir}/beaglev-rt-led"
    install -d "${D}${systemd_system_unitdir}"
    sed 's|@BINDIR@|${bindir}|g' "${S}/beaglev-rt-led.service" \
        > "${D}${systemd_system_unitdir}/beaglev-rt-led.service"
}
