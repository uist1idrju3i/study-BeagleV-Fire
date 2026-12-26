SUMMARY = "BeagleV-Fire PREEMPT_RT image"
LICENSE = "MIT"

inherit core-image extrausers

IMAGE_FEATURES += "ssh-server-openssh"
EXTRA_USERS_PARAMS = "usermod -L root; useradd -m -s /bin/sh -p '*' beagle-admin;"

IMAGE_INSTALL += " \
    beaglev-rt-config \
    beaglev-rt-led \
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
