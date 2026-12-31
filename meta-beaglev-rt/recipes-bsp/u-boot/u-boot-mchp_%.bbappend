FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append:beaglev-fire = " file://bv-ab-env.cfg file://bv-hardening.cfg file://0001-riscv-dts-beaglev-fire-expose-high-memory.patch"
EXTRA_OEMAKE:append:beaglev-fire = " KCFLAGS='-mtune=sifive-5-series -ftrivial-auto-var-init=zero -fzero-call-used-regs=used-gpr -fstrict-flex-arrays=3 -fharden-compares -fharden-conditional-branches'"
