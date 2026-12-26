PACKAGECONFIG:remove = "hostkey-ed25519 hostkey-rsa systemd-sshd-service-mode"
PACKAGECONFIG:append = " hostkey-ecdsa systemd-sshd-socket-mode"

do_install:append() {
    sed -i 's/-t \$TYPE$/-t "$TYPE" -b 521/' ${D}${libexecdir}/${BPN}/sshd_check_keys
}
