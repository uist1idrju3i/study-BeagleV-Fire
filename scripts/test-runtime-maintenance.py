#!/usr/bin/env python3

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


CORE = Path(__file__).resolve().parents[1] / "meta-beaglev-rt" / "recipes-core"


class NetworkDropsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.stats = self.root / "bus/platform/devices/20110000.ethernet/net/end0/statistics"
        self.stats.mkdir(parents=True)
        self.sample(10, 3, 2)

    def sample(self, nic, udp, udp6):
        (self.stats / "rx_dropped").write_text(f"{nic}\n")
        for name in ("rx_fifo_errors", "rx_over_errors"):
            (self.stats / name).write_text("0\n")
        (self.root / "snmp").write_text(f"Udp: RcvbufErrors InErrors InDatagrams\nUdp: 0 {udp} 20\n")
        (self.root / "snmp6").write_text(f"Udp6InErrors 0\nUdp6RcvbufErrors {udp6}\n")

    def measure(self):
        return subprocess.run([
            "sh", CORE / "network/files/bv-network-drops",
            self.root, self.root / "snmp", self.root / "snmp6", self.root / "state",
        ], capture_output=True, text=True)

    def test_initial_sample_deltas_and_unchanged_sample(self):
        initial = self.measure()
        self.assertEqual((initial.returncode, initial.stdout), (0, ""))
        self.sample(13, 7, 4)
        result = self.measure()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "BV_NETWORK_DROP counter=end0.rx_dropped delta=3",
            "BV_NETWORK_DROP counter=Udp.InErrors delta=4",
            "BV_NETWORK_DROP counter=Udp6.RcvbufErrors delta=2",
        ])
        self.assertEqual(self.measure().stdout, "")

    def test_counter_reset_and_missing_interface(self):
        self.assertEqual(self.measure().returncode, 0)
        self.sample(0, 0, 0)
        self.stats.rename(self.stats.with_name("unplugged"))
        result = self.measure()
        self.assertEqual((result.returncode, result.stdout), (0, ""))
        self.stats.with_name("unplugged").rename(self.stats)
        self.sample(20, 0, 0)
        self.assertEqual(self.measure().stdout, "")

    def test_incomplete_sample_preserves_previous_state(self):
        self.assertEqual(self.measure().returncode, 0)
        previous = (self.root / "state").read_text()
        (self.root / "snmp6").write_text("")
        result = self.measure()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual((self.root / "state").read_text(), previous)
        self.assertEqual(list(self.root.glob("state.*")), [])


class ZramTest(unittest.TestCase):
    def start(self, failure=None, active=False):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "disksize").write_text("0\n")
            (root / "swaps").write_text("Filename Type Size Used Priority\n"
                                        + ("/dev/zram0 partition 512 0 100\n" if active else ""))
            for command in ("mkswap", "swapon"):
                executable = root / command
                executable.write_text(f"#!/bin/sh\necho {command}\nexit {int(failure == command)}\n")
                executable.chmod(0o700)
            if failure == "comp_algorithm":
                (root / "comp_algorithm").mkdir()
            script = (CORE / "storage/files/bv-zram").read_text()
            script = script.replace("/sys/block/zram0/", f"{temp}/").replace("/proc/swaps", f"{temp}/swaps")
            result = subprocess.run(["sh", "-s", "start"], input=script, capture_output=True, text=True,
                                    env={**os.environ, "PATH": f"{temp}:{os.environ['PATH']}"})
            reset = root / "reset"
            return result, reset.read_text() if reset.exists() else None

    def test_success_and_already_active(self):
        result, reset = self.start()
        self.assertEqual((result.returncode, result.stdout, reset), (0, "mkswap\nswapon\n", None))
        result, reset = self.start(active=True)
        self.assertEqual((result.returncode, result.stdout, reset), (0, "", None))

    def test_failed_initialization_resets_device(self):
        for failure, stdout in (("comp_algorithm", ""), ("mkswap", "mkswap\n"),
                                ("swapon", "mkswap\nswapon\n")):
            with self.subTest(failure=failure):
                result, reset = self.start(failure)
                self.assertEqual((result.returncode, result.stdout, reset), (1, stdout, "1\n"))


class VerityInitTest(unittest.TestCase):
    def open_root(self, header, dump_status=0):
        script = (CORE / "storage/files/bv-verity-init").read_text()
        command = script[script.index("header=$("):script.index("\nmapped=")]
        fixture = """
fail() { echo "$*" >&2; exit 1; }
veritysetup() {
    if [ "$1" = dump ]; then
        printf '%s\n' "$HEADER"
        return "$DUMP_STATUS"
    fi
    printf '%s\n' "$@"
}
rootdev=/dev/root-slot
hashdev=/dev/hash-slot
digest=fixture
"""
        return subprocess.run(["sh", "-eu", "-c", fixture + command], capture_output=True, text=True,
                              env={**os.environ, "HEADER": header, "DUMP_STATUS": str(dump_status)})

    def test_uses_offset_after_protected_data(self):
        result = self.open_root("Data blocks:     \t1024\nData block size: \t4096\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "open", "/dev/root-slot", "bv-root", "/dev/hash-slot", "fixture",
            "--restart-on-corruption", "--fec-device=/dev/root-slot", "--fec-offset=4194304",
            "--fec-roots=24",
        ])

    def test_rejects_missing_or_invalid_header(self):
        for header in ("", "Data blocks: 1024\nData block size: 512",
                       "Data blocks: 524288\nData block size: 4096"):
            with self.subTest(header=header):
                result = self.open_root(header)
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (1, "", "invalid verity data size\n"))

    def test_stops_if_dump_fails(self):
        result = self.open_root("", dump_status=1)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, "", "cannot read verity header\n"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
