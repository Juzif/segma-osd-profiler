#!/usr/bin/env python3
import os
import signal
import subprocess
import sys
from datetime import datetime

from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

APP = os.path.expanduser("~/.local/bin/m32uc-osd-profiles")
LOG = os.path.expanduser("~/.cache/blackrog-monitor-profiles/segam-tray.log")


def log(msg):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')} {msg}\n")


def app_pids():
    """Return long-running GUI profiler PIDs, not short-lived CLI invocations."""
    try:
        ps = subprocess.check_output(["ps", "-eo", "pid=,args="], text=True)
    except Exception:
        return []
    pids = []
    needle = f"python3 {APP}"
    for line in ps.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            pid_s, args = line.split(None, 1)
            pid = int(pid_s)
        except ValueError:
            continue
        if args == needle:
            pids.append(pid)
    return pids


def close_profiler_windows():
    pids = app_pids()
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
            log(f"closed profiler pid={pid}")
        except ProcessLookupError:
            pass
        except Exception as e:
            log(f"failed to close profiler pid={pid}: {e}")
    return len(pids)


class SegamTray:
    def __init__(self):
        self.app = QApplication(sys.argv)
        QApplication.setQuitOnLastWindowClosed(False)
        self.profiler_proc = None

        self.tray = QSystemTrayIcon()
        self.tray.setIcon(QIcon.fromTheme("color-management", QIcon.fromTheme("preferences-desktop-display")))
        self.tray.setToolTip("Segam OSD Profiler\nLeft-click: open/close profiler\nRight-click: menu")

        self.menu = QMenu()
        self.open_action = QAction("Config / Open Segam OSD Profiler")
        self.open_action.triggered.connect(self.open_profiler)
        self.about_action = QAction("About Segam OSD Profiler")
        self.about_action.triggered.connect(self.show_about)
        self.exit_action = QAction("Exit Tray Utility")
        self.exit_action.triggered.connect(self.exit_tray)
        self.menu.addAction(self.open_action)
        self.menu.addAction(self.about_action)
        self.menu.addSeparator()
        self.menu.addAction(self.exit_action)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_activated)
        self.tray.show()
        log("simple tray started")

    def notify(self, title, message):
        self.tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 4000)

    def open_profiler(self):
        if app_pids():
            log("open requested but profiler already running")
            self.notify("Segam OSD Profiler", "Profiler is already open.")
            return
        log("open profiler")
        self.profiler_proc = subprocess.Popen([APP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def toggle_profiler(self):
        pids = app_pids()
        if pids:
            count = close_profiler_windows()
            self.notify("Segam OSD Profiler", f"Closed profiler window{'s' if count != 1 else ''}.")
        else:
            self.open_profiler()

    def show_about(self):
        QMessageBox.information(
            None,
            "About Segam OSD Profiler",
            "Segam OSD Profiler\n\n"
            "Profile-based monitor OSD/color controller for BLACKROG.\n\n"
            "Left-click tray icon: open/close the profiler window.\n"
            "Right-click tray icon: this simple menu.\n\n"
            "Login defaults are applied by:\n"
            "~/.local/bin/blackrog-monitor-autostart"
        )

    def exit_tray(self):
        log("exit tray")
        self.app.quit()

    def on_activated(self, reason):
        log(f"activated reason={reason.name}")
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_profiler()

    def run(self):
        return self.app.exec()


if __name__ == "__main__":
    sys.exit(SegamTray().run())

