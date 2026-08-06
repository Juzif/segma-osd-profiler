# Architecture

## Components

- `src/segam_osd_profiler.py` — main PyQt GUI and CLI backend.
- `src/segam_tray.py` — lightweight system tray utility.
- `src/segam_autostart.py` — login wrapper; applies saved defaults then execs tray.
- `packaging/desktop/*.desktop` — portable KDE launcher/autostart templates rendered with the target user's install path.
- `config/*.example.json` — example default/custom profile stores.
- `scripts/build-dist.sh` — reproducible Git-index-only release-archive builder.

## Runtime install paths

```text
~/.local/bin/m32uc-osd-profiles
~/.local/bin/m32uc-color-mode-tray
~/.local/bin/blackrog-monitor-autostart
~/.local/share/applications/m32uc-osd-profiles.desktop
~/.local/share/applications/m32uc-color-mode-tray.desktop
~/.config/autostart/m32uc-color-mode-tray.desktop
~/.config/m32uc-osd-profiles/default-profiles.json
~/.config/m32uc-osd-profiles/custom-profiles.json
```

## Backend tools

- `ddcutil` for VCP/DDC monitor settings and identity-based route discovery.
- `kscreen-doctor` for KDE HDR/WCG/ICC state.
- `PyQt6` for GUI/tray.

## Monitor routing

`src/segam_osd_profiler.py` parses `ddcutil detect --brief`, splits each identity into manufacturer/model/serial fields, and requires an exact case-insensitive manufacturer/model match. It derives both the current DDC display number and DRM/KScreen connector. Missing, duplicate, malformed, and near-match identities fail closed; serial values are neither required nor stored. KDE snapshots also fail closed: an HDR-disabled state requires an explicit `sRGB` source, while `ICC` is accepted only for monitors whose profile model supports it.

## Configuration safety

Existing JSON profile stores are parsed strictly before load, apply, or save. The app rejects malformed JSON, invalid supported-monitor sections, non-integer controls, unsupported modes, and incomplete profiles. Unknown legacy top-level sections are preserved. Successful saves use fsync-backed temporary files and atomic `os.replace`; a failed save leaves the original file untouched.

## Tests

- `tests/test_monitor_mapping.py` verifies exact identity routing, ambiguity rejection, strict KDE/DDC snapshots, profile validation, fail-closed configuration, atomic saves, capability-driven modes, and built-in defaults.
- `tests/test_packaging.py` performs an isolated installation and verifies target-user launcher paths.
- `tests/test_distribution.py` verifies that the canonical archive contains current routing code, packaging, and tests.
