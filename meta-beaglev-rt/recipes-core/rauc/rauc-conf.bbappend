FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "file://system.conf file://fw_env.config file://10-bv-data.conf ${BV_RAUC_KEYRING_URI}"
BV_RAUC_KEYRING_URI ?= ""
BV_RAUC_KEYRING_URI[doc] = "file:// URI of the product's public RAUC CA PEM named keyring.pem"

RDEPENDS:${PN} += "ca-certificates beaglev-rt-storage"
FILES:${PN} += "${sysconfdir}/fw_env.config ${systemd_system_unitdir}/rauc.service.d"

do_install() {
    [ -s "${UNPACKDIR}/keyring.pem" ] || bbfatal "Set BV_RAUC_KEYRING_URI to the product CA PEM named keyring.pem"
    grep -q '^-----BEGIN CERTIFICATE-----$' "${UNPACKDIR}/keyring.pem" ||
        bbfatal "The RAUC keyring must contain a public CA certificate"
    if grep -q '^-----BEGIN .*PRIVATE KEY-----' "${UNPACKDIR}/keyring.pem"; then
        bbfatal "Never include a private key in the RAUC keyring"
    fi
    install -d "${D}${nonarch_libdir}/rauc" "${D}${sysconfdir}/rauc" "${D}${systemd_system_unitdir}/rauc.service.d"
    sed 's|@COMPATIBLE@|${BV_RAUC_COMPATIBLE}|g' "${UNPACKDIR}/system.conf"         > "${D}${nonarch_libdir}/rauc/system.conf"
    install -m 0644 "${UNPACKDIR}/keyring.pem" "${D}${sysconfdir}/rauc/keyring.pem"
    install -m 0644 "${UNPACKDIR}/fw_env.config" "${D}${sysconfdir}/fw_env.config"
    install -m 0644 "${UNPACKDIR}/10-bv-data.conf" "${D}${systemd_system_unitdir}/rauc.service.d/"
}
