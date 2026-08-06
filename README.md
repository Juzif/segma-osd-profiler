# Segam OSD Profiler

Segam OSD Profiler is a local KDE/Linux monitor profile controller built for BLACKROG. It provides a PyQt GUI for monitor OSD/DDC settings and KDE HDR/ICC color modes, plus a tray utility that applies saved defaults at login and toggles the profiler window.

## Supported local setup

- LG UltraGear+ 45GX950A-B (`GSM:LG ULTRAGEAR+`)
- Gigabyte M32UC (`GBT:M32UC`)
- KDE Plasma/Wayland on Kubuntu/Linux

The app does **not** assume fixed DDC display numbers or DP connector numbers. It parses `ddcutil detect --brief`, requires an exact EDID manufacturer/model match (`GSM` + `LG ULTRAGEAR+`, or `GBT` + `M32UC`), and derives the current DDC display and KDE connector. Serial suffixes are ignored. Missing, duplicate, malformed, or near-match identities fail closed, so cable or connector reordering cannot silently apply a profile to the wrong monitor.

Current verified routing is:

- LG: DDC display 1, `DP-1`
- Gigabyte: DDC display 2, `DP-2`

## Current safe defaults

- LG: `LG Current HDR / Warm` — HDR/WCG, brightness 90, contrast 70, 4000K
- Gigabyte: `Gigabyte Current SDR / Punchy` — SDR/sRGB, brightness 100, contrast 80, sharpness 6, 9300K

Defaults live at:

```text
~/.config/m32uc-osd-profiles/default-profiles.json
```

The historical directory and executable names remain unchanged for compatibility with existing launchers and autostart entries.

## Install

Install OS dependencies first:

```bash
sudo apt install python3-pyqt6 ddcutil ddcui i2c-tools desktop-file-utils
```

Then install the app from this repo:

```bash
./scripts/install.sh
```

Start the tray immediately:

```bash
~/.local/bin/m32uc-color-mode-tray
```

The KDE autostart entry runs:

```text
~/.local/bin/blackrog-monitor-autostart
```

That wrapper validates the complete saved default configuration, applies it, and then starts the tray. Existing configuration files are parsed strictly: malformed JSON, missing supported-monitor sections, invalid values, or unknown modes stop the operation before the first hardware write. Saves preserve unknown legacy sections and use atomic file replacement.

Desktop launcher paths are rendered from the target user's `$HOME` during installation; the repository does not contain a hard-coded user home path.

## Tray behavior

- Left-click tray icon: open/close Segam OSD Profiler
- Right-click tray icon: Config, About, Exit
- Profile switching is intentionally handled in the main GUI, not the tray menu

## CLI

```bash
m32uc-osd-profiles --defaults
m32uc-osd-profiles --apply-defaults
m32uc-osd-profiles --monitor lg --current
m32uc-osd-profiles --monitor gigabyte --current
m32uc-osd-profiles --monitor lg --apply-fixed "LG Current HDR / Warm"
m32uc-osd-profiles --monitor gigabyte --apply-fixed "Gigabyte Current SDR / Punchy"
```

Action selectors are mutually exclusive. Combining options such as `--apply-defaults`, `--current`, or `--apply-fixed` is rejected before any monitor access.

## Verified DDC behavior

### LG UltraGear+ 45GX950A-B

Verified controls:

- Brightness (`0x10`)
- Contrast (`0x12`)
- Color preset (`0x14`)
- 4000K (`3`), 6500K (`5`), 9300K (`8`), User 1 (`11`)
- No dependable DDC sharpness control
- KDE HDR/WCG is supported; there is no LG-specific ICC profile configured

The monitor's capabilities text omits 4000K, but the live monitor reports `sl=0x03`; the app supports that verified readback value.

### Gigabyte M32UC

Verified reliable color values:

- `5` → 6500K / D65
- `6` → 7500K
- `8` → 9300K
- `11` → User 1

The app uses `ddcutil --noverify setvcp` because this monitor can apply a value but report `DDCRC_VERIFY` during ddcutil's built-in verification. Brightness, contrast, color, sharpness, HDR/WCG and the official Gigabyte ICC workflow remain supported.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Distribution archive

Stage the intended release files, then build the canonical reproducible archive:

```bash
git add <release-files>
./scripts/build-dist.sh
```

Output:

```text
dist/segam-osd-profiler.tar.gz
```

The archive is exported exclusively from the Git index, so ignored and untracked workspace files cannot enter it. It uses deterministic ordering, timestamps, ownership, permissions, and gzip metadata, and includes the staged source, packaging files, documentation, installer, and tests.

## Repository safety

Do not commit personal access tokens, credentials, or monitor serial numbers. Test fixtures use synthetic serial values.
