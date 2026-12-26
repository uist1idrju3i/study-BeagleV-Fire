SUMMARY = "Distribute hardware interrupts across CPUs"
HOMEPAGE = "https://github.com/Irqbalance/irqbalance"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://COPYING;md5=94d55d512a9ba36caa9b7df079bae19f"

SRC_URI = "git://github.com/Irqbalance/irqbalance.git;protocol=https;nobranch=1 file://irqbalance.service"
SRCREV = "cf763968dc221be2ce36e1dce45b6f9d998b40c6"

inherit autotools pkgconfig systemd

DEPENDS = "glib-2.0 systemd"
RDEPENDS:${PN} = "beaglev-network beaglev-rt-config"
EXTRA_OECONF = "--disable-staticbuild --disable-numa --disable-thermal --without-irqbalance-ui \
                --without-libcap-ng --with-systemd --with-pkgconfdir=${sysconfdir}/default"
SYSTEMD_SERVICE:${PN} = "irqbalance.service"

do_install:append() {
    rm -f ${D}${sysconfdir}/default/irqbalance.env
    install -d ${D}${systemd_system_unitdir}
    sed -e 's|@SBINDIR@|${sbindir}|g' -e 's|@LIBEXECDIR@|${libexecdir}|g' \
        ${UNPACKDIR}/irqbalance.service > ${D}${systemd_system_unitdir}/irqbalance.service
}
