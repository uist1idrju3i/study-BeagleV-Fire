#!/usr/bin/env python3

from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CHECKER = Path(__file__).resolve().with_name("check-image-packages.py")


class PackageAuditTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def check(self, *args, error=None):
        result = subprocess.run([sys.executable, CHECKER, *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, int(error is not None), result.stderr)
        if error:
            self.assertIn(error, result.stderr)
        return result.stdout

    def test_graph_checks_recipes_instead_of_installed_packages(self):
        required = runpy.run_path(str(CHECKER))["RECIPES"]
        graph = self.root / "pn-buildlist"
        for variant, image in (("dev", "beaglev-rt-image-dev"), ("release", "beaglev-rt-image")):
            graph.write_text("\n".join(sorted(required | {image, "gcc-native"})) + "\n")
            self.check("graph", variant, graph)
        graph.write_text("")
        self.check("graph", "release", graph, error="pn-buildlist missing recipes")
        graph.write_text("\n".join(sorted(required - {"btrfs-tools-native"} | {"beaglev-rt-image", "btrfs-tools"})))
        self.check("graph", "release", graph, error="pn-buildlist missing recipes: btrfs-tools-native")
        graph.write_text("openssh riscv64 1.0\n")
        self.check("graph", "release", graph, error="invalid recipe name")

    def test_package_requests_match(self):
        dev, release = self.root / "dev.env", self.root / "release.env"
        header = 'MACHINE="beaglev-fire"\nNO_RECOMMENDATIONS="1"\n'
        dev.write_text(header + 'PN="beaglev-rt-image-dev"\nPACKAGE_INSTALL="rt-tests tmux"\n')
        base = header + 'PN="beaglev-rt-image"\n'
        release.write_text(base + 'PACKAGE_INSTALL="tmux rt-tests"\n')
        self.assertIn("installed manifests not checked", self.check("requests", dev, release))
        release.write_text(base + 'PACKAGE_INSTALL=""\n')
        self.check("requests", dev, release, error="PACKAGE_INSTALL is missing or empty")
        release.write_text(base + 'PACKAGE_INSTALL="tmux"\n')
        self.check("requests", dev, release, error="dev-only: rt-tests; release-only: none")
        release.write_text(base + 'PACKAGE_INSTALL="tmux rt-tests"\nPACKAGE_EXCLUDE="tmp-test"\n')
        self.check("requests", dev, release, error="PACKAGE_EXCLUDE: image packages differ")

    def test_manifests_compare_installed_package_names(self):
        dev, release = self.root / "dev.manifest", self.root / "release.manifest"
        dev.write_text("rt-tests riscv64 1.0\ntmux riscv64 3.0\n")
        release.write_text("tmux riscv64 3.1\nrt-tests riscv64 1.0\n")
        self.assertIn("same 2 packages", self.check("manifests", dev, release))
        release.write_text("")
        self.check("manifests", dev, release, error="image manifest has no packages")
        release.write_text("tmux\n")
        self.check("manifests", dev, release, error="expected a package, architecture, and version")
        release.write_text("tmux riscv64 3.1\n")
        self.check("manifests", dev, release, error="dev-only: rt-tests; release-only: none")


if __name__ == "__main__":
    unittest.main()
