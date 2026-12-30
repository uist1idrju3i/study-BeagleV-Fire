#!/usr/bin/env python3

from copy import deepcopy
import hashlib
import os
from pathlib import Path
import runpy
import stat
import struct
from subprocess import CalledProcessError, run
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import zlib
from unittest.mock import patch

from bv_emmc import HSS_TYPE, LAYOUT, MIB, MIN_TAIL, SECTOR, bmap_holes, discard_extent, layout, provision, target_info
from bv_emmc import main, verify_backup_gpt, verify_cid

CAPACITY = 15_750_000_128
NODE = "/dev/mmcblk0"
DEVICE_ID = "179:0"
CID = "0123456789abcdef0123456789abcdef"


def gpt(capacity):
    return {
        "label": "gpt", "unit": "sectors", "sectorsize": SECTOR,
        "lastlba": capacity // SECTOR - 34,
        "partitions": [
            {"name": name, "start": start * MIB // SECTOR,
             "size": size * MIB // SECTOR, "type": HSS_TYPE if name == "bv-hss" else "linux"}
            for name, start, size in LAYOUT
        ],
    }


def bmap_fixture(image, bmap):
    block = 4096
    image.write_bytes(b"x" * block + b"\0" * (block + SECTOR))
    checksum = hashlib.sha256(b"x" * block).hexdigest()
    contents = f"""<bmap version="2.0">
    <ImageSize>{image.stat().st_size}</ImageSize>
    <BlockSize>{block}</BlockSize>
    <BlocksCount>3</BlocksCount>
    <MappedBlocksCount>1</MappedBlocksCount>
    <ChecksumType>sha256</ChecksumType>
    <BmapFileChecksum>{'0' * 64}</BmapFileChecksum>
    <BlockMap><Range chksum="{checksum}">0</Range></BlockMap>
    </bmap>""".encode()
    bmap.write_bytes(contents.replace(b"0" * 64, hashlib.sha256(contents).hexdigest().encode(), 1))


class LayoutTest(unittest.TestCase):
    def test_gpt_and_discard_keep_backup(self):
        start, end = layout(gpt(CAPACITY), CAPACITY, MIN_TAIL)
        offset, length = discard_extent(start, end, MIB)
        self.assertGreaterEqual(offset, start)
        self.assertLessEqual(offset + length, end)
        self.assertGreaterEqual(length, MIN_TAIL)

    def test_gpt_rejects_wrong_name_size_signature_tail_and_order(self):
        wrong = (
            ("name", "unknown"),
            ("start", 123),
            ("size", 123),
            ("type", "unknown"),
        )
        for field, value in wrong:
            with self.subTest(field=field), self.assertRaises(ValueError):
                table = gpt(CAPACITY)
                table["partitions"][1][field] = value
                layout(table, CAPACITY)
        table = gpt(CAPACITY)
        table["partitions"].reverse()
        with self.assertRaises(ValueError):
            layout(table, CAPACITY)
        with self.assertRaisesRegex(ValueError, "backup GPT"):
            layout(gpt(CAPACITY - MIB), CAPACITY)
        short = 14000 * MIB
        with self.assertRaisesRegex(ValueError, "unallocated"):
            layout(gpt(short), short, MIN_TAIL)


class DeviceTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.sys = Path(self.temp.name)
        (self.sys / "mmcblk0/device").mkdir(parents=True)
        (self.sys / "mmcblk0/device/type").write_text("MMC\n")
        for disk in ("mmcblk0", "mmcblk0p1"):
            (self.sys / disk / "holders").mkdir(parents=True, exist_ok=True)
        self.device = {
            "name": "mmcblk0", "path": NODE, "maj:min": DEVICE_ID, "type": "disk",
            "rm": False, "ro": False, "size": CAPACITY, "log-sec": SECTOR,
            "disc-gran": MIB, "mountpoints": [None],
            "children": [{"name": "mmcblk0p1", "path": f"{NODE}p1", "type": "part", "mountpoints": [None]}],
        }

    def test_native_device(self):
        self.assertEqual(target_info([self.device], NODE, DEVICE_ID, self.sys), (CAPACITY, MIB))

    def test_reject_unknown_and_wrong_devices(self):
        for field, value in (
            ("maj:min", "8:0"), ("type", "part"), ("rm", True), ("ro", True),
            ("log-sec", 4096), ("size", 32 * MIB * 1024), ("disc-gran", 0),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                target_info([{**self.device, field: value}], NODE, DEVICE_ID, self.sys)
        with self.assertRaises(ValueError):
            target_info([], NODE, DEVICE_ID, self.sys)
        (self.sys / "mmcblk0/device/type").write_text("SD\n")
        with self.assertRaisesRegex(ValueError, "not an eMMC"):
            target_info([self.device], NODE, DEVICE_ID, self.sys)

    def test_reject_mount_swap_stack_and_holders(self):
        for details in ({"mountpoints": ["/"]}, {"mountpoints": ["[SWAP]"]}, {"children": [{"type": "crypt"}]}):
            with self.subTest(details=details), self.assertRaises(ValueError):
                mt = deepcopy(self.device)
                mt["children"][0].update(details)
                target_info([mt], NODE, DEVICE_ID, self.sys)
        (self.sys / "mmcblk0p1/holders/dm-0").touch()
        with self.assertRaisesRegex(ValueError, "holders"):
            target_info([self.device], NODE, DEVICE_ID, self.sys)


class BmapTest(unittest.TestCase):
    def test_partial_block_and_checksums(self):
        with TemporaryDirectory() as temp:
            image, bmap = Path(temp) / "image", Path(temp) / "bmap"
            bmap_fixture(image, bmap)
            size = image.stat().st_size
            self.assertEqual(bmap_holes(image, bmap, size), [(4096, size - 4096)])
            with image.open("r+b") as file:
                file.write(b"z")
            with self.assertRaisesRegex(ValueError, "image range checksum"):
                bmap_holes(image, bmap, size)
            bmap.write_bytes(bmap.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "bmap checksum"):
                bmap_holes(image, bmap, size)


class CidTest(unittest.TestCase):
    def test_read_match_mismatch_and_missing_cid(self):
        with TemporaryDirectory() as directory:
            sys_devices = Path(directory)
            cid = sys_devices / DEVICE_ID / "device/cid"
            cid.parent.mkdir(parents=True)
            device = os.makedev(179, 0)
            cid.write_text(CID.upper() + "\n")
            verify_cid(device, CID, sys_devices)
            with self.assertRaisesRegex(ValueError, "CID mismatch"):
                verify_cid(device, "0" * 32, sys_devices)
            cid.unlink()
            with self.assertRaisesRegex(ValueError, "cannot read a valid CID"):
                verify_cid(device, CID, sys_devices)

    def test_cli_passes_optional_cid(self):
        args = ["bv-emmc-provision", "--device", NODE, "--image", "image.wic", "--bmap", "image.wic.bmap"]
        for extra, expected in (([], None), (["--cid", CID], CID)):
            with self.subTest(cid=expected), patch.object(sys, "argv", args + extra), \
                    patch("bv_emmc.provision") as provision_mock:
                main()
                self.assertEqual(provision_mock.call_args.args[-1], expected)


class ProvisionTest(unittest.TestCase):
    def test_validates_final_gpt_and_entry_checksums(self):
        final = 127
        entries = bytes(128 * 128)
        header = bytearray(SECTOR)

        def write_header(file, current=final):
            struct.pack_into("<8s4I4Q16sQ3I", header, 0, b"EFI PART", 0x10000, 92, 0, 0,
                             current, 1, 34, final - 33, bytes(16), final - 32, 128, 128, zlib.crc32(entries))
            struct.pack_into("<I", header, 16, zlib.crc32(header[:92]))
            os.pwrite(file, header, final * SECTOR)

        with TemporaryDirectory() as temp, (Path(temp) / "disk").open("w+b") as disk:
            fd = disk.fileno()
            size = (final + 1) * SECTOR
            os.pwrite(fd, entries, (final - 32) * SECTOR)
            with self.assertRaisesRegex(ValueError, "missing at final LBA"):
                verify_backup_gpt(fd, size)
            write_header(fd, final - 1)
            with self.assertRaisesRegex(ValueError, "header geometry"):
                verify_backup_gpt(fd, size)
            write_header(fd)
            verify_backup_gpt(fd, size)
            os.pwrite(fd, b"x", final * SECTOR + 56)
            with self.assertRaisesRegex(ValueError, "header CRC"):
                verify_backup_gpt(fd, size)
            write_header(fd)
            os.pwrite(fd, b"x", (final - 32) * SECTOR)
            with self.assertRaisesRegex(ValueError, "entry CRC"):
                verify_backup_gpt(fd, size)

    def test_dry_run_write_and_failure_paths(self):
        with TemporaryDirectory() as temp:
            image, bmap = Path(temp) / "image", Path(temp) / "bmap"
            image.touch()
            bmap.touch()
            end = (LAYOUT[-1][1] + LAYOUT[-1][2]) * MIB
            image_size = end + 34 * SECTOR
            with image.open("r+b") as file:
                file.truncate(image_size)
            rdev = os.makedev(179, 0)
            with (
                patch("bv_emmc.read_gpt", side_effect=lambda path: gpt(
                    image_size if path == str(image) else CAPACITY)),
                patch("bv_emmc.os.open", return_value=9),
                patch("bv_emmc.os.fstat", return_value=SimpleNamespace(st_mode=stat.S_IFBLK, st_rdev=rdev)),
                patch("bv_emmc.os.close"),
                patch("bv_emmc.os.fsync") as sync,
                patch("bv_emmc.verify_backup_gpt") as backup,
                patch("bv_emmc.fcntl.flock"),
                patch("bv_emmc.ensure_inactive", return_value=(CAPACITY, MIB)) as inactive,
                patch("bv_emmc.bmap_holes", return_value=[(4096, 8192)]) as mapping,
                patch("bv_emmc.run") as command,
                patch("bv_emmc.verify_cid") as cid_check,
                patch("builtins.print"),
            ):
                provision(NODE, image, bmap, False)
                command.assert_not_called()
                sync.assert_not_called()
                backup.assert_not_called()
                provision(NODE, image, bmap, True)
                self.assertEqual([call.args for call in sync.call_args_list], [(9,), (9,)])
                self.assertEqual([call.args for call in backup.call_args_list], [(9, CAPACITY), (9, CAPACITY)])
                cid_check.assert_not_called()
                calls = [call.args for call in command.call_args_list]
                self.assertEqual([(cmd[0], cmd[1]) for cmd in calls], [
                    ("blkdiscard", "--zeroout"), ("bmaptool", "copy"),
                    ("sgdisk", "--move-second-header"), ("blkdiscard", "--offset"),
                ])
                self.assertTrue(all(cmd[-1] == f"/proc/{os.getpid()}/fd/9" for cmd in calls))
                self.assertEqual(calls[0][2:-1], ("--offset", "4096", "--length", "8192"))
                command.reset_mock()
                provision(NODE, image, bmap, False, CID)
                cid_check.assert_called_once_with(rdev, CID)
                command.assert_not_called()
                cid_check.side_effect = ValueError("CID mismatch")
                with self.assertRaisesRegex(ValueError, "CID mismatch"):
                    provision(NODE, image, bmap, True, CID)
                command.assert_not_called()
                mapping.side_effect = ValueError("checksum")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    provision(NODE, image, bmap, True)
                command.assert_not_called()
                inactive.side_effect = ValueError("mounted")
                with self.assertRaisesRegex(ValueError, "mounted"):
                    provision(NODE, image, bmap, True)
                command.assert_not_called()

    def test_refuses_partition_or_other_disk_names(self):
        for node in ("/dev/mmcblk0p1", "/dev/sda", "/dev/disk/by-label/foo"):
            with self.subTest(node=node), self.assertRaisesRegex(ValueError, "whole native eMMC"):
                provision(node, Path("unused"), Path("unused"), True)


class BootHealthTest(unittest.TestCase):
    helper = (Path(__file__).resolve().parent.parent /
              "meta-beaglev-rt/recipes-core/rauc/files/bv-rauc-mark-good")

    def run_health(self, failure="", slot="A"):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            stub = root / "findmnt"
            stub.write_text("""#!/bin/sh
case ${0##*/} in
    findmnt)
        case " $* " in
            *' --mountpoint / '*) [ "$FAILURE" != rootfs ] && printf '%s\n' 253:0 ;;
            *' --mountpoint /data '*) [ "$FAILURE" != data ] ;;
            *) exit 1 ;;
        esac ;;
    cat)
        case "$1" in
            /sys/dev/block/253:0/dm/name) [ "$FAILURE" != mapper ] && printf '%s\n' bv-root ;;
            /proc/cmdline)
                case "$SLOT" in
                    A) uuid_args='bv.root=aa bv.hash=ab' ;;
                    B) uuid_args='bv.root=ba bv.hash=bb' ;;
                    *) exit 1 ;;
                esac
                case "$FAILURE" in
                    duplicate-slot) uuid_args="$uuid_args rauc.slot=$SLOT" ;;
                    same-device) uuid_args='bv.root=aa bv.hash=aa' ;;
                    wrong-slot) uuid_args='bv.root=ba bv.hash=bb' ;;
                esac
                printf 'rauc.slot=%s %s\n' "$SLOT" "$uuid_args" ;;
            *) exit 1 ;;
        esac ;;
    stat)
        case "$4" in
            /dev/disk/by-partuuid/aa|/dev/disk/by-partlabel/bv-root-a) minor=5 ;;
            /dev/disk/by-partuuid/ab|/dev/disk/by-partlabel/bv-verity-a) minor=6 ;;
            /dev/disk/by-partuuid/ba|/dev/disk/by-partlabel/bv-root-b) minor=8 ;;
            /dev/disk/by-partuuid/bb|/dev/disk/by-partlabel/bv-verity-b) minor=9 ;;
            *) exit 1 ;;
        esac
        printf 'b3:%s:block special file\n' "$minor" ;;
    dmsetup)
        [ "$*" = 'table -j 253 -m 0' ] || exit 1
        case "$SLOT" in A) devices='179:5 179:6' ;; B) devices='179:8 179:9' ;; esac
        case "$FAILURE" in
            dmsetup) exit 1 ;;
            wrong-table) devices='179:5 179:5' ;;
            multi-target) printf '0 8 linear 179:5 0\n' ;;
        esac
        printf '0 8 verity 1 %s 4096 4096 1 1 sha256 digest salt\n' "$devices" ;;
    systemctl) [ "$3" != "$FAILURE" ] ;;
    timeout)
        [ "$*" = '--foreground -s KILL 5s rauc status mark-good' ] || exit 2
        if [ "$FAILURE" = hung ]; then
            printf '%s\n' called >> "$CALL_LOG"
            exit 124
        fi
        shift 4
        exec "$@" ;;
    rauc) [ "$*" = 'status mark-good' ] || exit 1
        previous=0
        [ ! -f "$CALL_LOG" ] || previous=$(wc -l < "$CALL_LOG")
        printf '%s\n' called >> "$CALL_LOG"
        case "$FAILURE:$previous" in
            rauc:*) echo 'rauc mark: bootloader configuration is invalid' >&2; exit 1 ;;
            busy:0) echo 'rauc mark: already processing a different method' >&2; exit 1 ;;
            disconnected:0) echo 'rauc mark: The connection is closed' >&2; exit 1 ;;
            timeout:*) echo 'rauc mark: Timeout was reached' >&2; exit 1 ;;
        esac ;;
    sleep) [ "$*" = '1' ] ;;
    reboot) touch "$CALL_LOG.reboot"; exit 1 ;;
esac
""")
            stub.chmod(0o755)
            for command in ("cat", "stat", "dmsetup", "systemctl", "timeout", "rauc", "sleep", "reboot"):
                (root / command).symlink_to(stub)
            calls = root / "called"
            result = run(["sh", self.helper], capture_output=True, text=True,
                         env={**os.environ, "PATH": f"{root}:{os.environ['PATH']}",
                              "FAILURE": failure, "CALL_LOG": str(calls), "SLOT": slot})
            self.assertFalse((root / "called.reboot").exists())
            return result, len(calls.read_text().splitlines()) if calls.exists() else 0

    def test_healthy_boot_confirms_slot(self):
        result, called = self.run_health()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(called)
        self.assertIn("result=ok", result.stdout)
        result, called = self.run_health(slot="B")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(called, 1)

    def test_unhealthy_boot_leaves_slot_unconfirmed(self):
        for failure in ("rootfs", "mapper", "data", "rauc.service", "systemd-networkd.service",
                        "unbound.service", "chronyd.service", "sshd.service", "beaglev-rt-led.service", "rauc"):
            with self.subTest(failure=failure):
                result, called = self.run_health(failure)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(called, failure == "rauc")
                check = "rootfs" if failure == "mapper" else failure
                self.assertIn(f"result=failed check={check} reason=", result.stderr)
                self.assertNotIn("result=ok", result.stdout)

    def test_backing_devices_and_boot_slot_must_match(self):
        for failure in ("same-device", "wrong-slot", "wrong-table", "multi-target", "duplicate-slot", "dmsetup"):
            with self.subTest(failure=failure):
                result, called = self.run_health(failure)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertEqual(called, 0)
                self.assertIn("result=failed check=rootfs reason=", result.stderr)

    def test_transient_dbus_failure_retried(self):
        for failure in ("busy", "disconnected"):
            with self.subTest(failure=failure):
                result, called = self.run_health(failure)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(called, 2)
                self.assertIn("result=ok", result.stdout)

    def test_retry_exhaustion(self):
        result, called = self.run_health("timeout")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(called, 3)
        self.assertIn("reason=transient_retries_exhausted", result.stderr)

    def test_timeout_kills_hung_attempts_without_reboot(self):
        result, called = self.run_health("hung")
        self.assertEqual((result.returncode, called), (1, 3))
        self.assertIn("reason=transient_retries_exhausted", result.stderr)

    def test_permanent_error_is_not_retried(self):
        result, called = self.run_health("rauc")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(called, 1)
        self.assertIn("reason=mark_good_command_failed", result.stderr)


class SlotPublicationTest(unittest.TestCase):
    def test_verified_set_is_published_and_failure_preserves_previous_set(self):
        builder = (Path(__file__).resolve().parents[1] /
                   "meta-beaglev-rt/recipes-core/storage/files/bv-slot.py")
        build_slot = runpy.run_path(str(builder))["build_slot"]
        digest = "a" * 64
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            deploy = workspace / "deploy"
            deploy.mkdir()
            destination = deploy / "image.slot"
            squashfs, fit = workspace / "squashfs", workspace / "fit"
            fit.write_bytes(b"FIT")
            fail_verify = False

            def format_verity(args, **kwargs):
                self.assertEqual(args[:2], ["veritysetup", "format"])
                self.assertIn("--hash=sha256", args)
                self.assertIn("--fec-roots=24", args)
                root, verity = args[-2:]
                self.assertIn(f"--fec-device={root}", args)
                self.assertIn("--fec-offset=4096", args)
                self.assertEqual(root.stat().st_size, 4096)
                self.assertEqual(verity.stat().st_size, 64 * MIB)
                with verity.open("r+b") as image:
                    image.write(root.read_bytes()[:3])
                return f"Root hash: {digest}\n"

            def tools(args, **kwargs):
                if args[:2] == ["veritysetup", "verify"]:
                    self.assertEqual(args[-1], digest)
                    self.assertEqual(args[2:-3], formatter.call_args.args[0][3:-2])
                    if fail_verify:
                        raise CalledProcessError(1, args)
                else:
                    self.assertEqual(args[:3], ["fdtput", "-t", "s"])
                    self.assertEqual(args[4:], ["/", "bv,root-hash", digest])
                    args[3].write_bytes(fit.read_bytes() + digest.encode())

            with (patch("subprocess.check_output", side_effect=format_verity) as formatter,
                  patch("subprocess.run", side_effect=tools) as commands):
                fail_verify = True
                squashfs.write_bytes(b"bad")
                with self.assertRaises(CalledProcessError):
                    build_slot(squashfs, fit, destination)
                self.assertFalse(destination.exists())
                fail_verify = False
                for version in (b"old", b"new"):
                    squashfs.write_bytes(version)
                    build_slot(squashfs, fit, destination)
                    self.assertEqual(set(p.name for p in destination.iterdir()),
                                     {"rootfs.img", "verity.img", "boot.img"})
                    for artifact in ("rootfs.img", "verity.img"):
                        with (destination / artifact).open("rb") as file:
                            self.assertEqual(file.read(3), version)
                previous = {p.name: (p.stat().st_ino, p.stat().st_size) for p in destination.iterdir()}
                fail_verify = True
                squashfs.write_bytes(b"bad")
                with self.assertRaises(CalledProcessError):
                    build_slot(squashfs, fit, destination)
                self.assertEqual(commands.call_args.args[0][:2], ["veritysetup", "verify"])
                self.assertEqual({p.name: (p.stat().st_ino, p.stat().st_size) for p in destination.iterdir()},
                                 previous)
                self.assertEqual((destination / "boot.img").read_bytes(), b"FIT" + digest.encode())
                for artifact in ("rootfs.img", "verity.img"):
                    with (destination / artifact).open("rb") as file:
                        self.assertEqual(file.read(3), b"new")
                self.assertEqual(set(workspace.iterdir()), {squashfs, fit, deploy})


if __name__ == "__main__":
    unittest.main(verbosity=2)
