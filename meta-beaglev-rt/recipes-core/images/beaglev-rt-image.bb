SUMMARY = "BeagleV-Fire PREEMPT_RT image"
LICENSE = "MIT"

inherit core-image extrausers
require ../storage/bv-ab-image.inc

IMAGE_FEATURES += "ssh-server-openssh"
NO_RECOMMENDATIONS = "1"
IMAGE_LINGUAS = ""
EXTRA_USERS_PARAMS = "usermod -L root; useradd -m -s /bin/sh -p '*' beagle-admin;"

IMAGE_INSTALL += " \
    beaglev-rt-config \
    beaglev-rt-led \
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
    os-release \
"
IMAGE_INSTALL:append = " libseccomp ncurses-terminfo-base"
