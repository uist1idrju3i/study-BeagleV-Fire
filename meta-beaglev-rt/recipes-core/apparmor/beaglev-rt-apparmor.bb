SUMMARY = "AppArmor profiles for BeagleV-Fire RT services"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://bv-applications.apparmor file://bv-application-policy.service"

inherit allarch

RDEPENDS:${PN} = "apparmor"

do_install() {
    install -d "${D}${datadir}/beaglev-apparmor" "${D}${systemd_system_unitdir}"
    sed -e 's|@LIBEXECDIR@|${libexecdir}|g' -e 's|@BINDIR@|${bindir}|g' -e 's|@SBINDIR@|${sbindir}|g' \
        "${UNPACKDIR}/bv-applications.apparmor" > "${D}${datadir}/beaglev-apparmor/bv-applications.apparmor"
    sed -e 's|@BASE_SBINDIR@|${base_sbindir}|g' -e 's|@DATADIR@|${datadir}|g' \
        "${UNPACKDIR}/bv-application-policy.service" > "${D}${systemd_system_unitdir}/bv-application-policy.service"

    for unit in bv-boot-health beaglev-rt-led sshd rauc unbound chronyd; do
        install -d "${D}${systemd_system_unitdir}/$unit.service.d"
        printf '%s\n' '[Unit]' 'Requires=bv-application-policy.service' 'After=bv-application-policy.service' \
            '' '[Service]' "AppArmorProfile=$unit" \
            > "${D}${systemd_system_unitdir}/$unit.service.d/30-bv-apparmor.conf"
    done
}

FILES:${PN} += "${datadir}/beaglev-apparmor ${systemd_system_unitdir}"
