FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI += "file://unbound.conf file://20-bv-no-chroot.conf"
RDEPENDS:${PN}:append = " ca-certificates"

inherit useradd

USERADD_PACKAGES = "${PN}"
USERADD_PARAM:${PN} = "--system --no-create-home --home-dir /nonexistent --shell /bin/false --user-group unbound"

do_install:append() {
    install -D -m 0644 ${UNPACKDIR}/unbound.conf ${D}${sysconfdir}/unbound/unbound.conf
    install -D -m 0644 ${UNPACKDIR}/20-bv-no-chroot.conf \
        ${D}${systemd_system_unitdir}/unbound.service.d/20-bv-no-chroot.conf
}

FILES:${PN} += "${systemd_system_unitdir}/unbound.service.d/20-bv-no-chroot.conf"
