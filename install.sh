#!/usr/bin/env bash
# DockTray installer / updater / uninstaller.
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/Madvith-d/docktray/main/install.sh | sudo bash
#   sudo ./install.sh              # install (prompts to update if an older copy exists)
#   sudo ./install.sh --update      # check for updates, prompt to install
#   sudo ./install.sh --uninstall   # remove DockTray

set -euo pipefail

REPO="Madvith-d/docktray"
BIN_DIR="/usr/local/bin"
ICON_DIR="/usr/share/icons/hicolor/512x512/apps"
APP_DIR="/usr/local/share/docktray"
DESKTOP_DIR="/usr/share/applications"
BIN="$BIN_DIR/docktray"
VERSION_FILE="$APP_DIR/VERSION"
API_URL="https://api.github.com/repos/$REPO/releases/tags/continuous"
RELEASE_BASE="https://github.com/$REPO/releases/download/continuous"

log()  { printf '\033[1;32m[DockTray]\033[0m %s\n' "$*"; }
err()  { printf '\033[1;31m[DockTray]\033[0m %s\n' "$*" >&2; }
die()  { err "$*"; exit 1; }

confirm() {  # confirm "question"  -> 0=yes 1=no  (reads from tty so curl|bash works)
    local answer=""
    printf '%s [Y/n] ' "$1" > /dev/tty
    IFS= read -r answer < /dev/tty || answer="n"
    answer="${answer:-y}"
    [[ "$answer" =~ ^[Yy] ]] || [[ -z "$answer" ]]
}

need() { command -v "$1" >/dev/null 2>&1 || die "Missing dependency: $1 (please install it and retry)."; }
need curl

asset_for_distro() {
    if [[ ! -r /etc/os-release ]]; then
        die "Cannot detect your distribution (/etc/os-release missing). Download a binary manually from the releases page."
    fi
    . /etc/os-release
    local id="${ID:-}" likes="${ID_LIKE:-}"
    case "$id" in
        ubuntu|debian|linuxmint|pop) echo "docktray-ubuntu-24.04" ;;
        fedora|rhel|rocky|almalinux|centos) echo "docktray-fedora-41" ;;
        arch|manjaro|endeavouros|garuda) echo "docktray-archlinux" ;;
        *)
            case " $likes " in
                *debian*|*ubuntu*) echo "docktray-ubuntu-24.04" ;;
                *fedora*|*rhel*)   echo "docktray-fedora-41" ;;
                *arch*)            echo "docktray-archlinux" ;;
            esac
            ;;
    esac
}

remote_version() { curl -fsSL "$API_URL" | grep -m1 '"target_commitish"' | cut -d'"' -f4; }

installed_version() {
    [[ -f "$VERSION_FILE" ]] && cat "$VERSION_FILE" || echo ""
}

download() {  # download <asset> <dest>
    local asset="$1" dest="$2"
    log "Downloading $asset…"
    curl -fL --retry 3 -o "$dest" "$RELEASE_BASE/$asset" \
        || die "Download failed. No matching binary for your distro? See https://github.com/$REPO/releases"
}

install_files() {
    local asset="$1" version="$2"
    local tmp; tmp="$(mktemp)"
    download "$asset" "$tmp"

    install -Dm755 "$tmp" "$BIN"
    rm -f "$tmp"

    mkdir -p "$APP_DIR"
    printf '%s\n' "$version" > "$VERSION_FILE"

    cat > "$BIN_DIR/docktray-update" <<'EOF'
#!/usr/bin/env bash
set -e
if [[ "$(id -u)" -ne 0 ]]; then
    echo "Run docktray-update with sudo." >&2
    exit 1
fi
curl -fsSL https://raw.githubusercontent.com/Madvith-d/docktray/main/install.sh | bash -s -- --update
EOF
    chmod 755 "$BIN_DIR/docktray-update"

    log "Installed $BIN (version ${version:0:12})"
    log "Update later with: sudo docktray-update"
    log "Note: GTK 3 and an AppIndicator implementation are required on your system."
}

do_install() {
    local asset; asset="$(asset_for_distro)"
    [[ -n "$asset" ]] || die "Unsupported distribution. Download a binary manually from https://github.com/$REPO/releases"
    local latest; latest="$(remote_version)" || die "Could not reach GitHub to fetch release info."
    [[ -n "$latest" ]] || latest="unknown"

    if [[ -x "$BIN" ]]; then
        local current; current="$(installed_version)"
        if [[ -n "$current" && "$current" == "$latest" && "$latest" != "unknown" ]]; then
            log "DockTray is already up to date (${current:0:12})."
            exit 0
        fi
        if [[ -n "$current" && "$current" != "unknown" ]]; then
            log "Update available: ${current:0:12} -> ${latest:0:12}"
            if ! confirm "Update DockTray now?"; then
                log "Skipped update. Re-run with --update to update later."
                exit 0
            fi
            install_files "$asset" "$latest"
            log "DockTray updated successfully."
            exit 0
        fi
        # Installed but version unknown (e.g. pre-installer manual copy)
        log "An existing DockTray installation was found."
        if confirm "Reinstall/overwrite with the latest build?"; then
            install_files "$asset" "$latest"
            log "DockTray updated successfully."
        else
            log "Skipped. Existing installation left untouched."
        fi
        exit 0
    fi

    install_files "$asset" "$latest"
    log "DockTray installed successfully. Run it with: docktray"
}

do_uninstall() {
    if [[ ! -x "$BIN" && ! -d "$APP_DIR" ]]; then
        log "DockTray does not appear to be installed."
        exit 0
    fi
    if ! confirm "Uninstall DockTray? This removes $BIN, $APP_DIR, the icon and the desktop entry."; then
        log "Uninstall cancelled."
        exit 0
    fi
    rm -f "$BIN" \
          "$BIN_DIR/docktray-update" \
          "$DESKTOP_DIR/docktray.desktop" \
          "$ICON_DIR/docktray.png"
    rm -rf "$APP_DIR"
    log "DockTray uninstalled."
}

case "${1:-install}" in
    install|--install)  do_install ;;
    update|--update)    do_install ;;
    uninstall|--uninstall|--remove) do_uninstall ;;
    -h|--help|help)
        sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
        ;;
    *) die "Unknown option: $1 (try --help)" ;;
esac
