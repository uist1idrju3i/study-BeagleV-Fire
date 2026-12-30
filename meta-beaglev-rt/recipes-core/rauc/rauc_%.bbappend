PACKAGECONFIG:append:class-target = " network streaming"
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append:beaglev-fire = " file://0001-signature-use-sha512-for-mldsa.patch"
