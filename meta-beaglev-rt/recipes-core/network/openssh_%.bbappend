FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append = " file://10-bv-ssh-data.conf file://10-bv-ssh-hostkeys.conf"

OPENSSH_HOST_KEY_DIR_READONLY_CONFIG = "/data/ssh"

do_install:append() {
    sed -i '/^[[:space:]]*Subsystem[[:space:]]\+sftp[[:space:]]/d' \
        ${D}${sysconfdir}/ssh/sshd_config ${D}${sysconfdir}/ssh/sshd_config_readonly
    sed -i 's/-t \$TYPE$/-t "$TYPE" -b 521/' ${D}${libexecdir}/${BPN}/sshd_check_keys
    if [ -f ${D}${systemd_system_unitdir}/sshd.service ]; then
        sed -i 's|^ExecStart=-|ExecStart=|' ${D}${systemd_system_unitdir}/sshd.service
    fi
    install -D -m 0644 ${UNPACKDIR}/10-bv-ssh-data.conf \
        ${D}${systemd_system_unitdir}/sshdgenkeys.service.d/10-bv-ssh-data.conf
    install -D -m 0644 ${UNPACKDIR}/10-bv-ssh-hostkeys.conf \
        ${D}${systemd_system_unitdir}/sshd.service.d/10-bv-ssh-hostkeys.conf
}
