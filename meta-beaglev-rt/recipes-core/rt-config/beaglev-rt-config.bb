SUMMARY = "BeagleV-Fire real-time CPU and IRQ policy"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = " \
    file://20-housekeeping.conf \
    file://rt.slice \
    file://system-bvmaintenance.slice \
    file://90-bv-hardening.conf \
    file://91-bv-rt.conf \
    file://91-bv-memory.conf \
    file://20-bv-irqbalance.conf \
    file://10-bv-watchdog.conf \
    file://bv-boot-metrics \
"

inherit allarch

do_install() {
    for slice in system user; do
        install -D -m 0644 ${UNPACKDIR}/20-housekeeping.conf \
            ${D}${systemd_system_unitdir}/$slice.slice.d/20-housekeeping.conf
    done
    install -D -m 0644 ${UNPACKDIR}/rt.slice ${D}${systemd_system_unitdir}/rt.slice
    install -m 0644 ${UNPACKDIR}/system-bvmaintenance.slice ${D}${systemd_system_unitdir}/
    install -D -m 0644 ${UNPACKDIR}/20-bv-irqbalance.conf \
        ${D}${systemd_system_unitdir}/irqbalance.service.d/20-bv-irqbalance.conf
    for conf in 90-bv-hardening.conf 91-bv-rt.conf 91-bv-memory.conf; do
        install -D -m 0644 ${UNPACKDIR}/$conf ${D}${sysconfdir}/sysctl.d/$conf
    done
    install -D -m 0644 ${UNPACKDIR}/10-bv-watchdog.conf \
        ${D}${sysconfdir}/systemd/system.conf.d/10-bv-watchdog.conf
    install -D -m 0755 ${UNPACKDIR}/bv-boot-metrics ${D}${bindir}/bv-boot-metrics
}

FILES:${PN} += "${systemd_system_unitdir}"
