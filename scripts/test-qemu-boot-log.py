#!/usr/bin/env python3

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CHECKER = Path(__file__).with_name("check-qemu-boot-log.py")


class BootLogTest(unittest.TestCase):
    def run_log(self, content, *options):
        with TemporaryDirectory() as directory:
            log = Path(directory) / "boot.log"
            if content is not None:
                log.write_text(content)
            return subprocess.run([sys.executable, CHECKER, log, *options], capture_output=True, text=True)

    def test_optional_active_probes_apply_to_latest_boot(self):
        boot = "Linux version\nBV_RAUC_MARK_GOOD result=ok\n"
        names = ("ssh", "root-verity", "btrfs", "core-services", "rauc")
        markers = "".join(f"BV_ACTIVE_PROBE check={name} result=ok\n" for name in names)
        required = "--require-active-probes"
        self.assertEqual(self.run_log(boot, required).returncode, 1)
        result = self.run_log(boot + markers, required)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("active probes passed", result.stdout)
        failures = boot + "BV_ACTIVE_PROBE check=ssh result=failed\n" + markers
        self.assertEqual(self.run_log(failures).returncode, 0)
        result = self.run_log(failures, required)
        self.assertEqual(result.returncode, 1)
        self.assertIn("active probe failed: ssh", result.stderr)
        result = self.run_log(failures + boot, required)
        self.assertEqual(result.returncode, 1)
        for name in names:
            self.assertIn(f"missing active probe: {name}", result.stderr)
        self.assertNotIn("active probe failed", result.stderr)

    def test_clean_boot(self):
        result = self.run_log("<6>[    0.001] Linux version\nsystemd[1]: Started sshd.socket\n"
                              "bv-rauc-mark-good: BV_RAUC_MARK_GOOD result=ok\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_and_missing_logs(self):
        result = self.run_log("")
        self.assertEqual(result.returncode, 1)
        self.assertIn("RAUC mark-good not confirmed", result.stderr)
        self.assertEqual(self.run_log(None).returncode, 2)

    def test_successful_boot_does_not_confirm_restart(self):
        for banner in ("<6>[    0.001] Linux version 6.18", "Booting Linux on hart 1",
                       "[    0.000000][    T0] Linux version 6.18",
                       "\x1b[32mOpenSBI v1.7\x1b[0m"):
            with self.subTest(banner=banner):
                result = self.run_log("BV_RAUC_MARK_GOOD result=ok\n" + banner +
                                      "\nsystemd[1]: Starting RAUC health check\n")
                self.assertEqual(result.returncode, 1)
                self.assertIn("QEMU boot log:2: RAUC mark-good not confirmed", result.stderr)

    def test_printk_caller_warnings(self):
        result = self.run_log(
            "[    0.000000][    T0] Linux version 6.18\n"
            "[   12.345678][  T123] WARNING: task warning\n"
            "[   13.000000][    C2] <3> driver error with priority\n"
            "BV_RAUC_MARK_GOOD result=ok\n"
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.count("kernel error or warning"), 2)
        self.assertIn("QEMU boot log:2: kernel error or warning", result.stderr)
        self.assertIn("QEMU boot log:3: kernel error or warning", result.stderr)

    def test_restart_can_confirm_its_own_boot(self):
        result = self.run_log("BV_RAUC_MARK_GOOD result=ok\nOpenSBI v1.7\nBooting Linux\n"
                              "<6>[    0.001] Linux version\nBV_RAUC_MARK_GOOD result=ok\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_warn_error_failed_unit_cycle_and_rauc_failure(self):
        result = self.run_log(
            "<4>[    1.001] warning\n[    2.000] <3> error\n[    2.001] WARNING: driver\n"
            "systemd[1]: sockets.target: Found ordering cycle on sshd.socket/start\n"
            "\x1b[31m[FAILED]\x1b[0m Failed to start network\n"
            "systemd[1]: rauc.service: Failed with result 'exit-code'.\n"
            "BV_RAUC_MARK_GOOD result=failed check=data reason=expected_writable_btrfs\n"
            "BV_RAUC_MARK_GOOD result=ok\n"
        )
        self.assertEqual(result.returncode, 1)
        for issue in ("kernel error or warning", "failed unit"):
            self.assertEqual(result.stderr.count(issue), 3 if issue.startswith("kernel") else 2)
        self.assertIn("systemd ordering cycle", result.stderr)
        self.assertIn("RAUC health check failed", result.stderr)
        self.assertNotIn("not confirmed", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
