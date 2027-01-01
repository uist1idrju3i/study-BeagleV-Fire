SUMMARY = "BeagleV-Fire dual-stack management network"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = " \
    file://10-bv-ethernet.network \
    file://10-bv-ethernet.link \
    file://70-bv-ethernet-irq.rules \
    file://bv-ethernet-irq \
    file://bv-ethernet-irq@.service \
    file://bv-firewall.nft \
    file://bv-firewall.service \
    file://bv-network-drops \
    file://bv-network-drops.service \
    file://bv-network-drops-policy.service \
    file://bv-network-drops.apparmor \
    file://bv-network-drops.timer \
    file://10-bv-firewall.conf \
    file://90-bv-resolved.conf \
    file://90-bv-hardening.conf \
"

inherit allarch systemd

RDEPENDS:${PN} = "systemd-networkd nftables unbound chrony openssh-sshd apparmor busybox"
SYSTEMD_SERVICE:${PN} = "bv-firewall.service bv-network-drops.timer"

do_install() {
    install -D -m 0644 ${UNPACKDIR}/10-bv-ethernet.network \
        ${D}${sysconfdir}/systemd/network/10-bv-ethernet.network
    install -D -m 0644 ${UNPACKDIR}/10-bv-ethernet.link \
        ${D}${sysconfdir}/systemd/network/10-bv-ethernet.link
    install -D -m 0644 ${UNPACKDIR}/70-bv-ethernet-irq.rules \
        ${D}${nonarch_base_libdir}/udev/rules.d/70-bv-ethernet-irq.rules
    install -D -m 0755 ${UNPACKDIR}/bv-ethernet-irq ${D}${libexecdir}/bv-ethernet-irq
    install -m 0755 ${UNPACKDIR}/bv-network-drops ${D}${libexecdir}/bv-network-drops
    install -D -m 0644 ${UNPACKDIR}/bv-firewall.nft ${D}${sysconfdir}/bv-firewall.nft
    install -D -m 0644 ${UNPACKDIR}/90-bv-resolved.conf \
        ${D}${sysconfdir}/systemd/resolved.conf.d/90-bv-resolved.conf
    install -D -m 0644 ${UNPACKDIR}/90-bv-hardening.conf \
        ${D}${sysconfdir}/ssh/sshd_config.d/90-bv-hardening.conf
    install -d ${D}${systemd_system_unitdir}
    sed 's|@LIBEXECDIR@|${libexecdir}|g' ${UNPACKDIR}/bv-ethernet-irq@.service \
        > ${D}${systemd_system_unitdir}/bv-ethernet-irq@.service
    sed -e 's|@BINDIR@|${bindir}|g' -e 's|@LIBEXECDIR@|${libexecdir}|g' ${UNPACKDIR}/bv-network-drops.service \
        > ${D}${systemd_system_unitdir}/bv-network-drops.service
    sed -e 's|@BASE_SBINDIR@|${base_sbindir}|g' -e 's|@DATADIR@|${datadir}|g' \
        ${UNPACKDIR}/bv-network-drops-policy.service \
        > ${D}${systemd_system_unitdir}/bv-network-drops-policy.service
    install -d ${D}${datadir}/beaglev-network
    sed 's|@LIBEXECDIR@|${libexecdir}|g' ${UNPACKDIR}/bv-network-drops.apparmor \
        > ${D}${datadir}/beaglev-network/bv-network-drops.apparmor
    install -m 0644 ${UNPACKDIR}/bv-network-drops.timer ${D}${systemd_system_unitdir}/
    sed -e 's|@SBINDIR@|${sbindir}|g' -e 's|@SYSCONFDIR@|${sysconfdir}|g' \
        ${UNPACKDIR}/bv-firewall.service > ${D}${systemd_system_unitdir}/bv-firewall.service
    for unit in systemd-networkd.service sshd.service; do
        install -D -m 0644 ${UNPACKDIR}/10-bv-firewall.conf \
            ${D}${systemd_system_unitdir}/$unit.d/10-bv-firewall.conf
    done
}

FILES:${PN} += "${nonarch_base_libdir}/udev/rules.d/70-bv-ethernet-irq.rules ${systemd_system_unitdir} ${datadir}/beaglev-network"
