#!/usr/bin/env python3
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PackagingTests(unittest.TestCase):
    def test_installer_renders_desktop_paths_for_target_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home with spaces $cash "quote" \\slash `tick` %f %u %k %bare %'
            home.mkdir()
            env = os.environ.copy()
            env["HOME"] = str(home)
            result = subprocess.run(
                ["bash", str(ROOT / "scripts" / "install.sh")],
                cwd=ROOT,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            app_dir = home / ".local" / "share" / "applications"
            desktop_files = [
                app_dir / "m32uc-osd-profiles.desktop",
                app_dir / "m32uc-color-mode-tray.desktop",
                home / ".config" / "autostart" / "m32uc-color-mode-tray.desktop",
            ]
            app, tray, autostart = (path.read_text() for path in desktop_files)
            escaped_bin = str(home / ".local" / "bin")
            for old, new in (("\\", "\\\\\\\\"), ('"', '\\\\\\"'), ("$", "\\\\$"), ("`", "\\\\`"), ("%", "%%")):
                escaped_bin = escaped_bin.replace(old, new)
            self.assertIn(f'Exec="{escaped_bin}/m32uc-osd-profiles"', app)
            self.assertIn(f'Exec="{escaped_bin}/m32uc-color-mode-tray"', tray)
            self.assertIn(f'Exec="{escaped_bin}/blackrog-monitor-autostart"', autostart)
            validation = subprocess.run(
                ["desktop-file-validate", *(str(path) for path in desktop_files)],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(validation.returncode, 0, validation.stdout)


if __name__ == "__main__":
    unittest.main()
