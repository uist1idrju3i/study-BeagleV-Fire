#!/usr/bin/env python3
"""Exercise the pinned kas launcher with mock Docker, without pulling an image."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


WRAPPER = Path(__file__).resolve().with_name("kas-container")


class KasContainerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.work = Path(directory.name)
        cls.tools = cls.work / "bin"
        cls.tools.mkdir()
        mock = cls.tools / "docker"
        mock.write_text(f"#!{sys.executable}\n" + """
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
mode = os.environ["TEST_DOCKER_MODE"]
if args == ["-v"]:
    print("Docker version mock")
elif args == ["context", "show"]:
    print("rootless" if mode == "context" else "default")
elif args[:2] == ["info", "--format"]:
    print("name=rootless" if mode == "info" else "name=seccomp")
elif args[0] == "run":
    Path(os.environ["TEST_DOCKER_TRACE"]).write_text(json.dumps(args[1:]))
else:
    sys.exit(f"unexpected Docker invocation: {args}")
""")
        mock.chmod(0o755)
        cls.repo = cls.work / "repository"
        (cls.repo / "scripts").mkdir(parents=True)
        (cls.repo / "kas").mkdir()
        subprocess.run(["git", "init", "-q", cls.repo], check=True)
        shutil.copy2(WRAPPER, cls.repo / "scripts")
        for name in ("beaglev-fire", "beaglev-fire-rt-dev", "beaglev-fire-rt-release",
                     "beaglev-fire-rt-sgl", "override"):
            (cls.repo / "kas" / f"{name}.yml").touch()

    def invoke(self, mode, *args):
        trace = self.work / "docker.json"
        trace.unlink(missing_ok=True)
        cache = self.work / "cache"
        env = {
            "HOME": os.environ["HOME"],
            "PATH": f"{self.tools}{os.pathsep}{os.environ['PATH']}",
            "KAS_ALLOW_ROOT": "yes",
            "KAS_CONTAINER_ENGINE": "docker",
            "YOCTO_CACHE_DIR": str(cache),
            "TEST_DOCKER_MODE": mode,
            "TEST_DOCKER_TRACE": str(trace),
        }
        result = subprocess.run([self.repo / "scripts/kas-container", *args], env=env,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(trace.exists(), result.stderr)
        call = json.loads(trace.read_text())
        self.assertIn(f"{self.repo}:/repo:ro", call)
        self.assertIn(f"{cache / ('rootless' if mode != 'default' else '')}/downloads:/downloads:rw", call)
        if mode != "default":
            self.assertIn(f"{self.repo}/build/rootless/work:/work:rw", call)
            self.assertIn("KAS_DOCKER_ROOTLESS=1", call)
        else:
            self.assertIn(f"{self.repo}:/work:rw", call)
            self.assertNotIn("KAS_DOCKER_ROOTLESS=1", call)
        return call

    def test_default_docker_profiles_and_overrides(self):
        for profile, variant in (("beaglev-fire", "official"), ("beaglev-fire-rt-dev", "dev"),
                                 ("beaglev-fire-rt-release", "release"), ("beaglev-fire-rt-sgl", "sgl")):
            with self.subTest(profile=profile):
                combined = f"kas/{profile}.yml:kas/override.yml"
                call = self.invoke("default", "build", combined)
                self.assertIn(f"KAS_BUILD_DIR=/work/build/{variant}", call)
                self.assertIn(f"/repo/{combined.replace(':', ':/repo/')}", call)

    def test_rootless_context_and_security_option(self):
        for mode in ("context", "info"):
            with self.subTest(mode=mode):
                call = self.invoke(mode, "build", "kas/beaglev-fire-rt-dev.yml:kas/override.yml")
                self.assertIn(f"{self.repo}/build/rootless/output-dev:/build:rw", call)

    def test_runtime_option_and_command_arguments_are_not_configs(self):
        call = self.invoke("default", "--runtime-args", "kas/beaglev-fire-rt-release.yml",
                           "build", "-c", "kas/beaglev-fire.yml", "kas/beaglev-fire-rt-dev.yml")
        self.assertIn("KAS_BUILD_DIR=/work/build/dev", call)
        self.assertIn("kas/beaglev-fire-rt-release.yml", call)
        self.assertEqual(call[call.index("-c") + 1], "kas/beaglev-fire.yml")
        for args in (
            ("--runtime-args", "build", "build", "--target", "kas/beaglev-fire-rt-sgl.yml"),
            ("--runtime-args", "kas/beaglev-fire.yml", "build", "-c", "kas/beaglev-fire-rt-release.yml"),
            ("build", "--", "kas/beaglev-fire-rt-dev.yml"),
            ("build", "kas/override.yml:kas/beaglev-fire-rt-release.yml"),
            ("for-all-repos", "kas/override.yml", "kas/beaglev-fire-rt-dev.yml"),
        ):
            with self.subTest(args=args):
                self.assertIn("KAS_BUILD_DIR=/work/build", self.invoke("default", *args))


if __name__ == "__main__":
    unittest.main(verbosity=2)
