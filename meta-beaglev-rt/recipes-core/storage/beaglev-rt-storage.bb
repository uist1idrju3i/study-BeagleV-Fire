SUMMARY = "BeagleV-Fire data mount, persistent journal and swap"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://data.mount file://10-bv-persistent.conf file://10-bv-journal-data.conf file://bv-journal-tmpfiles.conf file://bv-zram.service file://bv-zram"
SRC_URI += "file://bv-btrfs-scrub.service file://bv-btrfs-scrub.timer file://fstrim.service file://fstrim.timer file://10-bv-fstrim-timer.conf file://10-bv-fstrim-data.conf"
SRC_URI += "file://10-bv-pstore-data.conf file://bv-pstore-count file://bv-pstore-retain.c"
SRC_URI += "file://bv-boot-health file://bv-boot-health.service file://bv-coredump.conf file://60-bv-emmc-scheduler.rules"
S = "${UNPACKDIR}"

inherit systemd

RDEPENDS:${PN} = "btrfs-tools util-linux-fstrim util-linux-mkswap util-linux-swaponoff busybox"
SYSTEMD_SERVICE:${PN} = "data.mount bv-zram.service bv-btrfs-scrub.timer bv-boot-health.service"
FILES:${PN} += "/data ${systemd_system_unitdir} ${nonarch_base_libdir}/udev/rules.d/60-bv-emmc-scheduler.rules ${libexecdir}/bv-pstore-count ${libexecdir}/bv-pstore-retain ${libexecdir}/bv-boot-health"

do_compile() {
    ${CC} ${CPPFLAGS} ${CFLAGS} ${LDFLAGS} "${UNPACKDIR}/bv-pstore-retain.c" -o bv-pstore-retain
}

do_install() {
    install -d "${D}/data" "${D}${systemd_system_unitdir}"
    install -m 0644 "${UNPACKDIR}/data.mount" "${D}${systemd_system_unitdir}/"
    install -D -m 0644 "${UNPACKDIR}/10-bv-persistent.conf" \
        "${D}${sysconfdir}/systemd/journald.conf.d/10-bv-persistent.conf"
    install -D -m 0644 "${UNPACKDIR}/bv-coredump.conf" \
        "${D}${sysconfdir}/systemd/coredump.conf.d/bv-coredump.conf"
    install -D -m 0755 "${UNPACKDIR}/bv-boot-health" "${D}${libexecdir}/bv-boot-health"
    sed -e 's|@BINDIR@|${bindir}|g' -e 's|@LIBEXECDIR@|${libexecdir}|g' "${UNPACKDIR}/bv-boot-health.service" \
        > "${D}${systemd_system_unitdir}/bv-boot-health.service"
    install -m 0644 "${UNPACKDIR}/bv-journal-tmpfiles.conf" "${D}${sysconfdir}/systemd/"
    install -d "${D}${systemd_system_unitdir}/systemd-journal-flush.service.d"
    sed -e 's|@BINDIR@|${bindir}|g' -e 's|@SYSCONFDIR@|${sysconfdir}|g' "${UNPACKDIR}/10-bv-journal-data.conf" \
        > "${D}${systemd_system_unitdir}/systemd-journal-flush.service.d/10-bv-journal-data.conf"
    install -d "${D}${systemd_system_unitdir}/systemd-pstore.service.d"
    install -D -m 0755 "${UNPACKDIR}/bv-pstore-count" "${D}${libexecdir}/bv-pstore-count"
    install -m 0755 "${B}/bv-pstore-retain" "${D}${libexecdir}/bv-pstore-retain"
    sed -e 's|@BASE_BINDIR@|${base_bindir}|g' -e 's|@LIBEXECDIR@|${libexecdir}|g' \
        -e 's|@SYSTEMD_LIBEXECDIR@|${systemd_unitdir}|g' "${UNPACKDIR}/10-bv-pstore-data.conf" \
        > "${D}${systemd_system_unitdir}/systemd-pstore.service.d/10-bv-pstore-data.conf"
    install -D -m 0755 "${UNPACKDIR}/bv-zram" "${D}${libexecdir}/bv-zram"
    sed 's|@LIBEXECDIR@|${libexecdir}|g' "${UNPACKDIR}/bv-zram.service"         > "${D}${systemd_system_unitdir}/bv-zram.service"
    sed 's|@BINDIR@|${bindir}|g' "${UNPACKDIR}/bv-btrfs-scrub.service" \
        > "${D}${systemd_system_unitdir}/bv-btrfs-scrub.service"
    install -m 0644 "${UNPACKDIR}/bv-btrfs-scrub.timer" "${D}${systemd_system_unitdir}/"
    install -m 0644 "${UNPACKDIR}/fstrim.timer" "${D}${systemd_system_unitdir}/"
    sed 's|@BASE_SBINDIR@|${base_sbindir}|g' "${UNPACKDIR}/fstrim.service" \
        > "${D}${systemd_system_unitdir}/fstrim.service"
    install -D -m 0644 "${UNPACKDIR}/10-bv-fstrim-timer.conf" \
        "${D}${systemd_system_unitdir}/fstrim.timer.d/10-bv-fstrim-timer.conf"
    install -d "${D}${systemd_system_unitdir}/fstrim.service.d" "${D}${systemd_system_unitdir}/timers.target.wants"
    sed 's|@BASE_SBINDIR@|${base_sbindir}|g' "${UNPACKDIR}/10-bv-fstrim-data.conf" \
        > "${D}${systemd_system_unitdir}/fstrim.service.d/10-bv-fstrim-data.conf"
    ln -s ../fstrim.timer "${D}${systemd_system_unitdir}/timers.target.wants/fstrim.timer"
    install -D -m 0644 "${UNPACKDIR}/60-bv-emmc-scheduler.rules" \
        "${D}${nonarch_base_libdir}/udev/rules.d/60-bv-emmc-scheduler.rules"
}
