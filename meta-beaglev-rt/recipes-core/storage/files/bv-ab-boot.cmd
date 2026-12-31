if test -z "${BOOT_ORDER}"; then setenv BOOT_ORDER "A B"; fi
if test -z "${BOOT_A_LEFT}"; then setenv BOOT_A_LEFT 3; fi
if test -z "${BOOT_B_LEFT}"; then setenv BOOT_B_LEFT 3; fi

setenv bv_baseargs "${bootargs}"
setenv bv_fitaddr 0x90000000
for slot in ${BOOT_ORDER}; do
    setenv bv_part
    if test "${slot}" = A && test "${BOOT_A_LEFT}" -gt 0; then
        setexpr BOOT_A_LEFT ${BOOT_A_LEFT} - 1
        setenv bv_part 4
    elif test "${slot}" = B && test "${BOOT_B_LEFT}" -gt 0; then
        setexpr BOOT_B_LEFT ${BOOT_B_LEFT} - 1
        setenv bv_part 7
    fi
    if test -n "${bv_part}"; then
        setenv bootargs "${bv_baseargs}"
        if saveenv; then
            setexpr bv_rootpart ${bv_part} + 1
            setexpr bv_hashpart ${bv_part} + 2
            if part uuid mmc 0:${bv_rootpart} bv_root && part uuid mmc 0:${bv_hashpart} bv_hash &&
               part start mmc 0 ${bv_part} bv_start && part size mmc 0 ${bv_part} bv_size &&
               test "${bv_size}" = 20000 && mmc read ${bv_fitaddr} ${bv_start} ${bv_size} &&
               fdt addr ${bv_fitaddr} && fdt get value bv_roothash / bv,root-hash; then
                setenv bootargs "${bv_baseargs} ro panic=60 quiet earlycon printk.time=1 swiotlb=16384 init_fatal_reboot=1 systemd.show_status=auto rd.udev.log_level=3 systemd.ssh_auto=0 rauc.slot=${slot} bv.root=${bv_root} bv.hash=${bv_hash} bv.roothash=${bv_roothash}"
                if bootm start ${bv_fitaddr} && bootm loados && bootm ramdisk && bootm prep; then
                    run design_overlays
                    bootm go
                fi
            fi
        else
            echo "Cannot save A/B boot attempt"
            exit 1
        fi
    fi
done
echo "No bootable BeagleV-Fire A/B slot"
exit 1
