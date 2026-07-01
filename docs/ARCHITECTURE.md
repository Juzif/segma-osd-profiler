# Architecture

## Components

- `src/segam_osd_profiler.py` — main PyQt GUI and CLI backend.
- `src/segam_tray.py` — lightweight system tray utility.
- `src/segam_autostart.py` — login wrapper; applies saved defaults then execs tray.
- `packaging/desktop/*.desktop` — KDE launcher/autostart entries.
- `config/*.example.json` — example default/custom profile stores.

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

- `ddcutil` for VCP/DDC monitor settings.
- `kscreen-doctor` for KDE HDR/WCG/ICC state.
- `PyQt6` for GUI/tray.
