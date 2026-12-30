SRC_URI += "file://beaglev-rt-led.service"

inherit systemd

RDEPENDS:${PN} += "beaglev-rt-led"

SYSTEMD_AUTO_ENABLE = "enable"

bv_install_comparison_unit() {
    variant=$1
    args=$2
    install -d "${D}${systemd_system_unitdir}"
    sed -e "s|Description=.*|Description=BeagleV-Fire 100 ms RT LED comparison ($variant)|" \
        -e "s|^ExecStart=.*|ExecStart=${bindir}/$variant --chip /dev/bv_rt_led_gpio$args|" \
        -e '/^CPUAffinity=/a AllowedCPUs=0-2' \
        -e "s|^RuntimeDirectory=.*|RuntimeDirectory=$variant|" \
        "${UNPACKDIR}/beaglev-rt-led.service" > "${D}${systemd_system_unitdir}/$variant.service"
}
