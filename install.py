#!/usr/bin/env python3
"""Installer for DockTray. Copies files and creates the desktop entry."""

import os
import shutil
import stat
import sys

FILES = {
    "docktray.py": "/usr/local/bin/docktray",
    "docktray.desktop": "/usr/share/applications/docktray.desktop",
    "icons/docktray.svg": "/usr/share/icons/hicolor/scalable/apps/docktray.svg",
}


def main():
    src_dir = os.path.dirname(os.path.abspath(__file__))
    if os.geteuid() != 0:
        print("Run with sudo: sudo ./install.py", file=sys.stderr)
        sys.exit(1)
    for src_rel, dest in FILES.items():
        src = os.path.join(src_dir, src_rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(src, dest)
        if dest.endswith(".py") or dest == "/usr/local/bin/docktray":
            os.chmod(dest, os.stat(dest).st_mode | stat.S_IEXEC)
        print(f"Installed {dest}")
    print("Done. Launch 'DockTray' from your app menu, or run 'docktray'.")


if __name__ == "__main__":
    main()
