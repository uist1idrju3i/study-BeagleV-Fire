# The upstream AppArmor profiles install is a broad desktop/server example
# set.  BeagleV-Fire only uses the small product-specific policies loaded by
# beaglev-rt-apparmor and bv-network-drops; shipping and compiling every
# upstream example profile needlessly slows boot and consumes kernel policy
# memory.  Keep support directories such as abi/, abstractions/, local/ and
# tunables/, which are required to parse the product policies.
do_install:append() {
    find "${D}${sysconfdir}/apparmor.d" -mindepth 1 -maxdepth 1 -type f -delete
    rm -rf "${D}${datadir}/apparmor/extra-profiles" "${D}${sysconfdir}/apparmor.d/apache2.d"
}
