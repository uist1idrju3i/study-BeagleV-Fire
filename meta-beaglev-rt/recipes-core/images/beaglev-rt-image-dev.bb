require beaglev-rt-image.bb

SUMMARY = "BeagleV-Fire PREEMPT_RT development image"

IMAGE_INSTALL += "chronyc"

BV_DEV_SSH_PUBLIC_KEY := "${THISDIR}/../../../key/dev_ssh_ecdsa_p521.pub"
ROOTFS_POSTPROCESS_COMMAND:append = " bv_install_dev_ssh_key;"
do_rootfs[file-checksums] += "${BV_DEV_SSH_PUBLIC_KEY}:True"

bv_install_dev_ssh_key() {
    grep -Eq '^ecdsa-sha2-nistp521 [A-Za-z0-9+/=]+( [^[:cntrl:]]*)?$' "${BV_DEV_SSH_PUBLIC_KEY}" ||
        bbfatal "Generate the development SSH public key as described in key/README.md"
    [ "$(wc -l < "${BV_DEV_SSH_PUBLIC_KEY}")" -eq 1 ] ||
        bbfatal "Expected a single development SSH public key"
    install -D -m 0600 "${BV_DEV_SSH_PUBLIC_KEY}" "${IMAGE_ROOTFS}/home/beagle-admin/.ssh/authorized_keys"
    chmod 0700 "${IMAGE_ROOTFS}/home/beagle-admin/.ssh"
    owner=$(awk -F: '$1 == "beagle-admin" { print $3 ":" $4 }' "${IMAGE_ROOTFS}${sysconfdir}/passwd")
    [ -n "$owner" ] || bbfatal "Development SSH account is missing"
    chown -R "$owner" "${IMAGE_ROOTFS}/home/beagle-admin/.ssh"
}
