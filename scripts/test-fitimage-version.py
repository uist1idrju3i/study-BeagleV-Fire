#!/usr/bin/env python3

from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest


CHECKER = Path(__file__).resolve().with_name("check-fitimage-version.py")
RECIPE = (CHECKER.parents[1] /
          "meta-beaglev-buildfix/recipes-kernel/linux/linux-yocto-fitimage.bbappend")
ABI = "6.18.54-rt"


class FitVersionTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_recipe_resolves_packagedata_and_fails_before_compile_on_missing_version(self):
        definition, prefunc = RECIPE.read_text().split("\npython bv_require_fitimage_kernel_version() {\n")
        namespace = {}
        guard = prefunc.split("\n}", 1)[0]
        exec(compile(f"{definition}\ndef require_version(d, bb):\n{guard}\n", str(RECIPE), "exec"), namespace)

        def fatal(message):
            raise ValueError(message)

        data = {"PKGDATA_DIR": str(self.root), "KERNEL_PACKAGE_NAME": "kernel-rt"}
        lookup = namespace["bv_fitimage_kernel_version"]
        require_version = namespace["require_version"]
        source = self.root / "kernel-rt-depmod/kernel-rt-abiversion"
        source.parent.mkdir()
        for content in (None, "\n"):
            if content is not None:
                source.write_text(content)
            self.assertIsNone(lookup(self.root, "kernel-rt"))
            with self.assertRaisesRegex(ValueError, "missing or empty: .*kernel-rt-abiversion"):
                require_version(SimpleNamespace(getVar=data.get), SimpleNamespace(fatal=fatal))
        source.write_text(ABI + "\n")
        self.assertEqual(lookup(self.root, "kernel-rt"), ABI)
        require_version(SimpleNamespace(getVar=data.get), SimpleNamespace(fatal=fatal))
        default = self.root / "kernel-depmod/kernel-abiversion"
        default.parent.mkdir()
        default.write_text(ABI + "\n")
        self.assertEqual(lookup(self.root, None), ABI)

    def run_checker(self, *arguments):
        return subprocess.run([sys.executable, CHECKER, *arguments], capture_output=True, text=True)

    def test_missing_packagedata_dependency_fails_static_check(self):
        checker = runpy.run_path(str(CHECKER))["check_recipe"]
        recipe = self.root / RECIPE.name
        recipe.write_text(RECIPE.read_text().replace("virtual/kernel:do_packagedata", "virtual/kernel:do_deploy"))
        checker.__globals__["FIT_RECIPE"] = recipe
        with self.assertRaisesRegex(ValueError, r"do_compile\[depends\].*virtual/kernel:do_packagedata"):
            checker()

    def test_static_and_strict_env_checks(self):
        self.assertEqual(self.run_checker().returncode, 0)
        self.assertNotEqual(self.run_checker("--require-version").returncode, 0)
        kernel, fit = self.root / "kernel.env", self.root / "fit.env"
        common = 'MACHINE="beaglev-fire"\nDISTRO="mchp-distro"\nKERNEL_PACKAGE_NAME="kernel"\n'
        kernel.write_text(common + f'KERNEL_VERSION="{ABI}"\nLINUX_VERSION="6.18.54"\n')
        valid = common + (
            f'PKGV="{ABI}"\nKERNEL_ARTIFACT_NAME="{ABI}-beaglev-fire"\nKERNEL_FIT_NAME="{ABI}-beaglev-fire"\n'
            'INITRAMFS_IMAGE="beaglev-verity-initramfs"\nFIT_SUPPORTED_INITRAMFS_FSTYPES="cpio.lz4"\n'
            'FIT_HASH_ALG="sha256"\n'
            '\npython do_compile () {\n    pass\n}\n'
        )
        args = ("--kernel-env", kernel, "--fitimage-env", fit)
        fit.write_text(valid)
        result = self.run_checker(*args, "--require-version")
        self.assertEqual(result.returncode, 0, result.stderr)
        for original, replacement, error in (
            (f'PKGV="{ABI}"', 'PKGV="None"', "PKGV is missing"),
            (f'PKGV="{ABI}"', 'PKGV="6.18.55"', "does not match kernel ABI"),
            ('"cpio.lz4"', '"cpio.gz"', "must be cpio.lz4"),
            (f'KERNEL_FIT_NAME="{ABI}', 'KERNEL_FIT_NAME="unversioned', "does not contain PKGV"),
        ):
            with self.subTest(error=error):
                fit.write_text(valid.replace(original, replacement))
                result = self.run_checker(*args, "--require-version")
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(error, result.stderr)
        fit.write_text(valid.replace(f'PKGV="{ABI}"', 'PKGV="None"'))
        result = self.run_checker(*args)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
