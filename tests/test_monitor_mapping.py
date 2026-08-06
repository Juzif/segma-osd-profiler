#!/usr/bin/env python3
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import segam_osd_profiler as profiler


DDC_DETECT = """Display 1
   I2C bus:          /dev/i2c-7
   DRM connector:    card1-DP-1
   Monitor:          GSM:LG ULTRAGEAR+:TEST-LG-SERIAL

Display 2
   I2C bus:          /dev/i2c-8
   DRM connector:    card1-DP-2
   Monitor:          GBT:M32UC:TEST-GIGABYTE-SERIAL
"""

KSCREEN_OUTPUT = """Output: 1 DP-2 gigabyte-uuid
\tenabled
\tGeometry: 3414,0 2560x1440
\tHDR: disabled
\tWide Color Gamut: disabled
\tColor profile source: sRGB
Output: 2 DP-1 lg-uuid
\tenabled
\tGeometry: 0,0 3414x1440
\tHDR: enabled
\tWide Color Gamut: enabled
\tColor profile source: EDID
"""


class MonitorMappingTests(unittest.TestCase):
    def test_conflicting_cli_actions_are_rejected_before_hardware_access(self):
        with (
            patch.object(profiler, "apply_default_profiles") as apply_defaults,
            patch.object(profiler, "read_current_profile_snapshot") as read_current,
            self.assertRaises(SystemExit) as raised,
        ):
            profiler.cli_main(["--apply-defaults", "--current"])
        self.assertEqual(raised.exception.code, 2)
        apply_defaults.assert_not_called()
        read_current.assert_not_called()

    def test_monitor_labels_do_not_claim_fixed_display_order(self):
        for monitor in profiler.MONITORS.values():
            self.assertFalse(monitor["label"][0].isdigit())

    def test_supported_monitors_are_lg_and_gigabyte(self):
        self.assertEqual(set(profiler.MONITORS), {"lg", "gigabyte"})

    def test_ddc_detect_is_parsed_by_identity_not_display_order(self):
        routes = profiler.parse_ddc_detect(DDC_DETECT)
        self.assertEqual(
            routes,
            [
                {"display": "1", "connector": "DP-1", "identity": "GSM:LG ULTRAGEAR+:TEST-LG-SERIAL"},
                {"display": "2", "connector": "DP-2", "identity": "GBT:M32UC:TEST-GIGABYTE-SERIAL"},
            ],
        )
        self.assertEqual(
            profiler.resolve_monitor_route_from_text("lg", DDC_DETECT),
            {"ddc_display": "1", "kscreen_output": "DP-1"},
        )
        self.assertEqual(
            profiler.resolve_monitor_route_from_text("gigabyte", DDC_DETECT),
            {"ddc_display": "2", "kscreen_output": "DP-2"},
        )

    def test_near_match_monitor_identity_fails_closed(self):
        adversarial = DDC_DETECT.replace(
            "GBT:M32UC:TEST-GIGABYTE-SERIAL",
            "XXGBT:M32UCX:TEST-GIGABYTE-SERIAL",
        )
        with self.assertRaisesRegex(RuntimeError, "Could not detect"):
            profiler.resolve_monitor_route_from_text("gigabyte", adversarial)

    def test_duplicate_monitor_identity_fails_closed(self):
        duplicate = DDC_DETECT + """
Display 3
   I2C bus:  /dev/i2c-8
   DRM connector:           card1-DP-3
   Monitor:          GSM:LG ULTRAGEAR+:SECOND-LG
"""
        with self.assertRaisesRegex(RuntimeError, "multiple"):
            profiler.resolve_monitor_route_from_text("lg", duplicate)

    def test_runtime_route_resolution_is_not_cached(self):
        with patch.object(profiler, "check", return_value=DDC_DETECT) as check_mock:
            profiler.resolve_monitor_route("lg")
            profiler.resolve_monitor_route("lg")
        self.assertEqual(check_mock.call_count, 2)

    def test_invalid_profile_mode_fails_closed(self):
        profile = dict(profiler.FIXED_PROFILES["lg"]["LG Current HDR / Warm"])
        profile["mode"] = "corrupt-mode"
        with self.assertRaisesRegex(ValueError, "mode"):
            profiler.normalize_profile("lg", profile)

    def test_profile_numeric_values_reject_booleans_and_floats(self):
        for key, invalid in (("brightness", True), ("contrast", 12.9)):
            with self.subTest(key=key, value=invalid):
                profile = dict(profiler.FIXED_PROFILES["lg"]["LG Current HDR / Warm"])
                profile[key] = invalid
                with self.assertRaisesRegex(ValueError, key):
                    profiler.normalize_profile("lg", profile)

    def test_profile_missing_required_value_fails_closed(self):
        profile = dict(profiler.FIXED_PROFILES["lg"]["LG Current HDR / Warm"])
        del profile["brightness"]
        with self.assertRaisesRegex(ValueError, "brightness"):
            profiler.normalize_profile("lg", profile)

    def test_invalid_custom_config_blocks_load_and_save_without_overwrite(self):
        invalid = {
            "lg": {"Broken": {"name": "Broken", "mode": "hdr"}},
            "gigabyte": {},
            "samsung": {"Legacy": {"note": "preserve me"}},
        }
        original = json.dumps(invalid, indent=2) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            custom_file = config_dir / "custom-profiles.json"
            custom_file.write_text(original)
            with patch.object(profiler, "CONFIG_DIR", config_dir), patch.object(profiler, "CUSTOM_FILE", custom_file):
                with self.assertRaisesRegex(RuntimeError, "custom profile configuration"):
                    profiler.load_custom_profiles()
                with self.assertRaisesRegex(RuntimeError, "custom profile configuration"):
                    profiler.save_custom_profiles({"lg": {}, "gigabyte": {}})
            self.assertEqual(custom_file.read_text(), original)

    def test_default_save_is_atomic_on_replace_failure(self):
        defaults = profiler.builtin_default_profiles()
        original = json.dumps(defaults, indent=2, sort_keys=True) + "\n"
        changed = dict(defaults["lg"])
        changed["brightness"] = 42
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            default_file = config_dir / "default-profiles.json"
            default_file.write_text(original)
            with patch.object(profiler, "CONFIG_DIR", config_dir), patch.object(profiler, "DEFAULT_FILE", default_file), patch.object(profiler.os, "replace", side_effect=OSError("simulated replace failure")):
                with self.assertRaisesRegex(OSError, "simulated replace failure"):
                    profiler.save_default_profile("lg", changed)
            self.assertEqual(default_file.read_text(), original)

    def test_malformed_default_config_fails_closed_and_is_preserved(self):
        malformed = "{not valid json\n"
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            default_file = config_dir / "default-profiles.json"
            default_file.write_text(malformed)
            with patch.object(profiler, "CONFIG_DIR", config_dir), patch.object(profiler, "DEFAULT_FILE", default_file):
                with self.assertRaisesRegex(RuntimeError, "default profile configuration"):
                    profiler.load_default_profiles()
                with self.assertRaisesRegex(RuntimeError, "default profile configuration"):
                    profiler.save_default_profile("lg", profiler.FIXED_PROFILES["lg"]["LG Current HDR / Warm"])
            self.assertEqual(default_file.read_text(), malformed)

    def test_saving_default_preserves_unknown_monitor_sections(self):
        legacy = profiler.builtin_default_profiles()
        legacy["samsung"] = {"name": "Legacy Samsung profile", "brightness": 77}
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            default_file = config_dir / "default-profiles.json"
            default_file.write_text(json.dumps(legacy))
            profile = profiler.FIXED_PROFILES["lg"]["LG Current HDR / Warm"]
            with patch.object(profiler, "CONFIG_DIR", config_dir), patch.object(profiler, "DEFAULT_FILE", default_file):
                profiler.save_default_profile("lg", profile)
            saved = json.loads(default_file.read_text())
        self.assertEqual(saved["samsung"], legacy["samsung"])

    def test_unknown_vcp_color_value_fails_closed(self):
        text = "VCP code 0x14 (Select color preset): 0x99 (sl=0x99)"
        with self.assertRaisesRegex(RuntimeError, "color preset"):
            profiler.parse_current_values("lg", text)

    def test_incomplete_vcp_snapshot_fails_closed(self):
        text = """VCP code 0x10 (Brightness): current value = 90
VCP code 0x12 (Contrast): current value = 70
"""
        with self.assertRaisesRegex(RuntimeError, "color"):
            profiler.parse_current_values("lg", text)

    def test_missing_kde_hdr_state_fails_closed(self):
        malformed = """Output: 1 DP-1 enabled connected priority 1 DisplayPort Modes: 0:5120x2160@165*
\tColor profile source: EDID
"""
        with self.assertRaisesRegex(RuntimeError, "HDR state"):
            profiler.parse_kde_mode(malformed, "DP-1", supports_hdr=True, supports_icc=False)

    def test_lg_hdr_disabled_requires_explicit_srgb_source(self):
        valid = """Output: 1 DP-1 enabled connected
\tHDR: disabled
\tColor profile source: sRGB
"""
        self.assertEqual(
            profiler.parse_kde_mode(valid, "DP-1", supports_hdr=True, supports_icc=False),
            "sdr_srgb",
        )
        for source_line in (
            "",
            "\tColor profile source: ICC\n",
            "\tColor profile source: EDID\n",
            "\tColor profile source: unknown\n",
        ):
            with self.subTest(source=source_line.strip() or "missing"):
                invalid = f"Output: 1 DP-1 enabled connected\n\tHDR: disabled\n{source_line}"
                with self.assertRaisesRegex(RuntimeError, "color profile source"):
                    profiler.parse_kde_mode(invalid, "DP-1", supports_hdr=True, supports_icc=False)

    def test_lg_exposes_verified_controls_and_modes(self):
        lg = profiler.MONITORS["lg"]
        self.assertTrue(lg["supports_kde_hdr"])
        self.assertFalse(lg["supports_icc"])
        self.assertFalse(lg["supports_sharpness"])
        self.assertEqual(lg["color_presets"]["4000K Warm"], "3")
        self.assertEqual(profiler.allowed_modes("lg"), ["hdr", "sdr_srgb", "ddc_only"])

    def test_gigabyte_retains_icc_hdr_and_sharpness(self):
        gigabyte = profiler.MONITORS["gigabyte"]
        self.assertTrue(gigabyte["supports_kde_hdr"])
        self.assertTrue(gigabyte["supports_icc"])
        self.assertTrue(gigabyte["supports_sharpness"])
        self.assertEqual(
            profiler.allowed_modes("gigabyte"),
            ["hdr", "sdr_icc", "sdr_srgb", "ddc_only"],
        )

    def test_kde_mode_is_parsed_by_connector_name(self):
        self.assertEqual(
            profiler.parse_kde_mode(KSCREEN_OUTPUT, "DP-1", supports_hdr=True, supports_icc=False),
            "hdr",
        )
        self.assertEqual(
            profiler.parse_kde_mode(KSCREEN_OUTPUT, "DP-2", supports_hdr=True, supports_icc=True),
            "sdr_srgb",
        )

    def test_builtin_defaults_cover_lg_and_gigabyte(self):
        defaults = profiler.builtin_default_profiles()
        self.assertEqual(set(defaults), {"lg", "gigabyte"})
        self.assertIn(defaults["lg"]["name"], profiler.FIXED_PROFILES["lg"])
        self.assertIn(defaults["gigabyte"]["name"], profiler.FIXED_PROFILES["gigabyte"])


if __name__ == "__main__":
    unittest.main()
