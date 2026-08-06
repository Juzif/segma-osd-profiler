#!/usr/bin/env python3
"""Friendly profile-based controller for BLACKROG monitors.

Backends:
- ddcutil for monitor OSD/DDC controls
- kscreen-doctor for KDE HDR/ICC color-management modes where supported
"""

import argparse
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

OFFICIAL_M32UC_ICM = os.path.expanduser("~/.local/share/icc/GIGABYTE-M32UC-official-221027.icm")
CONFIG_DIR = Path.home() / ".config" / "m32uc-osd-profiles"
CUSTOM_FILE = CONFIG_DIR / "custom-profiles.json"
DEFAULT_FILE = CONFIG_DIR / "default-profiles.json"

MONITORS = {
    "lg": {
        "id": "lg",
        "label": "LG UltraGear+ 45GX950A-B / auto-detected",
        "short": "LG UltraGear+ 45GX950A-B",
        "manufacturer": "GSM",
        "model": "LG ULTRAGEAR+",
        "supports_kde_hdr": True,
        "supports_icc": False,
        "supports_sharpness": False,
        "supports_color": True,
        "hdr_sdr_brightness": 400,
        "hdr_max_brightness": 465,
        # The live LG reports 4000K (0x03), even though its capabilities string
        # only advertises 6500K, 9300K and User 1. Readback confirms 0x03.
        "color_presets": {
            "4000K Warm": "3",
            "6500K / D65 True Color": "5",
            "9300K Very Cool / Punchy": "8",
            "User 1": "11",
        },
        "color_readback": {
            "03": "4000K Warm", "3": "4000K Warm",
            "05": "6500K / D65 True Color", "5": "6500K / D65 True Color",
            "08": "9300K Very Cool / Punchy", "8": "9300K Very Cool / Punchy",
            "0b": "User 1", "b": "User 1", "11": "User 1",
        },
    },
    "gigabyte": {
        "id": "gigabyte",
        "label": "Gigabyte M32UC / auto-detected",
        "short": "Gigabyte M32UC",
        "manufacturer": "GBT",
        "model": "M32UC",
        "supports_kde_hdr": True,
        "supports_icc": True,
        "supports_sharpness": True,
        "supports_color": True,
        "hdr_sdr_brightness": 400,
        "hdr_max_brightness": 465,
        # M32UC DDC reality check on this unit: advertised Native/5000K values
        # map incorrectly. These decimal values were verified with readback.
        "color_presets": {
            "6500K / D65 True Color": "5",
            "7500K Cool": "6",
            "9300K Very Cool / Punchy": "8",
            "User 1": "11",
        },
        "color_readback": {
            "05": "6500K / D65 True Color", "5": "6500K / D65 True Color",
            "06": "7500K Cool", "6": "7500K Cool",
            "08": "9300K Very Cool / Punchy", "8": "9300K Very Cool / Punchy",
            "0b": "User 1", "b": "User 1", "11": "User 1",
        },
    },
}

MODE_LABELS = {
    "hdr": "HDR / EDID / Wide Gamut",
    "sdr_icc": "SDR / Official Gigabyte ICM — Gigabyte only",
    "sdr_srgb": "SDR / sRGB / accuracy",
    "ddc_only": "Monitor OSD only / leave KDE mode unchanged",
}

FIXED_PROFILES = {
    "lg": {
        "LG Current HDR / Warm": {
            "name": "LG Current HDR / Warm", "mode": "hdr",
            "brightness": 90, "contrast": 70, "sharpness": 0,
            "color": "4000K Warm",
            "desc": "Matches the verified current LG state: HDR/WCG, warm 4000K OSD preset, brightness 90 and contrast 70.",
        },
        "LG HDR / True Color": {
            "name": "LG HDR / True Color", "mode": "hdr",
            "brightness": 90, "contrast": 70, "sharpness": 0,
            "color": "6500K / D65 True Color",
            "desc": "HDR/WCG with the LG at neutral D65/6500K for balanced gaming and video.",
        },
        "LG SDR / True Color": {
            "name": "LG SDR / True Color", "mode": "sdr_srgb",
            "brightness": 80, "contrast": 70, "sharpness": 0,
            "color": "6500K / D65 True Color",
            "desc": "HDR off, KDE sRGB accuracy and LG D65/6500K for ordinary SDR desktop work.",
        },
        "LG Vivid / Cool": {
            "name": "LG Vivid / Cool", "mode": "hdr",
            "brightness": 90, "contrast": 75, "sharpness": 0,
            "color": "9300K Very Cool / Punchy",
            "desc": "Cooler, more vivid HDR presentation. Less color-accurate than the D65 profile.",
        },
        "LG Night / Comfortable": {
            "name": "LG Night / Comfortable", "mode": "sdr_srgb",
            "brightness": 35, "contrast": 60, "sharpness": 0,
            "color": "4000K Warm",
            "desc": "Warm, dim SDR profile for evening and low-light use.",
        },
    },
    "gigabyte": {
        "Gigabyte Current SDR / Punchy": {
            "name": "Gigabyte Current SDR / Punchy", "mode": "sdr_srgb",
            "brightness": 100, "contrast": 80, "sharpness": 6,
            "color": "9300K Very Cool / Punchy",
            "desc": "Matches the verified current Gigabyte state: SDR/sRGB, brightness 100, contrast 80, sharpness 6 and 9300K.",
        },
        "Official ICM / True Color SDR": {
            "name": "Official ICM / True Color SDR", "mode": "sdr_icc",
            "brightness": 80, "contrast": 50, "sharpness": 5,
            "color": "6500K / D65 True Color",
            "desc": "HDR off, official Gigabyte ICM active, D65/6500K, neutral contrast. Best default for accurate SDR color.",
        },
        "HDR Gaming / Video": {
            "name": "HDR Gaming / Video", "mode": "hdr",
            "brightness": 90, "contrast": 55, "sharpness": 6,
            "color": "7500K Cool",
            "desc": "HDR on, EDID/HDR metadata, WCG on, bright backlight and 7500K gaming-style color.",
        },
        "Super Bright Work": {
            "name": "Super Bright Work", "mode": "hdr",
            "brightness": 100, "contrast": 55, "sharpness": 5,
            "color": "6500K / D65 True Color",
            "desc": "Bright desktop mode for daylight. Comfortable and bright, not strict color-critical mode.",
        },
        "Super Color / Punchy": {
            "name": "Super Color / Punchy", "mode": "hdr",
            "brightness": 90, "contrast": 65, "sharpness": 6,
            "color": "9300K Very Cool / Punchy",
            "desc": "More vivid/cool/punchy. Less accurate than Official ICM / True Color SDR.",
        },
        "Night / Comfortable": {
            "name": "Night / Comfortable", "mode": "sdr_srgb",
            "brightness": 35, "contrast": 45, "sharpness": 5,
            "color": "6500K / D65 True Color",
            "desc": "Dim low-brightness comfort mode. M32UC 5000K DDC is unreliable, so this uses 6500K.",
        },
    },
}


def run(cmd):
    return subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)


def check(cmd, label):
    p = run(cmd)
    if p.returncode != 0:
        raise RuntimeError(f"{label} failed:\n$ {' '.join(cmd)}\n\n{p.stdout}")
    return p.stdout


def parse_ddc_detect(text):
    """Parse ddcutil's brief output without relying on display order."""
    routes = []
    pattern = r"^Display\s+(\d+)\s*$\n(.*?)(?=^Display\s+\d+\s*$|\Z)"
    for match in re.finditer(pattern, text, re.M | re.S):
        display, block = match.groups()
        connector_match = re.search(r"^\s*DRM connector:\s*(\S+)", block, re.M)
        identity_match = re.search(r"^\s*Monitor:\s*(.+?)\s*$", block, re.M)
        if not connector_match or not identity_match:
            continue
        connector = re.sub(r"^card\d+-", "", connector_match.group(1))
        routes.append({
            "display": display,
            "connector": connector,
            "identity": identity_match.group(1).strip(),
        })
    return routes


def resolve_monitor_route_from_text(monitor_id, text):
    mon = MONITORS[monitor_id]
    matches = []
    for route in parse_ddc_detect(text):
        fields = route["identity"].split(":", 2)
        if len(fields) < 2:
            continue
        manufacturer, model = (field.strip().casefold() for field in fields[:2])
        if manufacturer == mon["manufacturer"].casefold() and model == mon["model"].casefold():
            matches.append(route)
    if len(matches) > 1:
        raise RuntimeError(f"Detected multiple {mon['short']} monitors; refusing ambiguous routing")
    if len(matches) == 1:
        route = matches[0]
        return {"ddc_display": route["display"], "kscreen_output": route["connector"]}
    raise RuntimeError(f"Could not detect {mon['short']} with ddcutil")


def resolve_monitor_route(monitor_id):
    text = check(["ddcutil", "detect", "--brief"], "ddcutil detect")
    return resolve_monitor_route_from_text(monitor_id, text)


def ddc_get(monitor_id, *codes):
    d = resolve_monitor_route(monitor_id)["ddc_display"]
    return check(["ddcutil", "--display", d, "getvcp", *codes], "ddcutil getvcp")


def ddc_set(monitor_id, code, value):
    d = resolve_monitor_route(monitor_id)["ddc_display"]
    # Both monitors can apply writes while ddcutil's built-in verification is flaky.
    return check(["ddcutil", "--display", d, "--noverify", "setvcp", code, str(value)], f"ddcutil setvcp {code}")


def apply_kde_mode(monitor_id, mode):
    mon = MONITORS[monitor_id]
    out = resolve_monitor_route(monitor_id)["kscreen_output"]
    if mode == "ddc_only":
        return ""
    if mon["supports_kde_hdr"] and mode == "hdr":
        return check([
            "kscreen-doctor",
            f"output.{out}.iccprofile.", f"output.{out}.colorProfileSource.EDID",
            f"output.{out}.hdr.enable", f"output.{out}.wcg.enable",
            f"output.{out}.colorPowerTradeoff.preferAccuracy",
            f"output.{out}.sdrGamut.0", f"output.{out}.sdr-brightness.{mon['hdr_sdr_brightness']}",
            f"output.{out}.maxBrightnessOverride.{mon['hdr_max_brightness']}",
        ], "KDE HDR mode")
    if mon["supports_icc"] and mode == "sdr_icc":
        if not os.path.exists(OFFICIAL_M32UC_ICM):
            raise RuntimeError(f"Official ICM profile is missing: {OFFICIAL_M32UC_ICM}")
        return check([
            "kscreen-doctor",
            f"output.{out}.hdr.disable", f"output.{out}.wcg.disable",
            f"output.{out}.iccprofile.{OFFICIAL_M32UC_ICM}",
            f"output.{out}.colorProfileSource.ICC",
            f"output.{out}.colorPowerTradeoff.preferAccuracy",
        ], "KDE SDR/ICC mode")
    # Generic SDR/sRGB accuracy for either supported monitor.
    return check([
        "kscreen-doctor",
        f"output.{out}.hdr.disable", f"output.{out}.wcg.disable",
        f"output.{out}.iccprofile.", f"output.{out}.colorProfileSource.sRGB",
        f"output.{out}.colorPowerTradeoff.preferAccuracy",
    ], "KDE SDR/sRGB mode")


def allowed_modes(monitor_id):
    mon = MONITORS[monitor_id]
    modes = []
    if mon["supports_kde_hdr"]:
        modes.append("hdr")
    if mon["supports_icc"]:
        modes.append("sdr_icc")
    return modes + ["sdr_srgb", "ddc_only"]


def normalize_profile(monitor_id, profile):
    mon = MONITORS[monitor_id]
    p = copy.deepcopy(profile)
    required = ["mode", "brightness", "contrast", "color"]
    if mon["supports_sharpness"]:
        required.append("sharpness")
    for key in required:
        if key not in p:
            raise ValueError(f"Profile for {mon['short']} is missing required value: {key}")

    def bounded_int(key, minimum, maximum):
        value = p[key]
        if type(value) is not int:
            raise ValueError(f"Invalid {key} for {mon['short']}: {value!r}; expected an integer")
        if not minimum <= value <= maximum:
            raise ValueError(f"Invalid {key} for {mon['short']}: {value}")
        return value

    p["monitor"] = monitor_id
    p["brightness"] = bounded_int("brightness", 0, 100)
    p["contrast"] = bounded_int("contrast", 0, 100)
    p["sharpness"] = bounded_int("sharpness", 0, 10) if mon["supports_sharpness"] else 0
    if p["color"] not in mon["color_presets"]:
        raise ValueError(f"Invalid color preset for {mon['short']}: {p['color']!r}")
    if p["mode"] not in allowed_modes(monitor_id):
        raise ValueError(f"Invalid mode for {mon['short']}: {p['mode']!r}")
    p["name"] = str(p.get("name") or "Custom Profile")
    p["desc"] = str(p.get("desc") or "")
    return p


def apply_profile(monitor_id, profile):
    mon = MONITORS[monitor_id]
    p = normalize_profile(monitor_id, profile)
    apply_kde_mode(monitor_id, p["mode"])
    time.sleep(0.8)
    if mon["supports_color"]:
        ddc_set(monitor_id, "14", mon["color_presets"][p["color"]])
        time.sleep(0.2)
    ddc_set(monitor_id, "10", p["brightness"])
    time.sleep(0.15)
    ddc_set(monitor_id, "12", p["contrast"])
    time.sleep(0.15)
    if mon["supports_sharpness"]:
        ddc_set(monitor_id, "87", p["sharpness"])
    return p


def parse_current_values(monitor_id, text):
    mon = MONITORS[monitor_id]
    vals = {}
    for key, code in [("brightness", "10"), ("contrast", "12"), ("sharpness", "87")]:
        m = re.search(rf"VCP code 0x{code.lower()}.*?current value =\s*(\d+)", text, re.I)
        if m:
            vals[key] = int(m.group(1))
    m = re.search(r"VCP code 0x14.*?\(.*?0x([0-9a-fA-F]+).*?\)", text)
    if not m:
        m = re.search(r"sl=0x([0-9a-fA-F]+)", text)
    if m:
        code = m.group(1).lower()
        if code not in mon["color_readback"]:
            raise RuntimeError(f"Monitor reported unknown color preset VCP value 0x{code}")
        vals["color"] = mon["color_readback"][code]
    required = ["brightness", "contrast", "color"]
    if mon["supports_sharpness"]:
        required.append("sharpness")
    missing = [key for key in required if key not in vals]
    if missing:
        raise RuntimeError(f"Monitor snapshot is missing required values: {', '.join(missing)}")
    return vals


def parse_kde_mode(text, connector, supports_hdr, supports_icc):
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    block = ""
    for candidate in re.split(r"(?=^Output:)", text, flags=re.M):
        header = re.match(r"^Output:\s+\d+\s+(\S+)", candidate)
        if header and header.group(1) == connector:
            block = candidate
            break
    if not block:
        raise RuntimeError(f"KDE output {connector} was not found")
    hdr = re.search(r"\tHDR: ([^\n]+)", block)
    source = re.search(r"\tColor profile source: ([^\n]+)", block)
    if supports_hdr:
        if not hdr:
            raise RuntimeError(f"KDE output {connector} did not report HDR state")
        hdr_state = hdr.group(1).strip()
        if hdr_state not in {"enabled", "disabled"}:
            raise RuntimeError(f"KDE output {connector} reported unknown HDR state: {hdr_state}")
        if hdr_state == "enabled":
            return "hdr"
    if not source:
        raise RuntimeError(f"KDE output {connector} did not report color profile source")
    profile_source = source.group(1).strip()
    if profile_source == "ICC":
        if supports_icc:
            return "sdr_icc"
        raise RuntimeError(f"KDE output {connector} reported unsupported color profile source: {profile_source}")
    if profile_source != "sRGB":
        raise RuntimeError(f"KDE output {connector} reported unknown color profile source: {profile_source}")
    return "sdr_srgb"


def current_kde_mode(monitor_id):
    mon = MONITORS[monitor_id]
    out = check(["kscreen-doctor", "-o"], "kscreen-doctor -o")
    connector = resolve_monitor_route(monitor_id)["kscreen_output"]
    return parse_kde_mode(out, connector, mon["supports_kde_hdr"], mon["supports_icc"])


def read_current_profile_snapshot(monitor_id, name="Current monitor state"):
    codes = ["10", "12", "14"] + (["87"] if MONITORS[monitor_id]["supports_sharpness"] else [])
    vals = parse_current_values(monitor_id, ddc_get(monitor_id, *codes))
    return normalize_profile(monitor_id, {
        "name": name,
        "mode": current_kde_mode(monitor_id),
        "brightness": vals["brightness"],
        "contrast": vals["contrast"],
        "sharpness": vals.get("sharpness", 0),
        "color": vals["color"],
        "desc": "Snapshot captured from current monitor/KDE state.",
    })


def _read_json_object(path, label):
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Invalid {label}: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"Invalid {label}: top-level JSON value must be an object")
    return data


def load_custom_profiles():
    if not CUSTOM_FILE.exists():
        return {}
    data = _read_json_object(CUSTOM_FILE, "custom profile configuration")
    out = {}
    for mon_id in MONITORS:
        out[mon_id] = {}
        src = data.get(mon_id, {})
        if not isinstance(src, dict):
            raise RuntimeError(f"Invalid custom profile configuration: {mon_id} section must be an object")
        for name, prof in src.items():
            if not isinstance(prof, dict):
                raise RuntimeError(f"Invalid custom profile configuration: {mon_id}/{name} must be an object")
            try:
                out[mon_id][name] = normalize_profile(mon_id, prof)
            except ValueError as exc:
                raise RuntimeError(f"Invalid custom profile configuration for {mon_id}/{name}: {exc}") from exc
    return out


def _load_raw_json_dict(path, label):
    if not path.exists():
        return {}
    return _read_json_object(path, label)


def _write_json_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def save_custom_profiles(profiles):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if CUSTOM_FILE.exists():
        load_custom_profiles()
    clean = {mon: {name: normalize_profile(mon, prof) for name, prof in profiles.get(mon, {}).items()} for mon in MONITORS}
    preserved = _load_raw_json_dict(CUSTOM_FILE, "custom profile configuration")
    preserved.update(clean)
    _write_json_atomic(CUSTOM_FILE, preserved)


def builtin_default_profiles():
    return {
        "lg": normalize_profile("lg", FIXED_PROFILES["lg"]["LG Current HDR / Warm"]),
        "gigabyte": normalize_profile("gigabyte", FIXED_PROFILES["gigabyte"]["Gigabyte Current SDR / Punchy"]),
    }


def load_default_profiles():
    if not DEFAULT_FILE.exists():
        return builtin_default_profiles()
    data = _read_json_object(DEFAULT_FILE, "default profile configuration")
    defaults = {}
    for mon_id in MONITORS:
        profile = data.get(mon_id)
        if not isinstance(profile, dict):
            raise RuntimeError(f"Invalid default profile configuration: missing or invalid {mon_id} section")
        try:
            defaults[mon_id] = normalize_profile(mon_id, profile)
        except ValueError as exc:
            raise RuntimeError(f"Invalid default profile configuration for {mon_id}: {exc}") from exc
    return defaults


def save_default_profile(monitor_id, profile):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    defaults = load_default_profiles()
    defaults[monitor_id] = normalize_profile(monitor_id, profile)
    preserved = _load_raw_json_dict(DEFAULT_FILE, "default profile configuration")
    preserved.update(defaults)
    _write_json_atomic(DEFAULT_FILE, preserved)
    return defaults[monitor_id]


def apply_default_profiles():
    defaults = load_default_profiles()
    applied = {}
    for mon_id in MONITORS:
        applied[mon_id] = apply_profile(mon_id, defaults[mon_id])
    return applied


def list_profiles_payload():
    custom = load_custom_profiles()
    defaults = load_default_profiles()
    payload = {"monitors": MONITORS, "defaults": defaults, "profiles": {}}
    for mon_id in MONITORS:
        payload["profiles"][mon_id] = {
            "fixed": {name: normalize_profile(mon_id, prof) for name, prof in FIXED_PROFILES[mon_id].items()},
            "custom": custom.get(mon_id, {}),
        }
    return payload


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Segam OSD Profiler")
        self.setWindowIcon(QIcon.fromTheme("video-display"))
        self.custom_profiles = load_custom_profiles()
        self.default_profiles = load_default_profiles()
        for mon in MONITORS:
            self.custom_profiles.setdefault(mon, {})
        self.revert_snapshot = None

        root = QWidget(); self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        intro = QLabel("Choose a monitor at the top. Fixed profile buttons apply known presets immediately. Manual controls do not auto-apply; use Apply Preview / Revert / Save Custom Profile.")
        intro.setWordWrap(True); layout.addWidget(intro)

        monitor_row = QHBoxLayout()
        monitor_row.addWidget(QLabel("Target monitor:"))
        self.monitor_combo = QComboBox()
        for mon_id, mon in MONITORS.items():
            self.monitor_combo.addItem(mon["label"], mon_id)
        self.monitor_combo.currentIndexChanged.connect(self.monitor_changed)
        monitor_row.addWidget(self.monitor_combo, 1)
        layout.addLayout(monitor_row)

        self.fixed_box = QGroupBox("Fixed standard profiles")
        self.fixed_grid = QGridLayout(self.fixed_box)
        layout.addWidget(self.fixed_box)

        edit_box = QGroupBox("Editable custom profile workspace")
        form = QFormLayout(edit_box)
        self.base_combo = QComboBox()
        load_base = QPushButton("Load selected profile into editor")
        load_base.clicked.connect(self.load_selected_into_editor)
        base_row = QWidget(); base_layout = QHBoxLayout(base_row); base_layout.setContentsMargins(0,0,0,0)
        base_layout.addWidget(self.base_combo); base_layout.addWidget(load_base)
        form.addRow("Profile loader", base_row)
        self.name_edit = QLineEdit(); form.addRow("Custom name", self.name_edit)
        self.mode_combo = QComboBox(); form.addRow("KDE color mode", self.mode_combo)
        self.brightness = self.make_slider_spin(0, 100)
        self.contrast = self.make_slider_spin(0, 100)
        self.sharpness = self.make_slider_spin(0, 10)
        self.color_combo = QComboBox()
        form.addRow("Brightness", self.brightness["widget"])
        form.addRow("Contrast", self.contrast["widget"])
        self.sharpness_label = QLabel("Sharpness")
        form.addRow(self.sharpness_label, self.sharpness["widget"])
        form.addRow("Color preset", self.color_combo)
        layout.addWidget(edit_box)

        actions = QHBoxLayout()
        for text, cb in [
            ("Apply Preview", self.apply_editor_preview),
            ("Revert Preview", self.revert_preview),
            ("Save Custom Profile", self.save_editor_profile),
            ("Set Editor as Login Default", self.set_editor_as_default),
            ("Delete Selected Custom", self.delete_selected_custom),
            ("Refresh From Monitor", self.refresh_from_monitor),
        ]:
            b = QPushButton(text); b.clicked.connect(cb); actions.addWidget(b)
        layout.addLayout(actions)

        utilities = QHBoxLayout()
        open_kde = QPushButton("Open KDE Display Settings"); open_kde.clicked.connect(lambda: subprocess.Popen(["kioclient6", "exec", "kcm_kscreen.desktop"]))
        open_ddcui = QPushButton("Open Advanced ddcui"); open_ddcui.clicked.connect(lambda: subprocess.Popen(["ddcui"]))
        utilities.addWidget(open_kde); utilities.addWidget(open_ddcui); layout.addLayout(utilities)

        self.status = QLabel(""); self.status.setWordWrap(True); layout.addWidget(self.status)
        self.resize(900, 660)
        self.rebuild_for_monitor()

    def current_monitor(self):
        return self.monitor_combo.currentData() or "gigabyte"

    def make_slider_spin(self, low, high):
        wrapper = QWidget(); h = QHBoxLayout(wrapper); h.setContentsMargins(0,0,0,0)
        slider = QSlider(Qt.Orientation.Horizontal); slider.setRange(low, high)
        spin = QSpinBox(); spin.setRange(low, high)
        slider.valueChanged.connect(spin.setValue); spin.valueChanged.connect(slider.setValue)
        h.addWidget(slider); h.addWidget(spin)
        return {"widget": wrapper, "slider": slider, "spin": spin}

    def set_control_value(self, control, value):
        control["slider"].setValue(int(value)); control["spin"].setValue(int(value))

    def get_control_value(self, control):
        return int(control["spin"].value())

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def rebuild_for_monitor(self):
        mon_id = self.current_monitor(); mon = MONITORS[mon_id]
        self.clear_layout(self.fixed_grid)
        for idx, (name, profile) in enumerate(FIXED_PROFILES[mon_id].items()):
            btn = QPushButton(name); btn.setToolTip(profile["desc"])
            btn.clicked.connect(lambda checked=False, p=copy.deepcopy(profile), m=mon_id: self.apply_fixed_profile(m, p))
            self.fixed_grid.addWidget(btn, idx // 2, idx % 2)
        self.mode_combo.clear()
        for key in allowed_modes(mon_id):
            self.mode_combo.addItem(MODE_LABELS[key], key)
        self.color_combo.clear(); self.color_combo.addItems(mon["color_presets"].keys())
        self.sharpness["widget"].setEnabled(mon["supports_sharpness"])
        self.sharpness_label.setEnabled(mon["supports_sharpness"])
        self.populate_base_combo()
        first = next(iter(FIXED_PROFILES[mon_id].values()))
        self.load_profile_to_editor(first, rename_custom=True)

    def monitor_changed(self):
        self.revert_snapshot = None
        self.rebuild_for_monitor()

    def populate_base_combo(self):
        mon_id = self.current_monitor()
        self.base_combo.clear()
        for name in FIXED_PROFILES[mon_id]:
            self.base_combo.addItem(f"Fixed: {name}", ("fixed", name))
        for name in sorted(self.custom_profiles.get(mon_id, {})):
            self.base_combo.addItem(f"Custom: {name}", ("custom", name))

    def load_profile_to_editor(self, profile, rename_custom=False):
        mon_id = self.current_monitor()
        p = normalize_profile(mon_id, profile)
        if rename_custom and not p["name"].startswith("Custom - "):
            p["name"] = "Custom - " + p["name"]
        self.name_edit.setText(p["name"])
        idx = self.mode_combo.findData(p["mode"]); self.mode_combo.setCurrentIndex(max(0, idx))
        self.set_control_value(self.brightness, p["brightness"])
        self.set_control_value(self.contrast, p["contrast"])
        self.set_control_value(self.sharpness, p["sharpness"])
        self.color_combo.setCurrentText(p["color"])
        default_name = self.default_profiles.get(mon_id, {}).get("name", "unknown")
        self.status.setText(
            f"Loaded into editor only for {MONITORS[mon_id]['short']}: {p['name']}. Nothing was applied yet.\n"
            f"Current login default for this monitor: {default_name}"
        )

    def load_selected_into_editor(self):
        mon_id = self.current_monitor()
        kind, name = self.base_combo.currentData()
        src = FIXED_PROFILES[mon_id][name] if kind == "fixed" else self.custom_profiles[mon_id][name]
        self.load_profile_to_editor(src, rename_custom=(kind == "fixed"))

    def profile_from_editor(self):
        mon_id = self.current_monitor()
        return normalize_profile(mon_id, {
            "name": self.name_edit.text().strip() or "Custom Profile",
            "mode": self.mode_combo.currentData(),
            "brightness": self.get_control_value(self.brightness),
            "contrast": self.get_control_value(self.contrast),
            "sharpness": self.get_control_value(self.sharpness),
            "color": self.color_combo.currentText(),
            "desc": f"Custom profile for {MONITORS[mon_id]['short']}",
        })

    def apply_fixed_profile(self, mon_id, profile):
        try:
            self.revert_snapshot = read_current_profile_snapshot(mon_id, "Before fixed profile preview")
            applied = apply_profile(mon_id, profile)
            self.status.setText(f"Applied fixed profile to {MONITORS[mon_id]['short']}: {applied['name']}\n{applied['desc']}")
            self.load_profile_to_editor(applied, rename_custom=True)
        except Exception as e:
            QMessageBox.critical(self, "Failed to apply fixed profile", str(e))

    def apply_editor_preview(self):
        mon_id = self.current_monitor()
        try:
            self.revert_snapshot = read_current_profile_snapshot(mon_id, "Before custom preview")
            p = self.profile_from_editor()
            apply_profile(mon_id, p)
            self.status.setText(f"Applied preview to {MONITORS[mon_id]['short']}: {p['name']}\nIf you like it, Save Custom Profile. If not, Revert Preview.")
        except Exception as e:
            QMessageBox.critical(self, "Failed to apply preview", str(e))

    def revert_preview(self):
        if not self.revert_snapshot:
            QMessageBox.information(self, "Nothing to revert", "No preview snapshot has been captured yet.")
            return
        mon_id = self.revert_snapshot["monitor"]
        try:
            apply_profile(mon_id, self.revert_snapshot)
            self.status.setText(f"Reverted {MONITORS[mon_id]['short']} to previous state.")
            if mon_id == self.current_monitor():
                self.load_profile_to_editor(self.revert_snapshot, rename_custom=True)
        except Exception as e:
            QMessageBox.critical(self, "Failed to revert", str(e))

    def save_editor_profile(self):
        mon_id = self.current_monitor(); p = self.profile_from_editor()
        if p["name"] in FIXED_PROFILES[mon_id]:
            QMessageBox.warning(self, "Fixed profile protected", "That name belongs to a fixed profile. Choose a custom name.")
            return
        self.custom_profiles.setdefault(mon_id, {})[p["name"]] = p
        save_custom_profiles(self.custom_profiles)
        self.populate_base_combo()
        self.status.setText(f"Saved custom profile for {MONITORS[mon_id]['short']}: {p['name']}\nSaved at: {CUSTOM_FILE}")

    def set_editor_as_default(self):
        mon_id = self.current_monitor()
        p = self.profile_from_editor()
        saved = save_default_profile(mon_id, p)
        self.default_profiles = load_default_profiles()
        self.status.setText(
            f"Set login default for {MONITORS[mon_id]['short']}: {saved['name']}\n"
            f"This will be applied automatically at KDE login before the tray starts.\nSaved at: {DEFAULT_FILE}"
        )

    def delete_selected_custom(self):
        mon_id = self.current_monitor(); data = self.base_combo.currentData()
        if not data or data[0] != "custom":
            QMessageBox.information(self, "Select a custom profile", "Use the dropdown to select a Custom profile first.")
            return
        name = data[1]
        self.custom_profiles.get(mon_id, {}).pop(name, None)
        save_custom_profiles(self.custom_profiles)
        self.populate_base_combo()
        self.status.setText(f"Deleted custom profile for {MONITORS[mon_id]['short']}: {name}")

    def refresh_from_monitor(self):
        mon_id = self.current_monitor()
        try:
            snap = read_current_profile_snapshot(mon_id, f"Custom - Current {MONITORS[mon_id]['short']} State")
            self.load_profile_to_editor(snap, rename_custom=False)
        except Exception as e:
            QMessageBox.critical(self, "Refresh failed", str(e))


def cli_main(argv):
    parser = argparse.ArgumentParser(description="Segam OSD Profiler controller")
    parser.add_argument("--monitor", choices=MONITORS.keys(), default="gigabyte")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply-fixed", help="Apply a fixed profile and exit")
    action.add_argument("--apply-custom", help="Apply a custom profile and exit")
    action.add_argument("--current", action="store_true", help="Print current profile snapshot and exit")
    action.add_argument("--defaults", action="store_true", help="Print saved login defaults and exit")
    action.add_argument("--apply-defaults", action="store_true", help="Apply saved login defaults for all monitors and exit")
    action.add_argument("--list-fixed", action="store_true", help="List fixed profiles for selected monitor")
    action.add_argument("--list-profiles-json", action="store_true", help="List all fixed/custom/default profiles as JSON")
    args = parser.parse_args(argv)
    if args.list_fixed:
        print("\n".join(FIXED_PROFILES[args.monitor]))
        return 0
    if args.list_profiles_json:
        print(json.dumps(list_profiles_payload(), indent=2))
        return 0
    if args.defaults:
        print(json.dumps(load_default_profiles(), indent=2))
        return 0
    if args.apply_defaults:
        print(json.dumps(apply_default_profiles(), indent=2))
        return 0
    if args.current:
        print(json.dumps(read_current_profile_snapshot(args.monitor), indent=2))
        return 0
    if args.apply_fixed:
        if args.apply_fixed not in FIXED_PROFILES[args.monitor]:
            raise SystemExit(f"Unknown fixed profile for {args.monitor}: {args.apply_fixed}")
        print(json.dumps(apply_profile(args.monitor, FIXED_PROFILES[args.monitor][args.apply_fixed]), indent=2))
        return 0
    if args.apply_custom:
        custom = load_custom_profiles().get(args.monitor, {})
        if args.apply_custom not in custom:
            raise SystemExit(f"Unknown custom profile for {args.monitor}: {args.apply_custom}")
        print(json.dumps(apply_profile(args.monitor, custom[args.apply_custom]), indent=2))
        return 0
    app = QApplication(sys.argv)
    w = MainWindow(); w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(cli_main(sys.argv[1:]))




