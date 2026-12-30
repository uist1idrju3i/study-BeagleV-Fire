#!/usr/bin/env python3

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zlib


CHECKER = Path(__file__).resolve().with_name("check-rauc-env-copies.py")
SIZE = 0x2000
REDUNDANT = 0x100000


def region(flag, valid=True):
    payload = b"BOOT_ORDER=A B\0BOOT_A_LEFT=3\0\0".ljust(SIZE - 5, b"\0")
    crc = zlib.crc32(payload) ^ (0 if valid else 1)
    return crc.to_bytes(4, "little") + bytes([flag]) + payload


class RedundantEnvironmentTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.partition = Path(directory.name) / "bv-env.img"

    def check_copies(self, primary, redundant, *args):
        with self.partition.open("wb") as image:
            image.write(primary)
            image.seek(REDUNDANT)
            image.write(redundant)
        return subprocess.run([sys.executable, CHECKER, self.partition, *args],
                              capture_output=True, text=True)

    def test_newer_serial_and_primary_tie(self):
        for first, second, active in ((4, 5, 1), (7, 5, 0), (5, 5, 0)):
            with self.subTest(first=first, second=second):
                result = self.check_copies(region(first), region(second))
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["active_copy"], active)
                self.assertEqual([copy["offset"] for copy in report["copies"]], [0, REDUNDANT])

    def test_crc_failure_falls_back_to_other_copy(self):
        for broken in (0, 1):
            with self.subTest(broken=broken):
                result = self.check_copies(region(4, broken != 0), region(5, broken != 1))
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["active_copy"], 1 - broken)
                self.assertFalse(report["copies"][broken]["crc_ok"])

    def test_serial_wraparound(self):
        for first, second, active in ((255, 0, 1), (0, 255, 0)):
            with self.subTest(first=first, second=second):
                result = self.check_copies(region(first), region(second))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["active_copy"], active)

    def test_both_invalid_or_image_truncated(self):
        result = self.check_copies(region(0, False), region(0, False))
        self.assertEqual(result.returncode, 1)
        self.assertIsNone(json.loads(result.stdout)["active_copy"])
        result = self.check_copies(region(0), b"")
        self.assertEqual(result.returncode, 2)
        self.assertIn("short read", result.stderr)

    def test_reject_overlapping_config(self):
        config = self.partition.with_suffix(".conf")
        config.write_text("/dev/disk/by-partlabel/bv-env 0x0 0x2000\n"
                          "/dev/disk/by-partlabel/bv-env 0x1000 0x2000\n")
        result = self.check_copies(region(0), region(0), "--config", config)
        self.assertEqual(result.returncode, 2)
        self.assertIn("overlapping", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
