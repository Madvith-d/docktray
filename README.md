<p align="center">
  <img src="icons/docktray.png" width="160" alt="DockTray logo" />
</p>

# DockTray

A Linux system-tray app for managing Docker containers and images.

## Features

- Tray icon lists all containers, grouped into running (●) and stopped (○)
- Per-container actions: **Start**, **Stop**, **Restart**, **Delete** (with confirmation)
- **Manage images** window listing every image on the system with ID, repository, tag, and size
- Images currently in use by running containers are marked **In use**
- Filter to show only **unused** images
- Delete images (with confirmation; uses `docker rmi -f`)
- Auto-refreshes every 5 seconds

## Requirements

- Linux with a system-tray implementation (GNOME needs an extension such as
  AppIndicator/KStatusNotifier support; native on MATE, XFCE, KDE, Cinnamon)
- Python 3 with PyGObject (`python3-gi`)
- GTK 3 and `gir1.2-ayatanaappindicator3-1` (or `gir1.2-appindicator3-1`)
- Docker CLI (`docker`) reachable by the current user
- Your user in the `docker` group: `sudo usermod -aG docker $USER` (re-login)

### Debian/Ubuntu

```bash
sudo apt install python3 python3-gi gir1.2-ayatanaappindicator3-1 gir1.2-gtk-3.0 docker.io
```

### Fedora

```bash
sudo dnf install python3-gobject gtk3 libappindicator-gtk3 docker
```

## Install

```bash
sudo ./install.py
```

Or run directly:

```bash
python3 docktray.py
```

## Uninstall

```bash
sudo rm /usr/local/bin/docktray /usr/share/applications/docktray.desktop /usr/share/icons/hicolor/512x512/apps/docktray.png
```

## Usage

1. Launch **DockTray** from your app menu (or run `docktray`).
2. Click the tray icon to see all containers; each container has a submenu with actions.
3. Choose **Manage images…** to open the image manager window.
4. Select an image and press **Delete selected image…**, or toggle **Show only unused images** to spot cleanup candidates.

## Notes

- The app talks to Docker through the `docker` CLI, so it honors your existing
  docker context and permissions.
- Deleting a running container uses `docker rm -f` (stops it first).

## Releases

Binaries are published automatically to the **[continuous build release](https://github.com/Madvith-d/docktray/releases/tag/continuous)** — every successful CI run on `main` replaces them with the latest build:

- `docktray-ubuntu-24.04` — Ubuntu 24.04 (also runs on newer Ubuntu)
- `docktray-fedora-41` — Fedora 41 (also runs on newer Fedora)
- `docktray-archlinux` — Arch Linux

### One-liner install

```bash
curl -fsSL https://raw.githubusercontent.com/Madvith-d/docktray/main/install.sh | sudo bash
```

The installer auto-detects your distro (Ubuntu/Debian, Fedora/RHEL, Arch), downloads
the matching binary, installs it to `/usr/local/bin/docktray`, and checks for updates:

- **Already installed?** it compares your installed version with the latest CI build and
  asks whether to update (`Update available: abc1234 -> def5678. Update now? [Y/n]`)
- **Update manually** any time: `sudo docktray-update` — or re-run the one-liner / `--update`
- **Uninstall**: `curl -fsSL https://raw.githubusercontent.com/Madvith-d/docktray/main/install.sh | sudo bash -s -- --uninstall`
  (or `sudo ./install.sh --uninstall`)

It stores its version under `/usr/local/share/docktray/VERSION` to detect updates.

### Manual download

You can also grab a binary directly (no Python needed — Python and PyGObject are bundled):

```bash
curl -fLO https://github.com/Madvith-d/docktray/releases/download/continuous/docktray-ubuntu-24.04
chmod +x docktray-ubuntu-24.04
./docktray-ubuntu-24.04
```

GTK 3 and an AppIndicator implementation are still required on the target system
(see [Requirements](#requirements)).

## CI-built binaries

Every push to `main` (and every PR) runs the [Build binaries](.github/workflows/build.yml)
workflow, which produces standalone PyInstaller binaries for:

- Ubuntu 24.04
- Fedora 41
- Arch Linux

Download them from the workflow run's **Artifacts** section (`docktray-<distro>`).
The binaries bundle Python and PyGObject, but still need GTK 3 and an
AppIndicator implementation installed on the target system.

## Run from source

```bash
python3 docktray.py
```
