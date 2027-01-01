#!/usr/bin/env python3

import argparse
from configparser import ConfigParser
from pathlib import Path
import re
import shlex
import sys

from bv_emmc import HSS_TYPE, LAYOUT, MIN_DISK, MIN_TAIL, MIB, SECTOR, layout, need, read_gpt

LAYER = Path(__file__).resolve().parent.parent / "meta-beaglev-rt"
STORAGE = LAYER / "recipes-core/storage"
RAUC = LAYER / "recipes-core/rauc"


def check_kernel_compression(kernel):
    for symbol in ("SQUASHFS_LZ4", "BLK_DEV_INITRD", "RD_LZ4", "BTRFS_FS",
                   "ZRAM_BACKEND_ZSTD", "ZRAM_DEF_COMP_ZSTD"):
        need(f"CONFIG_{symbol}=y" in kernel and f"# CONFIG_{symbol} is not set" not in kernel,
             f"CONFIG_{symbol} must be enabled")
    for symbol in ("SQUASHFS_ZLIB", "SQUASHFS_LZO", "SQUASHFS_XZ", "SQUASHFS_ZSTD",
                   "RD_GZIP", "RD_BZIP2", "RD_LZMA", "RD_XZ", "RD_LZO", "RD_ZSTD"):
        need(f"# CONFIG_{symbol} is not set" in kernel and
             not any(line.startswith(f"CONFIG_{symbol}=") for line in kernel),
             f"CONFIG_{symbol} must be explicitly disabled")


def check():
    image = (STORAGE / "bv-ab-image.inc").read_text().splitlines()
    need(any(line.startswith('WKS_FILE_DEPENDS:append = "') and
             "btrfs-tools-native" in line.split('"')[1].split() for line in image),
         "missing Wic native Btrfs tools dependency")
    need(any(line.startswith('EXTRA_IMAGECMD:squashfs-lz4 = "-Xhc${@')
             and "if d.getVar('BV_SQUASHFS_SORT_INPUT') else ''" in line for line in image),
         "SquashFS must use LZ4 high compression and preserve optional sorting")
    need('BV_SQUASHFS_READ_ORDER_DEFAULT := "${THISDIR}/../../files/bv-emmc-read-order"' in image
         and 'BV_SQUASHFS_READ_ORDER ?= "${BV_SQUASHFS_READ_ORDER_DEFAULT}"' in image
         and (LAYER / "files/bv-emmc-read-order").is_file()
         and (LAYER / "scripts/bv-squashfs-sort.py").is_file(),
         "the image must default to the layer's SquashFS boot read order")
    kernel = (STORAGE / "files/bv-storage.cfg").read_text().splitlines()
    check_kernel_compression(kernel)
    need({"CONFIG_SQUASHFS_FILE_DIRECT=y", "CONFIG_SQUASHFS_DECOMP_MULTI_PERCPU=y",
          "CONFIG_SQUASHFS_COMPILE_DECOMP_MULTI_PERCPU=y"} <= set(kernel),
         "SquashFS must decompress directly into page cache with per-CPU workers")
    zram = (STORAGE / "files/bv-zram").read_text()
    need("/proc/meminfo" in zram and "MemTotal:" in zram and "$2 * 512" in zram,
         "zram must size itself to half the kernel's usable RAM")
    need("CONFIG_BTRFS_FS_POSIX_ACL=y" in kernel, "Btrfs must support POSIX ACLs for persistent journals")
    initramfs = (LAYER / "recipes-core/images/beaglev-verity-initramfs.bb").read_text().splitlines()
    need({'IMAGE_FSTYPES = "cpio.lz4"',
          'CONVERSION_CMD:lz4 = "lz4 -f -12 -z -l ${IMAGE_NAME}.${type} ${IMAGE_NAME}.${type}.lz4"'} <= set(initramfs),
         "initramfs must use legacy LZ4 at level 12")
    fit = (LAYER / "recipes-kernel/linux/linux-yocto-fitimage.bbappend").read_text().splitlines()
    need({'INITRAMFS_IMAGE:beaglev-fire = "beaglev-verity-initramfs"',
          'FIT_SUPPORTED_INITRAMFS_FSTYPES:beaglev-fire = "cpio.lz4"'} <= set(fit),
         "BeagleV-Fire FIT must use the LZ4 initramfs without falling back to stale archives")
    wks = STORAGE / "wic/beaglev-fire-emmc-ab.wks.in"
    partitions = []
    cursor = 34 * SECTOR
    commands = [shlex.split(line, comments=True) for line in wks.read_text().splitlines()]
    need(commands[-1] == ["bootloader", "--ptable", "gpt"], "Wic must create GPT")
    for tokens in (tokens for tokens in commands[:-1] if tokens):
        need(tokens[0] == "part", "unexpected Wic directive")
        args = {}
        it = iter(tokens[1:])
        for token in it:
            if token.startswith("--"):
                key, delim, value = token[2:].partition("=")
                if key != "active":
                    args[key] = value if delim else next(it)
        align = int(args.get("align", "1")) * 1024
        cursor = (cursor + align - 1) // align * align
        if "offset" in args:
            offset = int(args["offset"].removesuffix("M")) * MIB
            need(offset >= cursor, "overlapping Wic offset")
            cursor = offset
        name = args["part-name"]
        if name.startswith(("bv-boot-", "bv-root-", "bv-verity-")):
            role = name.rsplit("-", 2)[1]
            artifact = "rootfs" if role == "root" else role
            need(args.get("sourceparams") == f"file=${{IMGDEPLOYDIR}}/${{IMAGE_LINK_NAME}}.slot/{artifact}.img",
                 f"{name}: Wic must consume the verified {artifact} artifact")
        size = int(args["fixed-size"].removesuffix("M"))
        need(cursor % MIB == 0, f"unexpected alignment: {name}")
        if name == "bv-hss":
            need(args.get("part-type", "").lower() == HSS_TYPE, "wrong HSS GUID")
        if name == "bv-data":
            need("/data" in tokens and args["fstype"] == "btrfs"
                 and args.get("mkfs-extraopts") == "--checksum xxhash",
                 "Btrfs /data must use xxhash")
        partitions.append((name, cursor // MIB, size))
        cursor += size * MIB
    need(tuple(partitions) == LAYOUT, "Wic geometry differs from the provisioner")
    boot = (STORAGE / "files/bv-ab-boot.cmd").read_text()
    product = (LAYER.parent / "kas/product/beaglev-fire-rt.yml").read_text()
    need('FIT_ADDRESS_CELLS:beaglev-fire = "2"' in product and
         'UBOOT_ENTRYPOINT:beaglev-fire = "0x10 0x22000000"' in product and
         'UBOOT_LOADADDRESS:beaglev-fire = "0x10 0x22000000"' in product,
         "the hardened kernel must load inside the contiguous high cached DDR window")
    need("setenv bv_fitaddr 0x90000000" in boot,
         "FIT staging must remain compatible with existing boot scripts and stay clear of kernel decompression")
    uboot = (LAYER / "recipes-bsp/u-boot/u-boot-mchp_%.bbappend").read_text()
    need("0001-riscv-dts-beaglev-fire-expose-high-memory.patch" in uboot and
         (LAYER / "recipes-bsp/u-boot/files/0001-riscv-dts-beaglev-fire-expose-high-memory.patch").is_file(),
         "U-Boot must expose the high cached DDR bank to bootm")
    slot_args = next((line for line in boot.splitlines()
                      if "setenv bootargs" in line and "rauc.slot=" in line), "")
    need({"ro", "panic=60", "quiet", "earlycon", "printk.time=1", "swiotlb=16384",
          "init_fatal_reboot=1", "systemd.show_status=auto", "rd.udev.log_level=3",
          "systemd.ssh_auto=0", "rauc.slot=${slot}", "bv.root=${bv_root}",
          "bv.hash=${bv_hash}", "bv.roothash=${bv_roothash}"} <= set(slot_args.replace('"', "").split()),
         "A/B boot arguments must preserve slot verification and product parameters")
    need(MIN_DISK - 33 * SECTOR - cursor >= MIN_TAIL, "Wic exhausts minimum eMMC tail")
    slots = {name: size * MIB for name, _, size in partitions}
    slot_recipe = (STORAGE / "files/bv-slot.py").read_text()
    bundle = (RAUC / "beaglev-rt-bundle.bb").read_text()
    init = (STORAGE / "files/bv-verity-init").read_text()
    need("mount --make-rprivate /" in init,
         "initramfs mount propagation must use the BusyBox/util-linux compatible form")
    for letter in ("a", "b"):
        for artifact, part, limit in (("boot", "boot", "HASH_SIZE"), ("rootfs", "root", "ROOT_SIZE"),
                                      ("verity", "verity", "HASH_SIZE")):
            need(f"{limit} = {slots[f'bv-{part}-{letter}'] // MIB} * 1024**2" in slot_recipe,
                 f"{artifact} must fit its slot")
            need(f".slot/{artifact}.img" in bundle, f"RAUC must consume the verified {artifact} artifact")
    need('--mksquashfs-args="-comp lz4"' in bundle,
         "RAUC bundle SquashFS must use the product kernel's only enabled compressor")
    need('"--fec-roots=24"' in slot_recipe
         and '--fec-device="$rootdev" --fec-offset="$fec_offset" --fec-roots=24' in init,
         "image generation and initramfs must use matching FEC settings")

    journal = ConfigParser()
    data_mount = ConfigParser()
    data_mount.read(STORAGE / "files/data.mount")
    data = data_mount["Mount"]
    need(data["What"] == "/dev/disk/by-partlabel/bv-data" and data["Where"] == "/data"
         and 'blkid -c /dev/null -t PARTLABEL=bv-data -o device' in init
         and f'mount -t {data["Type"]} -o {data["Options"]} "$datadev" /newroot/data' in init,
         "initramfs must mount the same persistent data filesystem as systemd")
    need(init.index(" /newroot/data ||") < init.index("\npersist_machine_id /newroot\n")
         < init.index("\nexec switch_root /newroot /sbin/init"),
         "verified boot must bind the persistent machine ID before switch_root")
    journal.read(STORAGE / "files/10-bv-persistent.conf")
    need(journal["Journal"]["Storage"] == "persistent"
         and journal["Journal"]["SystemMaxUse"] == "128M"
         and journal["Journal"]["SystemMaxFileSize"] == "16M"
         and journal["Journal"]["SystemKeepFree"] == "512M"
         and journal["Journal"]["MaxRetentionSec"] == "7day"
         and journal["Journal"]["RuntimeMaxUse"] == "32M"
         and journal["Journal"].getboolean("Compress")
         and journal["Journal"]["SyncIntervalSec"] == "5m", "unexpected journal policy")
    coredump = ConfigParser()
    coredump.read(STORAGE / "files/bv-coredump.conf")
    core = coredump["Coredump"]
    need(core["Storage"] == "external" and core.getboolean("Compress")
         and core["ProcessSizeMax"] == core["MaxUse"] == core["KeepFree"] == "64M"
         and core["ExternalSizeMax"] == "32M", "unexpected compressed coredump budget")
    flush = ConfigParser()
    flush.read(STORAGE / "files/10-bv-journal-data.conf")
    need(set(flush["Unit"]["RequiresMountsFor"].split()) >= {"/data", "/var/volatile"}
         and "systemd-tmpfiles --create" in flush["Service"]["ExecStartPre"],
         "journal flush must prepare its persistent path after the mounts")
    fstrim_service = set((STORAGE / "files/fstrim.service").read_text().splitlines())
    fstrim_timer = set((STORAGE / "files/fstrim.timer").read_text().splitlines())
    need({"Type=oneshot", "ExecStart=@BASE_SBINDIR@/fstrim --verbose /data",
          "PrivateNetwork=yes", "MemoryDenyWriteExecute=yes",
          "SystemCallFilter=@default @file-system @basic-io @system-service"} <= fstrim_service,
         "fstrim service body must be packaged with upstream-style hardening")
    need({"OnCalendar=weekly", "WantedBy=timers.target"} <= fstrim_timer,
         "fstrim timer body must be packaged with the storage policy")
    for name, command in (
        ("bv-btrfs-scrub.service", "ExecStart=@BINDIR@/btrfs scrub start -B /data"),
        ("10-bv-fstrim-data.conf", "ExecStart=@BASE_SBINDIR@/fstrim --verbose /data"),
    ):
        unit = set((STORAGE / "files" / name).read_text().splitlines())
        need({command, "RequiresMountsFor=/data", "ConditionPathIsMountPoint=/data", "Slice=system-bvmaintenance.slice",
              "CPUAffinity=0 1", "CPUWeight=1", "CPUSchedulingPolicy=idle", "Nice=19",
              "IOSchedulingClass=idle", "IOWeight=1", "OOMScoreAdjust=1000", "MemoryHigh=32M", "MemoryMax=64M",
              "TasksMax=16", "NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=yes",
              "ProtectKernelTunables=yes", "ProtectKernelModules=yes", "ProtectKernelLogs=yes",
              "ProtectControlGroups=yes", "ReadWritePaths=/data"} <= unit,
             f"{name}: maintenance must be low-priority and confined to the data mount")
        if name == "bv-btrfs-scrub.service":
            need("StateDirectory=btrfs" in unit, "scrub needs writable state for status and progress")
    pstore = (STORAGE / "files/10-bv-pstore-data.conf").read_text().splitlines()
    boot_health = (STORAGE / "files/bv-boot-health.service").read_text().splitlines()
    need({"PrivateIPC=yes", "RestrictRealtime=yes",
           "ExecStart=-@BINDIR@/busybox.nosuid sh @LIBEXECDIR@/bv-boot-health"} <= set(boot_health),
         "boot health must use the non-interactive BusyBox shell and must not share IPC or raise itself to realtime priority")
    for name, unit in (("pstore", pstore), ("boot health", boot_health)):
        need({"CPUAffinity=0 1", "Nice=19", "IOSchedulingClass=best-effort", "IOSchedulingPriority=7"} <= set(unit)
             and not {"CPUSchedulingPolicy=idle", "IOSchedulingClass=idle", "OOMScoreAdjust=1000",
                      "Slice=system-bvmaintenance.slice"}.intersection(unit),
             f"{name}: use low priority without idle-only scheduling or early OOM selection")
    need("ExecStartPre=-@LIBEXECDIR@/bv-pstore-count /sys/fs/pstore" in pstore,
         "pstore must count entries before archival without blocking recovery on count failure")
    prepare = "ExecStartPre=-@LIBEXECDIR@/bv-pstore-retain --prepare /sys/fs/pstore /data/pstore"
    archive = "ExecStart=@SYSTEMD_LIBEXECDIR@/systemd-pstore /sys/fs/pstore /data/pstore"
    prune = "ExecStartPost=@LIBEXECDIR@/bv-pstore-retain /data/pstore"
    need({"ConditionDirectoryNotEmpty=", "ConditionPathIsMountPoint=/data",
          "ConditionVirtualization=!container", prepare, archive, prune} <= set(pstore),
         "pstore must reserve archive headroom and enforce retention even without new records")
    need(pstore.index("ExecStartPre=-@LIBEXECDIR@/bv-pstore-count /sys/fs/pstore")
         < pstore.index(prepare) < pstore.index(archive) < pstore.index(prune),
         "pstore must count, prepare, archive, then enforce the final cap")

    conf = ConfigParser()
    conf.read(RAUC / "files/system.conf")
    for index, letter in enumerate(("a", "b")):
        root = f"rootfs.{index}"
        need(conf[f"slot.{root}"]["bootname"] == letter.upper(), "inconsistent RAUC boot name")
        for slot, label in (("rootfs", "root"), ("boot", "boot"), ("verity", "verity")):
            section = conf[f"slot.{slot}.{index}"]
            need(section["device"] == f"/dev/disk/by-partlabel/bv-{label}-{letter}" and
                 section["type"] == "raw" and (slot == "rootfs" or section["parent"] == root),
                 "inconsistent RAUC slot")
    need(conf["system"]["bootloader"] == "uboot" and conf["system"]["bundle-formats"] == "verity"
         and conf["streaming"]["tls-ca"] == "/etc/ssl/certs/ca-certificates.crt",
         "missing RAUC U-Boot or streaming trust configuration")
    need(conf["system"].getint("boot-attempts") == 3
         and conf["system"].getint("boot-attempts-primary") == 3
         and conf["system"].getboolean("activate-installed"), "inconsistent RAUC boot attempt policy")

    cms_patch = "0001-signature-use-sha512-for-mldsa.patch"
    for recipe in ("rauc_%.bbappend", "rauc-native_%.bbappend"):
        need(f"file://{cms_patch}" in (RAUC / recipe).read_text(),
             f"{recipe}: missing RAUC CMS digest policy")
    need("EVP_sha512()" in (RAUC / "files" / cms_patch).read_text(),
         "RAUC must use SHA-512 for ML-DSA CMS signing")
    for recipe in ("rauc-conf.bbappend", "beaglev-rt-bundle.bb"):
        need("Public Key Algorithm: ML-DSA-87" in (RAUC / recipe).read_text(),
             f"{recipe}: missing RAUC certificate algorithm check")

    key_readme = (LAYER.parent / "key/README.md").read_text()
    need(not any(line.strip() == "extendedKeyUsage=codeSigning" for line in key_readme.splitlines())
         and "unsuitable certificate purpose" in key_readme,
         "RAUC signer certificate instructions must avoid a code-signing-only EKU")

    fwenv = (RAUC / "files/fw_env.config").read_text().splitlines()
    ub = LAYER / "recipes-bsp/u-boot/files/bv-ab-env.cfg"
    config = dict(line.split("=", 1) for line in ub.read_text().splitlines() if line.startswith("CONFIG_"))
    need(config.get("CONFIG_SYS_BOOTM_LEN") == "0x8000000", "U-Boot must allow the hardened kernel image size")
    for line, setting in zip(fwenv, ("CONFIG_ENV_OFFSET", "CONFIG_ENV_OFFSET_REDUND"), strict=True):
        dev, offset, size = line.split()
        need(dev == "/dev/disk/by-partlabel/bv-env" and
             int(config[setting], 0) == 80 * MIB + int(offset, 0) and
             int(config["CONFIG_ENV_SIZE"], 0) == int(size, 0) and
             int(offset, 0) + int(size, 0) <= 4 * MIB, "U-Boot env offset/size mismatch")


def check_image_env(path):
    settings = dict(re.findall(r'^(?:export )?([\w:-]+)="([^"\n]*)"$', path.read_text(), re.MULTILINE))
    need(settings.get("MACHINE") == "beaglev-fire" and
         settings.get("PN") in {"beaglev-rt-image-dev", "beaglev-rt-image"},
         "expected a BeagleV-Fire RT image environment")
    need(settings.get("WKS_FILE") == "beaglev-fire-emmc-ab.wks.in", "unexpected effective Wic layout")
    for name, required in (
        ("IMAGE_FSTYPES", {"squashfs-lz4", "wic", "wic.bmap"}),
        ("IMAGE_BOOT_FILES", {"bv-ab-boot.scr;boot.scr"}),
        ("WKS_FILE_DEPENDS", {"btrfs-tools-native"}),
        ("WIC_CREATE_EXTRA_ARGS", {"--no-fstab-update"}),
        ("IMAGE_FEATURES", {"read-only-rootfs"}),
    ):
        need(required <= set(settings.get(name, "").split()), f"{name}: missing {', '.join(sorted(required))}")
    print("Storage layout: resolved RT image formats and Wic settings passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, help="also validate a generated uncompressed Wic image")
    parser.add_argument("--image-env", type=Path, help="also validate a BitBake RT image environment")
    args = parser.parse_args()
    try:
        check()
        if args.image_env:
            check_image_env(args.image_env)
        if args.image:
            layout(read_gpt(str(args.image.resolve())), args.image.stat().st_size)
            print("Storage layout: generated Wic GPT verified")
    except (OSError, KeyError, ValueError) as error:
        sys.exit(f"Storage layout: {error}")
    print("Storage layout: GPT A/B, U-Boot env, RAUC, verity FEC, persistent journal, Btrfs, and >=512 MiB free tail passed")
