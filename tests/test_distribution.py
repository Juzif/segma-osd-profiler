#!/usr/bin/env python3
import tarfile
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "dist" / "segam-osd-profiler.tar.gz"
PREFIX = "segam-osd-profiler/"


class DistributionTests(unittest.TestCase):
    def test_builder_ignores_ambient_untracked_and_cache_files(self):
        if not (ROOT / ".git").exists():
            self.skipTest("reproducibility builder requires a Git checkout")
        builder = ROOT / "scripts" / "build-dist.sh"
        subprocess.run([str(builder)], cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True)
        baseline = ARCHIVE.read_bytes()
        ambient_files = [
            ROOT / "src" / "ambient-untracked.tmp",
            ROOT / "src" / "__pycache__" / "ambient.pyc",
            ROOT / "tests" / "ambient-untracked.tmp",
        ]
        try:
            for path in ambient_files:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"ambient data that must never enter a release\n")
            subprocess.run([str(builder)], cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True)
            self.assertEqual(ARCHIVE.read_bytes(), baseline)
        finally:
            for path in ambient_files:
                path.unlink(missing_ok=True)
            subprocess.run([str(builder)], cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True)

    def test_distribution_contains_current_source_and_tests(self):
        if not ARCHIVE.is_file():
            if (ROOT / ".git").exists():
                self.fail(f"missing distribution archive: {ARCHIVE}")
            self.skipTest("canonical archive is not nested inside an extracted release")
        with tarfile.open(ARCHIVE, "r:gz") as archive:
            members = {member.name: member for member in archive.getmembers() if member.isfile()}
            manifest_output = subprocess.check_output(
                ["git", "ls-files", "--stage", "-z"], cwd=ROOT
            ).decode()
            expected_modes = {}
            for record in manifest_output.split("\0"):
                if not record:
                    continue
                metadata, path = record.split("\t", 1)
                if path.startswith("dist/"):
                    continue
                git_mode = metadata.split()[0]
                expected_modes[PREFIX + path] = 0o755 if git_mode == "100755" else 0o644
            self.assertEqual(set(members), set(expected_modes))
            for name, expected_mode in expected_modes.items():
                self.assertEqual(members[name].mode, expected_mode, name)
            names = set(members)
            self.assertFalse(
                any("__pycache__" in name or name.endswith(".pyc") for name in names),
                "distribution must not include Python cache or bytecode files",
            )
            self.assertIn(PREFIX + "tests/test_monitor_mapping.py", names)
            self.assertIn(PREFIX + "tests/test_packaging.py", names)
            self.assertIn(PREFIX + "scripts/build-dist.sh", names)
            member = archive.extractfile(PREFIX + "src/segam_osd_profiler.py")
            if member is None:
                self.fail("distribution is missing src/segam_osd_profiler.py")
            source = member.read().decode()
        self.assertIn('"manufacturer": "GSM"', source)
        self.assertIn('"manufacturer": "GBT"', source)
        self.assertNotIn("detect_patterns", source)


if __name__ == "__main__":
    unittest.main()
