#!/usr/bin/env python3

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


CORE = Path(__file__).resolve().parents[1] / "meta-beaglev-rt" / "recipes-core"


class BootMetricsTest(unittest.TestCase):
    def test_monotonic_unit_properties_and_systemctl_failure(self):
        with TemporaryDirectory() as directory:
            systemctl = Path(directory) / "systemctl"
            systemctl.write_text(
                '#!/bin/sh\n'
                '[ "$1" = --no-pager ] && [ "$2" = show ] && [ "$4" = -- ] || exit 2\n'
                'case "$3" in --property=*ActiveEnterTimestampMonotonic*) ;; *) exit 2;; esac\n'
                '[ "$5" != "${BV_FAIL_UNIT:-}" ] || exit 3\n'
                'if [ "$5" = unbound.service ]; then\n'
                '    printf "LoadState=loaded\\nActiveEnterTimestampMonotonic=0\\n"; exit 0\n'
                'fi\n'
                'printf "LoadState=loaded\\nActiveEnterTimestampMonotonic=12345\\n"\n'
            )
            systemctl.chmod(0o755)
            command = ["sh", CORE / "rt-config/files/bv-boot-metrics"]
            env = {**os.environ, "PATH": directory + ":" + os.environ["PATH"]}
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("unit=beaglev-rt-led.service\nLoadState=loaded\nActiveEnterTimestampMonotonic=12345\n",
                          result.stdout)
            self.assertIn("unit=bv-rauc-mark-good.service\n", result.stdout)
            self.assertIn("unit=unbound.service\nLoadState=loaded\nActiveEnterTimestampMonotonic=0\n", result.stdout)
            failure = subprocess.run(command, env={**env, "BV_FAIL_UNIT": "data.mount"},
                                     capture_output=True, text=True)
            self.assertEqual((failure.returncode, failure.stdout), (3, "unit=data.mount\n"))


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


class MachineIdTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "data").mkdir()
        (self.root / "etc").mkdir()
        self.target = self.root / "etc/machine-id"
        self.target.touch()
        self.machine_id = self.root / "data/machine-id"

    def boot(self, bind_status=0):
        script = (CORE / "storage/files/bv-verity-init").read_text()
        command = script[script.index("persist_machine_id()"):script.index("\nexport PATH")]
        fixture = """
fail() { echo "$*" >&2; exit 1; }
mount() {
    printf '%s\n' "$2"
    if [ "$2" = bind ]; then
        [ "$BIND_STATUS" -eq 0 ] || return "$BIND_STATUS"
        cat "$3" >"$4"
    fi
}
"""
        self.target.write_text("")
        return subprocess.run(["sh", "-eu", "-c", fixture + command + '\npersist_machine_id "$1"',
                               "verity-init", self.root], capture_output=True, text=True,
                              env={**os.environ, "BIND_STATUS": str(bind_status)})

    def test_second_boot_reuses_first_boot_id(self):
        first = self.boot()
        self.assertEqual(first.returncode, 0, first.stderr)
        machine_id = self.machine_id.read_text()
        self.assertRegex(machine_id, r"\A[0-9a-f]{32}\n\Z")
        self.assertEqual(self.target.read_text(), machine_id)
        original = self.machine_id.stat()
        second = self.boot()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(second.stdout, "bind\nremount,bind,ro\n")
        self.assertEqual(self.target.read_text(), machine_id)
        reused = self.machine_id.stat()
        self.assertEqual((reused.st_ino, reused.st_mtime_ns), (original.st_ino, original.st_mtime_ns))

    def test_rejects_empty_or_malformed_saved_id_without_replacing_it(self):
        for invalid in ("", "not-a-machine-id\n", "0" * 32 + "\n", "a" * 32 + "\n\n"):
            with self.subTest(invalid=invalid):
                self.machine_id.write_text(invalid)
                result = self.boot()
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (1, "", "invalid persistent machine-id\n"))
                self.assertEqual(self.machine_id.read_text(), invalid)

    def test_reports_bind_failure(self):
        result = self.boot(bind_status=1)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, "bind\n", "cannot bind persistent machine-id\n"))
        self.assertEqual(self.target.read_text(), "")


class PstoreCountTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name)

    def count(self, source):
        return subprocess.run(["sh", CORE / "storage/files/bv-pstore-count", source],
                              capture_output=True, text=True)

    def test_counts_records_without_removing_them(self):
        names = ("dmesg-ramoops-0", "console-ramoops-0", "pmsg-ramoops-0")
        for name in names:
            (self.source / name).write_text("record\n")
        result = self.count(self.source)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, "BV_PSTORE entries=3\n", ""))
        self.assertEqual(sorted(path.name for path in self.source.iterdir()), sorted(names))

    def test_empty_source(self):
        result = self.count(self.source)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, "BV_PSTORE entries=0\n", ""))

    def test_reports_missing_source_instead_of_counting_it_as_empty(self):
        missing = self.source / "missing"
        result = self.count(missing)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, "", f"BV_PSTORE: cannot read {missing}\n"))


class PstoreRetainTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.helper = Path(temp.name) / "bv-pstore-retain"
        subprocess.run([
            "cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
            CORE / "storage/files/bv-pstore-retain.c", "-o", cls.helper,
        ], check=True)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "archive"
        self.source = self.root / "source"
        self.archive.mkdir()
        self.source.mkdir()

    def write_records(self, count, size, directory=None):
        directory = directory or self.archive
        paths = [directory / f"record-{i}" for i in range(count)]
        for i, path in enumerate(paths):
            with path.open("wb") as record:
                record.truncate(size)
            os.utime(path, ns=(0, 1700000000000000000 + i))
        return paths

    def prune(self, *args, archive=None):
        return subprocess.run([self.helper, *args, archive or self.archive],
                              capture_output=True, text=True)

    def assert_pruned(self, *args):
        result = self.prune(*args)
        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_file_count_and_oldest_first(self):
        paths = self.write_records(66, 1024)
        self.assert_pruned()
        self.assertEqual(set(self.archive.iterdir()), set(paths[2:]))

    def test_total_size_includes_nested_records(self):
        nested = self.archive / "nested"
        nested.mkdir()
        paths = self.write_records(5, 4 * 1024 * 1024, nested)
        self.assert_pruned()
        self.assertEqual(set(nested.iterdir()), set(paths[1:]))

    def test_prepare_only_reserves_file_headroom_when_records_are_pending(self):
        paths = self.write_records(64, 1024)
        self.assert_pruned("--prepare", self.source)
        self.assertEqual(set(self.archive.iterdir()), set(paths))
        (self.source / "pending").touch()
        self.assert_pruned("--prepare", self.source)
        self.assertEqual(set(self.archive.iterdir()), set(paths[16:]))
        self.assertTrue((self.source / "pending").exists())

    def test_prepare_reserves_byte_headroom(self):
        paths = self.write_records(4, 4 * 1024 * 1024)
        (self.source / "pending").touch()
        self.assert_pruned("--prepare", self.source)
        self.assertEqual(set(self.archive.iterdir()), set(paths[1:]))

    def test_empty_archive_and_symlinks(self):
        self.assert_pruned()
        target = self.root / "outside"
        target.write_text("keep")
        link = self.archive / "link"
        link.symlink_to(target)
        self.assert_pruned()
        self.assertTrue(link.is_symlink())
        self.assertEqual(target.read_text(), "keep")
        archive_link = self.root / "archive-link"
        archive_link.symlink_to(self.archive, target_is_directory=True)
        result = self.prune(archive=archive_link)
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(archive_link), result.stderr)

    def test_reports_invalid_pending_source_without_pruning(self):
        paths = self.write_records(66, 1024)
        result = self.prune("--prepare", paths[0])
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(paths[0]), result.stderr)
        self.assertEqual(set(self.archive.iterdir()), set(paths))


if __name__ == "__main__":
    unittest.main(verbosity=2)
