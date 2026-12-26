FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI += "file://20-bv-unbound.conf"
PACKAGECONFIG:append = " nts"
RDEPENDS:${PN}:append = " ca-certificates"

do_install:append() {
    install -D -m 0644 ${UNPACKDIR}/20-bv-unbound.conf \
        ${D}${systemd_system_unitdir}/chronyd.service.d/20-bv-unbound.conf
}

FILES:${PN} += "${systemd_system_unitdir}/chronyd.service.d/20-bv-unbound.conf"
