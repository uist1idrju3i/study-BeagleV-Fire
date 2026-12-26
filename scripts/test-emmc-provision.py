#!/usr/bin/env python3

from copy import deepcopy
import hashlib
import os
from pathlib import Path
import stat
from subprocess import run
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bv_emmc import HSS_TYPE, LAYOUT, MIB, MIN_TAIL, SECTOR, bmap_holes, discard_extent, layout, provision, target_info

CAPACITY = 15_750_000_128
NODE = "/dev/mmcblk0"
DEVICE_ID = "179:0"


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


class ProvisionTest(unittest.TestCase):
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
                patch("bv_emmc.fcntl.flock"),
                patch("bv_emmc.ensure_inactive", return_value=(CAPACITY, MIB)) as inactive,
                patch("bv_emmc.bmap_holes", return_value=[(4096, 8192)]) as mapping,
                patch("bv_emmc.run") as command,
                patch("builtins.print"),
            ):
                provision(NODE, image, bmap, False)
                command.assert_not_called()
                provision(NODE, image, bmap, True)
                calls = [call.args for call in command.call_args_list]
                self.assertEqual([(cmd[0], cmd[1]) for cmd in calls], [
                    ("blkdiscard", "--zeroout"), ("bmaptool", "copy"),
                    ("sgdisk", "--move-second-header"), ("blkdiscard", "--offset"),
                ])
                self.assertTrue(all(cmd[-1] == f"/proc/{os.getpid()}/fd/9" for cmd in calls))
                self.assertEqual(calls[0][2:-1], ("--offset", "4096", "--length", "8192"))
                command.reset_mock()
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

    def run_health(self, failure=""):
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
    cat) [ "$FAILURE" != mapper ] && printf '%s\n' bv-root ;;
    systemctl) [ "$3" != "$FAILURE" ] ;;
    rauc) [ "$*" = 'status mark-good' ] || exit 1
        printf '%s\n' called > "$CALL_LOG"
        [ "$FAILURE" != rauc ] ;;
esac
""")
            stub.chmod(0o755)
            for command in ("cat", "systemctl", "rauc"):
                (root / command).symlink_to(stub)
            calls = root / "called"
            result = run(["sh", self.helper], capture_output=True, text=True,
                         env={**os.environ, "PATH": f"{root}:{os.environ['PATH']}",
                              "FAILURE": failure, "CALL_LOG": str(calls)})
            return result, calls.exists()

    def test_healthy_boot_confirms_slot(self):
        result, called = self.run_health()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(called)
        self.assertIn("result=ok", result.stdout)

    def test_unhealthy_boot_leaves_slot_unconfirmed(self):
        for failure in ("rootfs", "mapper", "data", "rauc.service", "systemd-networkd.service",
                        "unbound.service", "chronyd.service", "sshd.socket", "beaglev-rt-led.service", "rauc"):
            with self.subTest(failure=failure):
                result, called = self.run_health(failure)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(called, failure == "rauc")
                check = "rootfs" if failure == "mapper" else failure
                self.assertIn(f"result=failed check={check} reason=", result.stderr)
                self.assertNotIn("result=ok", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
