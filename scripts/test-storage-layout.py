#!/usr/bin/env python3

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CHECKER = Path(__file__).resolve().with_name("check-storage-layout.py")


class StorageLayoutTest(unittest.TestCase):
    def test_image_environment(self):
        valid = ('MACHINE="beaglev-fire"\nPN="beaglev-rt-image"\n'
                 'WKS_FILE="beaglev-fire-emmc-ab.wks.in"\nIMAGE_FSTYPES="squashfs-lz4 wic wic.bmap"\n'
                 'IMAGE_BOOT_FILES="bv-ab-boot.scr;boot.scr"\nWKS_FILE_DEPENDS="btrfs-tools-native"\n'
                 'WIC_CREATE_EXTRA_ARGS="--no-fstab-update"\nIMAGE_FEATURES="read-only-rootfs"\n')
        with TemporaryDirectory() as directory:
            env = Path(directory) / "image.env"
            for contents, error in (
                (valid, None),
                ("", "expected a BeagleV-Fire RT image environment"),
                (valid.replace("beaglev-fire-emmc-ab.wks.in", "wrong.wks"), "unexpected effective Wic layout"),
                (valid.replace("btrfs-tools-native", ""), "WKS_FILE_DEPENDS: missing btrfs-tools-native"),
            ):
                with self.subTest(error=error):
                    env.write_text(contents)
                    result = subprocess.run([sys.executable, CHECKER, "--image-env", env],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, int(error is not None), result.stderr)
                    if error:
                        self.assertIn(error, result.stderr)
                    else:
                        self.assertIn("resolved RT image formats and Wic settings passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
