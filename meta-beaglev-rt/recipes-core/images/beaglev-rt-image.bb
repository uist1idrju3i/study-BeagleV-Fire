SUMMARY = "BeagleV-Fire PREEMPT_RT image"
LICENSE = "MIT"

inherit core-image extrausers
require ../storage/bv-ab-image.inc

IMAGE_FEATURES += "ssh-server-openssh"
NO_RECOMMENDATIONS = "1"
IMAGE_LINGUAS = ""
EXTRA_USERS_PARAMS = "usermod -L root; useradd -m -s /bin/sh -p '*' beagle-admin;"

BV_SHARED_SSH_PUBLIC_KEY := "${THISDIR}/../../../key/dev_ssh_ecdsa_p521.pub"
ROOTFS_POSTPROCESS_COMMAND:append = " bv_install_shared_ssh_key;"
do_rootfs[file-checksums] += "${BV_SHARED_SSH_PUBLIC_KEY}:True"

IMAGE_INSTALL += " \
    auditd \
    beaglev-rt-apparmor \
    beaglev-rt-config \
    beaglev-rt-led \
    beaglev-rt-led-comparison \
    beaglev-rt-led-rust \
    beaglev-rt-storage \
    rauc \
    rauc-conf \
    rauc-service \
    beaglev-network \
    rt-tests \
    libgpiod \
    libgpiod-tools \
    nftables \
    unbound \
    chrony \
    openssh \
    irqbalance \
    tmux \
    mmc-utils \
    kexec \
    os-release \
"
IMAGE_INSTALL:append = " libseccomp ncurses-terminfo-base"

bv_install_shared_ssh_key() {
    grep -Eq '^ecdsa-sha2-nistp521 [A-Za-z0-9+/=]+( [^[:cntrl:]]*)?$' "${BV_SHARED_SSH_PUBLIC_KEY}" ||
        bbfatal "Generate the shared SSH public key as described in key/README.md"
    [ "$(wc -l < "${BV_SHARED_SSH_PUBLIC_KEY}")" -eq 1 ] ||
        bbfatal "Expected a single shared SSH public key"
    install -D -m 0600 "${BV_SHARED_SSH_PUBLIC_KEY}" "${IMAGE_ROOTFS}/home/beagle-admin/.ssh/authorized_keys"
    chmod 0700 "${IMAGE_ROOTFS}/home/beagle-admin/.ssh"
    owner=$(awk -F: '$1 == "beagle-admin" { print $3 ":" $4 }' "${IMAGE_ROOTFS}${sysconfdir}/passwd")
    [ -n "$owner" ] || bbfatal "SSH account is missing"
    chown -R "$owner" "${IMAGE_ROOTFS}/home/beagle-admin/.ssh"
}
