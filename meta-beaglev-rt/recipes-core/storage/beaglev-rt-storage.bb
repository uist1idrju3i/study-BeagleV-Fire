SUMMARY = "BeagleV-Fire data mount and volatile logging and swap"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://data.mount file://10-bv-volatile.conf file://bv-zram.service file://bv-zram"
S = "${UNPACKDIR}"

inherit allarch systemd

RDEPENDS:${PN} = "util-linux-mkswap util-linux-swaponoff"
SYSTEMD_SERVICE:${PN} = "data.mount bv-zram.service"
FILES:${PN} += "/data ${systemd_system_unitdir}"

do_install() {
    install -d "${D}/data" "${D}${systemd_system_unitdir}"
    install -m 0644 "${UNPACKDIR}/data.mount" "${D}${systemd_system_unitdir}/"
    install -D -m 0644 "${UNPACKDIR}/10-bv-volatile.conf"         "${D}${sysconfdir}/systemd/journald.conf.d/10-bv-volatile.conf"
    install -D -m 0755 "${UNPACKDIR}/bv-zram" "${D}${libexecdir}/bv-zram"
    sed 's|@LIBEXECDIR@|${libexecdir}|g' "${UNPACKDIR}/bv-zram.service"         > "${D}${systemd_system_unitdir}/bv-zram.service"
}
