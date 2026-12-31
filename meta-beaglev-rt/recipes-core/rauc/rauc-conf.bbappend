FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "file://system.conf file://fw_env.config file://10-bv-data.conf file://bv-rauc-mark-good file://bv-rauc-mark-good.service ${BV_RAUC_KEYRING_URI}"
BV_RAUC_KEYRING_URI ?= ""
BV_RAUC_KEYRING_URI[doc] = "file:// URI of the product's public RAUC CA PEM named keyring.pem"

inherit systemd

DEPENDS += "openssl-native"

RDEPENDS:${PN} += "ca-certificates beaglev-rt-storage coreutils libdevmapper util-linux-findmnt"
SYSTEMD_SERVICE:${PN} = "bv-rauc-mark-good.service"
FILES:${PN} += "${sysconfdir}/fw_env.config ${systemd_system_unitdir}/rauc.service.d ${libexecdir}/bv-rauc-mark-good"

do_install() {
    keyring="${UNPACKDIR}/keyring.pem"
    if [ ! -s "$keyring" ]; then
        # BitBake preserves the directory components of an absolute file:// URI
        # below UNPACKDIR.  The documented signing-directory URI therefore
        # unpacks to a nested path even though the certificate itself is the
        # same single keyring.pem input.  Accept that nested location only
        # when it is unambiguous.
        discovered=$(find "${UNPACKDIR}" -type f -name keyring.pem -print)
        [ -n "$discovered" ] || bbfatal "Set BV_RAUC_KEYRING_URI to the product CA PEM named keyring.pem"
        [ "$(printf '%s\n' "$discovered" | wc -l)" -eq 1 ] ||
            bbfatal "Multiple keyring.pem files were unpacked; set exactly one RAUC keyring URI"
        keyring="$discovered"
    fi
    grep -q '^-----BEGIN CERTIFICATE-----$' "$keyring" ||
        bbfatal "The RAUC keyring must contain a public CA certificate"
    if grep -q '^-----BEGIN .*PRIVATE KEY-----' "$keyring"; then
        bbfatal "Never include a private key in the RAUC keyring"
    fi
    LC_ALL=C openssl x509 -in "$keyring" -noout -text |
        grep -Eq '^[[:space:]]*Public Key Algorithm: ML-DSA-87$' ||
        bbfatal "The RAUC CA must use an ML-DSA-87 certificate"
    install -d "${D}${nonarch_libdir}/rauc" "${D}${sysconfdir}/rauc" "${D}${systemd_system_unitdir}/rauc.service.d"
    sed 's|@COMPATIBLE@|${BV_RAUC_COMPATIBLE}|g' "${UNPACKDIR}/system.conf"         > "${D}${nonarch_libdir}/rauc/system.conf"
    install -m 0644 "$keyring" "${D}${sysconfdir}/rauc/keyring.pem"
    install -m 0644 "${UNPACKDIR}/fw_env.config" "${D}${sysconfdir}/fw_env.config"
    install -m 0644 "${UNPACKDIR}/10-bv-data.conf" "${D}${systemd_system_unitdir}/rauc.service.d/"
    install -D -m 0755 "${UNPACKDIR}/bv-rauc-mark-good" "${D}${libexecdir}/bv-rauc-mark-good"
    sed 's|@LIBEXECDIR@|${libexecdir}|g' "${UNPACKDIR}/bv-rauc-mark-good.service" \
        > "${D}${systemd_system_unitdir}/bv-rauc-mark-good.service"
}
