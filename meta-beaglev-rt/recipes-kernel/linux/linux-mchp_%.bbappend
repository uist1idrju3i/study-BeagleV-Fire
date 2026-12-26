FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append:beaglev-fire = " file://bv-rt.cfg file://bv-peripherals.cfg file://bv-hardening.cfg"
