#!/usr/bin/env bash
set -euo pipefail

report_host_failure() {
    awk '
        /User namespaces are not usable by BitBake/ {
            print "BitBake host check: User namespaces are not usable by BitBake, possibly due to AppArmor."
            exit
        }
        /required tools \(as specified by HOSTTOOLS\) appear to be unavailable/ {
            print "BitBake host check: Required HOSTTOOLS are missing."
            exit
        }
        /Please use a locale setting which supports UTF-8|Please make sure locale .* is available/ {
            print "BitBake host check: A required UTF-8 locale is unavailable."
            exit
        }
    ' "$1" >&2
}

if [[ ${1:-} == --collect ]]; then
    image=$2
    out=$3
    capture() {
        local recipe=$1 name=$2 keys=$3
        if ! bitbake -e "$recipe" 2>"$out/$name.log" |
            awk -v keys="$keys" '$0 ~ ("^(export )?(" keys ")=")' >"$out/$name.env"; then
            printf 'Could not collect BitBake environment for %s\n' "$recipe" >&2
            exit 1
        fi
    }

    if ! bitbake -g "$image" >"$out/graph.log" 2>&1; then
        report_host_failure "$out/graph.log"
        printf 'Could not generate BitBake dependency graph for %s\n' "$image" >&2
        exit 1
    fi
    cp pn-buildlist task-depends.dot "$out/"
    capture "$image" image 'MACHINE|PN|PACKAGE_INSTALL|PACKAGE_INSTALL_ATTEMPTONLY|PACKAGE_EXCLUDE|NO_RECOMMENDATIONS|IMAGE_FSTYPES|IMAGE_BOOT_FILES|WIC_CREATE_EXTRA_ARGS|WKS_FILE|WKS_FILE_DEPENDS|IMAGE_FEATURES'
    capture virtual/kernel kernel 'MACHINE|DISTRO|KERNEL_PACKAGE_NAME|KERNEL_VERSION|LINUX_VERSION|FIT_KERNEL_COMP_ALG|FIT_KERNEL_COMP_ALG_EXTENSION'
    capture u-boot-mchp uboot 'MACHINE|PN|EXTRA_OEMAKE'
    capture linux-yocto-fitimage fit 'MACHINE|DISTRO|KERNEL_PACKAGE_NAME|PKGV|KERNEL_ARTIFACT_NAME|KERNEL_FIT_NAME|INITRAMFS_IMAGE|FIT_SUPPORTED_INITRAMFS_FSTYPES|FIT_HASH_ALG'
    capture systemd systemd 'MACHINE|PN|PACKAGECONFIG|RDEPENDS:systemd|CFLAGS|CXXFLAGS|CPPFLAGS|LDFLAGS|TARGET_LDFLAGS|TARGET_CC_ARCH|DISTRO_FEATURES|OPTLEVEL'
    for recipe in glibc busybox acl; do
        capture "$recipe" "$recipe" 'MACHINE|PN|CFLAGS|CXXFLAGS|CPPFLAGS|LDFLAGS|TARGET_LDFLAGS|TARGET_CC_ARCH|DISTRO_FEATURES|OPTLEVEL'
    done
    for recipe in nftables btrfs-tools dbus glib-2.0; do
        capture "$recipe" "$recipe" 'MACHINE|PN|PACKAGECONFIG|PTEST_ENABLED|GI_DATA_ENABLED|DISTRO_FEATURES'
    done
    capture apparmor apparmor 'MACHINE|PN|PACKAGECONFIG|SYSTEMD_AUTO_ENABLE'
    capture cryptsetup cryptsetup 'MACHINE|PN|PACKAGECONFIG'
    exit 0
fi

root=$(cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export KAS_CLONE_DEPTH=1
export KAS_WORK_DIR="$work"

for variant in dev release; do
    image=beaglev-rt-image
    if [[ $variant == dev ]]; then
        image+=-dev
    fi
    out="$work/$variant"
    mkdir "$out"
    printf -v collect 'bash %q --collect %q %q' "$root/scripts/check-product-build.sh" "$image" "$out"
    printf 'Checking BeagleV-Fire RT %s BitBake configuration\n' "$variant"
    if ! kas shell "kas/beaglev-fire-rt-$variant.yml" -c "$collect" >"$out/kas.log" 2>&1; then
        sed -n '/^Could not \(collect BitBake environment\|generate BitBake dependency graph\) for /p; /^BitBake host check: /p' "$out/kas.log"
        printf 'BitBake analysis failed for %s (raw logs withheld)\n' "$variant" >&2
        exit 1
    fi
    python3 scripts/check-image-packages.py graph "$variant" "$out/pn-buildlist"
    python3 scripts/check-storage-layout.py --image-env "$out/image.env"
    python3 scripts/check-fitimage-version.py --kernel-env "$out/kernel.env" --fitimage-env "$out/fit.env"
    python3 scripts/check-package-policy.py \
        --systemd-env "$out/systemd.env" --nftables-env "$out/nftables.env" \
        --btrfs-tools-env "$out/btrfs-tools.env" --dbus-env "$out/dbus.env" --glib-2.0-env "$out/glib-2.0.env" \
        --apparmor-env "$out/apparmor.env" --cryptsetup-env "$out/cryptsetup.env" --task-graph "$out/task-depends.dot"
    python3 scripts/check-build-hardening.py --env "$out/systemd.env" --uboot-env "$out/uboot.env" \
        --recipe-env glibc "$out/glibc.env" --recipe-env busybox "$out/busybox.env" --recipe-env acl "$out/acl.env"
done
python3 scripts/check-image-packages.py requests "$work/dev/image.env" "$work/release/image.env"
