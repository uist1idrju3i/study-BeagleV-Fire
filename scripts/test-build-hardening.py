#!/usr/bin/env python3

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPTS = Path(__file__).resolve().parent
FRAGMENT = SCRIPTS.parent / "meta-beaglev-rt/recipes-kernel/linux/files/bv-hardening.cfg"


class BuildHardeningTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def check(self, *args, script="check-build-hardening.py"):
        return subprocess.run([sys.executable, SCRIPTS / script, *args], capture_output=True, text=True)

    def test_static_and_resolved_compiler_policy(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        env = self.root / "target.env"
        common = ("-fzero-call-used-regs=used-gpr -fharden-compares -fharden-conditional-branches "
                  "-fharden-control-flow-redundancy -fstrub=relaxed")
        expected = ('MACHINE="beaglev-fire"\n'
                    'DISTRO_FEATURES="systemd lto"\n'
                    'TARGET_CC_ARCH="-fstack-protector-strong -fstack-clash-protection -D_FORTIFY_SOURCE=3 '
                    '-Wformat -Wformat-security -Werror=format-security"\n'
                    'TARGET_LDFLAGS="-Wl,-z,relro,-z,now -Wl,-z,noexecstack"\n'
                    f'export CFLAGS="-O2 -mtune=sifive-5-series -ftrivial-auto-var-init=zero -fstrict-flex-arrays=3 {common}"\n'
                    f'export CXXFLAGS="-O2 -D_GLIBCXX_ASSERTIONS {common}"\n')
        def without_flag(contents, flag):
            for old, new in ((f'"{flag} ', '"'), (f' {flag}"', '"'), (f' {flag} ', ' '),
                             (f'"{flag}"', '""')):
                if old in contents:
                    return contents.replace(old, new, 1)
            raise AssertionError(f"flag not present: {flag}")

        env.write_text(expected)
        result = self.check("--env", env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for flag in ("-fstack-protector-strong", "-fstack-clash-protection", "-mtune=sifive-5-series",
                     "-D_FORTIFY_SOURCE=3", "-Wformat", "-Wformat-security", "-Werror=format-security",
                     "-Wl,-z,relro,-z,now", "-Wl,-z,noexecstack", "-ftrivial-auto-var-init=zero",
                     "-fstrict-flex-arrays=3", "-D_GLIBCXX_ASSERTIONS", *common.split(), "lto"):
            with self.subTest(flag=flag):
                env.write_text(without_flag(expected, flag))
                result = self.check("--env", env)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"missing {flag}", result.stderr)
        env.write_text(expected.replace('DISTRO_FEATURES="systemd lto"', 'DISTRO_FEATURES="systemd lto ptest"'))
        result = self.check("--env", env)
        self.assertEqual(result.returncode, 1)
        self.assertIn("DISTRO_FEATURES must not contain ptest", result.stderr)

        for recipe, flag in (("glibc", "-fharden-control-flow-redundancy"),
                             ("busybox", "-fstrict-flex-arrays=3"), ("acl", "-fstrict-flex-arrays=3")):
            with self.subTest(recipe=recipe):
                contents = expected + f'PN="{recipe}"\n'
                env.write_text(contents.replace(flag, ""))
                result = self.check("--env", env)
                self.assertEqual(result.returncode, 0, result.stderr)
                result = self.check("--recipe-env", recipe, env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"{recipe} compiler flags passed", result.stdout)
                env.write_text(contents)
                result = self.check("--env", env)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"excluded flag {flag} is enabled", result.stderr)
        for identity, found in (("", "no PN"), ('PN="glibc"\n', "glibc")):
            with self.subTest(identity=identity):
                env.write_text(identity + expected)
                result = self.check("--recipe-env", "acl", env)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"expected recipe acl, found {found}", result.stderr)
        for recipe in ("apparmor", "e2fsprogs", "mmc-utils"):
            with self.subTest(recipe=recipe):
                contents = expected + f'PN="{recipe}"\n'
                env.write_text(contents + 'LTO=""\n')
                result = self.check("--env", env)
                self.assertEqual(result.returncode, 0, result.stderr)
                env.write_text(contents + 'LTO="-flto"\n')
                result = self.check("--env", env)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"LTO must be disabled for {recipe}", result.stderr)

    def test_resolved_uboot_flags(self):
        env = self.root / "uboot.env"
        flags = ("-mtune=sifive-5-series -ftrivial-auto-var-init=zero -fzero-call-used-regs=used-gpr "
                 "-fstrict-flex-arrays=3 -fharden-compares -fharden-conditional-branches")
        extra = rf'''EXTRA_OEMAKE="CROSS_COMPILE=riscv64- CC=\"riscv64-gcc --sysroot=/sdk\" KCFLAGS='{flags}'"'''
        expected = 'MACHINE="beaglev-fire"\nPN="u-boot-mchp"\n' + extra + "\n"
        env.write_text(expected)
        result = self.check("--uboot-env", env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("BeagleV-Fire U-Boot KCFLAGS passed", result.stdout)
        for invalid in (expected.replace("-fharden-compares", ""), expected.replace(f"'{flags}'", flags),
                        expected.replace(f"'{flags}'", f"'{flags} -fharden-control-flow-redundancy'"),
                        expected.replace(extra, "")):
            with self.subTest(invalid=invalid):
                env.write_text(invalid)
                result = self.check("--uboot-env", env)
                self.assertEqual(result.returncode, 1)
                self.assertIn("one KCFLAGS assignment", result.stderr)
        config = self.root / "u-boot.config"
        config.write_text("CONFIG_STACKPROTECTOR=y\n")
        result = self.check("--uboot-config", config)
        self.assertEqual(result.returncode, 0, result.stderr)
        config.write_text("# CONFIG_STACKPROTECTOR is not set\n")
        result = self.check("--uboot-config", config)
        self.assertEqual(result.returncode, 1)
        self.assertIn("CONFIG_STACKPROTECTOR expected y", result.stderr)

    def test_resolved_kconfig(self):
        config = self.root / ".config"
        original = "\n".join(FRAGMENT.with_name(name).read_text() for name in (
            FRAGMENT.name, "bv-seu-sefi.cfg", "bv-diagnostics.cfg", "bv-ubsan.cfg",
            "bv-kdump.cfg", "bv-emmc-io.cfg"))
        config.write_text(original)
        result = self.check("--kconfig", config)
        self.assertEqual(result.returncode, 0, result.stderr)
        for contents, message in (
            ("", "missing"),
            (original.replace("CONFIG_DEBUG_WX=y", "CONFIG_DEBUG_WX=n"), "CONFIG_DEBUG_WX expected y"),
            (original + "\nCONFIG_BPF_SYSCALL=y\n", "CONFIG_BPF_SYSCALL expected n"),
            (original.replace("CONFIG_FTRACE_SYSCALLS=y", ""), "CONFIG_FTRACE_SYSCALLS expected y"),
            *((original.replace(f"CONFIG_{name}=y", f"CONFIG_{name}=n"), f"CONFIG_{name} expected y")
              for name in ("BLK_CGROUP", "BLK_CGROUP_IOCOST", "CGROUP_PIDS", "EDAC",
                           "TRACING", "UBSAN_BOUNDS", "CRASH_DUMP", "BFQ_GROUP_IOSCHED",
                           "INIT_STACK_ALL_ZERO", "ZERO_CALL_USED_REGS", "VMAP_STACK", "KFENCE",
                           "INIT_ON_ALLOC_DEFAULT_ON", "INIT_ON_FREE_DEFAULT_ON")),
            (original.replace("# CONFIG_KFENCE_DEFERRABLE is not set", "CONFIG_KFENCE_DEFERRABLE=y"),
             "CONFIG_KFENCE_DEFERRABLE expected n"),
            (original.replace("CONFIG_KFENCE_SAMPLE_INTERVAL=100", "CONFIG_KFENCE_SAMPLE_INTERVAL=10"),
             "CONFIG_KFENCE_SAMPLE_INTERVAL expected 100"),
            (original.replace("CONFIG_KFENCE_NUM_OBJECTS=255", "CONFIG_KFENCE_NUM_OBJECTS=63"),
             "CONFIG_KFENCE_NUM_OBJECTS expected 255"),
            (original + "\nCONFIG_KEXEC_FILE=y\n", "CONFIG_KEXEC_FILE expected n"),
        ):
            config.write_text(contents)
            result = self.check("--kconfig", config)
            self.assertEqual(result.returncode, 1)
            self.assertIn(message, result.stderr)

    def test_elf_policy(self):
        def compile_elf(name, *flags):
            result = subprocess.run(["cc", "-x", "c", "-", "-o", self.root / name, *flags],
                                    input="int main(void) { return 0; }\n", text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

        result = self.check("--elf-dir", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no executable or shared-object ELF files checked", result.stderr)
        compile_elf("app", "-fPIE", "-pie", "-Wl,-z,relro,-z,now,-z,noexecstack")
        compile_elf("library.so", "-fPIC", "-shared", "-Wl,-z,relro,-z,now,-z,noexecstack")
        compile_elf("object.o", "-c")
        (self.root / "link").symlink_to("app")
        result = self.check("--elf-dir", self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2 executables and shared objects passed", result.stdout)

        compile_elf("weak", "-fno-pie", "-no-pie", "-Wl,-z,norelro,-z,lazy,-z,execstack")
        (self.root / "truncated").write_bytes(b"\x7fELF")
        result = self.check("--elf-dir", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("weak: missing PIE, Full RELRO, NX stack", result.stderr)
        self.assertIn("truncated:", result.stderr)

    def test_package_policy(self):
        script = "check-package-policy.py"
        result = self.check(script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        env = self.root / "nftables.env"
        header = 'PN="nftables"\nMACHINE="beaglev-fire"\n'
        env.write_text(header + 'PACKAGECONFIG=""\nPTEST_ENABLED="0"\n')
        result = self.check("--nftables-env", env, script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        for contents, message in (
            ('PTEST_ENABLED="0"\n', "PACKAGECONFIG is missing"),
            ('PACKAGECONFIG="json"\nPTEST_ENABLED="0"\n', "PACKAGECONFIG forbidden: json"),
            ('PACKAGECONFIG=""\nPTEST_ENABLED="1"\n', "PTEST_ENABLED must be 0"),
            ('PACKAGECONFIG=""\nPTEST_ENABLED="0"\nDISTRO_FEATURES="lto ptest"\n',
             "DISTRO_FEATURES must not contain ptest"),
        ):
            env.write_text(header + contents)
            result = self.check("--nftables-env", env, script=script)
            self.assertEqual(result.returncode, 1)
            self.assertIn(message, result.stderr)
        graph = self.root / "task-depends.dot"
        graph.write_text('"acl.do_compile" [label="acl do_compile"]\n')
        result = self.check("--task-graph", graph, script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        for forbidden in ("do_compile_ptest_base", "do_install_ptest_base", "ptest-runner"):
            with self.subTest(forbidden=forbidden):
                graph.write_text(f'"acl.{forbidden}" [label="acl {forbidden}"]\n')
                result = self.check("--task-graph", graph, script=script)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"dependency graph contains {forbidden}", result.stderr)

    def test_systemd_runtime_dependencies(self):
        env = self.root / "systemd.env"
        header = ('PN="systemd"\nMACHINE="beaglev-fire"\n'
                  'PACKAGECONFIG="apparmor coredump default-compression-zstd audit no-dns-fallback '
                  'no-ntp-fallback pni-names pstore resolved seccomp zstd"\n')
        deps = "libseccomp libacl libzstd audit"
        for value, missing in ((deps, None), ("", "audit, libacl, libseccomp, libzstd"),
                               (deps.replace("libacl", ""), "libacl")):
            with self.subTest(value=value):
                env.write_text(header + f'RDEPENDS:systemd="{value}"\n')
                result = self.check("--systemd-env", env, script="check-package-policy.py")
                self.assertEqual(result.returncode, int(missing is not None), result.stderr)
                if missing:
                    self.assertIn(f"RDEPENDS:systemd missing: {missing}", result.stderr)

    def test_dev_and_release_manifests(self):
        script = "check-package-policy.py"
        dev, release = self.root / "dev.manifest", self.root / "release.manifest"
        lines = "rt-tests riscv64 1.0\nstrace riscv64 2.0\ntmux riscv64 3.0\n"
        dev.write_text(lines)
        release.write_text(lines)
        args = ("--dev-manifest", dev, "--release-manifest", release)
        result = self.check(*args, script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dev and release contain the same 3 packages", result.stdout)
        for contents, message in (
            ("", "image manifest has no packages"),
            ("tmux", "expected a package, architecture, and version"),
            (lines.split("\n", 1)[1], "dev-only: rt-tests"),
        ):
            release.write_text(contents)
            result = self.check(*args, script=script)
            self.assertEqual(result.returncode, 1)
            self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
