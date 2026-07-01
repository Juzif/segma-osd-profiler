# Segam OSD Profiler

Segam OSD Profiler is a local KDE/Linux monitor profile controller built for BLACKROG.
It provides a friendly PyQt GUI for monitor OSD/DDC settings and KDE HDR/ICC color modes,
plus a small tray utility that applies saved defaults at login and toggles the profiler window.

## Supported local setup

- Monitor 1: Gigabyte M32UC on `ddcutil --display 1`, KDE output `DP-1`
- Monitor 2: Samsung U32R59x on `ddcutil --display 2`, KDE output `DP-2`
- KDE/Wayland on Kubuntu/Linux

## Current saved defaults

- Gigabyte M32UC: `Official ICM / True Color SDR`
- Samsung U32R59x: `Samsung True Color / 6500K`

Defaults live at:

```text
~/.config/m32uc-osd-profiles/default-profiles.json
```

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

That wrapper applies saved defaults and then starts the tray.

## Tray behavior

- Left-click tray icon: open/close Segam OSD Profiler
- Right-click tray icon: simple static menu with Config, About, Exit

Profile switching is intentionally handled in the main GUI, not the tray menu.

## CLI

```bash
m32uc-osd-profiles --defaults
m32uc-osd-profiles --apply-defaults
m32uc-osd-profiles --monitor gigabyte --current
m32uc-osd-profiles --monitor samsung --current
m32uc-osd-profiles --monitor gigabyte --apply-fixed "Official ICM / True Color SDR"
m32uc-osd-profiles --monitor samsung --apply-fixed "Samsung True Color / 6500K"
```

## Important DDC quirks discovered

### Gigabyte M32UC

The M32UC advertises more VCP color preset values than behave reliably through DDC.
Verified reliable values:

- `5` -> 6500K / D65
- `6` -> 7500K
- `8` -> 9300K
- `11` -> User 1

The app uses `ddcutil --noverify setvcp` because this monitor can apply a value but report
`DDCRC_VERIFY` during ddcutil's built-in verification.

### Samsung U32R59x

Reliable controls are brightness, contrast, and color preset Native/6500K. HDR/ICC/sharpness/display-mode are not exposed as dependable app controls for this monitor.

## Repository status

This repository is intended to be committed locally and then pushed to GitHub once GitHub authentication is configured with `gh auth login` or SSH.

Do not commit personal access tokens or secrets.
