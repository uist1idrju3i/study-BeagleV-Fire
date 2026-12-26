require beaglev-rt-image.bb

SUMMARY = "BeagleV-Fire Space Grade Linux PREEMPT_RT image"

inherit_defer ${@'sgl-image-common' if d.getVar('DISTRO') == 'sgl' else ''}

COMPATIBLE_MACHINE = "^$"
COMPATIBLE_MACHINE:sgl = "^beaglev-fire$"

IMAGE_FEATURES:remove = "debug-tweaks allow-empty-password allow-root-login empty-root-password post-install-logging package-management zeroconf-networking"
IMAGE_INSTALL:remove = "tmux"
IMAGE_INSTALL:append = " auditd"
