#!/usr/bin/env python3
"""Docker Tray - a Linux system-tray app for managing Docker containers and images."""

import json
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gdk, GLib, Gtk

if "--version" in sys.argv:
    print("DockTray 1.0.0 (continuous)")
    sys.exit(0)

try:
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3
except ValueError:
    try:
        gi.require_version("AyatanaAppIndicator3", "0.1")
        from gi.repository import AyatanaAppIndicator3 as AppIndicator3
    except ValueError:
        sys.exit(
            "DockTray needs an AppIndicator implementation. Install one, e.g.:\n"
            "  Debian/Ubuntu: sudo apt install gir1.2-ayatanaappindicator3-1\n"
            "  Fedora:        sudo dnf install libayatana-appindicator-gtk3\n"
            "  Arch:          sudo pacman -S libayatana-appindicator"
        )

APP_ID = "docktray"
ICON_PATH = "/usr/share/icons/hicolor/512x512/apps/docktray.png"
FALLBACK_ICON = "docker-container"  # falls back to a theme icon if file missing
REFRESH_INTERVAL_MS = 5000
LAST_DOCKER_ERROR = ""


def _record_error(text):
    global LAST_DOCKER_ERROR
    LAST_DOCKER_ERROR = (text or "unknown error").strip()


def run_docker(*args):
    """Run a docker CLI command and return parsed JSON output, or None on failure."""
    try:
        result = subprocess.run(
            ["docker", *args],
            capture_output=True, text=True, timeout=30, check=True,
        )
        return json.loads(result.stdout) if result.stdout else []
    except FileNotFoundError:
        _record_error("docker CLI not found on PATH. Is Docker installed?")
        return None
    except subprocess.TimeoutExpired:
        _record_error(f"docker {' '.join(args)} timed out")
        return None
    except subprocess.CalledProcessError as e:
        _record_error((e.stderr or e.stdout or "").strip())
        return None
    except json.JSONDecodeError:
        _record_error(f"Unexpected docker output: {result.stdout[:200]}")
        return None


def docker_simple(*args):
    """Run a docker CLI command returning plain success/failure."""
    try:
        subprocess.run(
            ["docker", *args],
            capture_output=True, text=True, timeout=120, check=True,
        )
        return True, ""
    except subprocess.CalledProcessError as e:
        return False, (e.stderr or "Command failed").strip()
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return False, str(e)


def run_docker_plain(*args):
    """Run a docker CLI command and return its lines of plain text output, or None."""
    try:
        out = subprocess.run(
            ["docker", *args],
            capture_output=True, text=True, timeout=30, check=True,
        ).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return None
    return [line.strip() for line in out.splitlines() if line.strip()]


def get_containers():
    return run_docker("ps", "-a", "--format", "{{json .}}")


def get_images():
    return run_docker("images", "--format", "{{json .}}")


def get_image_ids_in_use():
    out = run_docker("ps", "--format", "{{.Image}}")
    if out is None:
        return set()
    ids = set(out)
    running_ids = run_docker_plain("ps", "-q")
    if running_ids:
        for cid in running_ids:
            data = run_docker("inspect", cid) or []
            for item in data:
                img = item.get("Image", "")
                if img:
                    ids.add(img.removeprefix("sha256:"))
    return ids


class DockerTrayApp:
    def __init__(self):
        self.window = None
        self.images_window = None
        self.indicator = AppIndicator3.Indicator.new(
            APP_ID, ICON_PATH if GLib.file_test(ICON_PATH, GLib.FileTest.EXISTS) else FALLBACK_ICON,
            AppIndicator3.IndicatorCategory.SYSTEM_SERVICES,
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.indicator.set_title("DockTray")
        self.menu = Gtk.Menu()
        self.indicator.set_menu(self.menu)
        self.rebuild_menu()
        GLib.timeout_add(REFRESH_INTERVAL_MS, self.refresh)
        Gtk.main()

    # ---------- menu ----------

    def refresh(self):
        self.rebuild_menu()
        return True

    def rebuild_menu(self):
        for item in self.menu.get_children():
            self.menu.remove(item)

        containers = get_containers()
        if containers is None:
            pass
        daemon_ok = containers is not None
        containers = containers or []
        running = [c for c in containers if c.get("State") == "running"]
        stopped = [c for c in containers if c.get("State") != "running"]

        title = Gtk.MenuItem.new_with_label(f"Running containers ({len(running)})")
        title.set_sensitive(False)
        self.menu.append(title)

        if not daemon_ok:
            down = Gtk.MenuItem.new_with_label("Docker daemon unreachable")
            down.set_sensitive(False)
            self.menu.append(down)
            details = Gtk.MenuItem.new_with_label("Error details…")
            details.connect("activate", self.show_docker_error)
            self.menu.append(details)
        elif not containers:
            empty = Gtk.MenuItem.new_with_label("No containers")
            empty.set_sensitive(False)
            self.menu.append(empty)

        for c in running:
            self.menu.append(self.container_menu(c))

        if stopped:
            sep = Gtk.SeparatorMenuItem()
            self.menu.append(sep)
            st_title = Gtk.MenuItem.new_with_label(f"Stopped containers ({len(stopped)})")
            st_title.set_sensitive(False)
            self.menu.append(st_title)
            for c in stopped:
                self.menu.append(self.container_menu(c))

        self.menu.append(Gtk.SeparatorMenuItem())

        images_item = Gtk.MenuItem.new_with_label("Manage images…")
        images_item.connect("activate", self.show_images_window)
        self.menu.append(images_item)

        refresh_item = Gtk.MenuItem.new_with_label("Refresh now")
        refresh_item.connect("activate", lambda *_: self.rebuild_menu())
        self.menu.append(refresh_item)

        quit_item = Gtk.MenuItem.new_with_label("Quit")
        quit_item.connect("activate", Gtk.main_quit)
        self.menu.append(quit_item)

        self.menu.show_all()

    def container_menu(self, c):
        name = c.get("Names", "").lstrip("/") or c.get("ID", "")[:12]
        state = c.get("State")
        label = f"{'●' if state == 'running' else '○'} {name} ({c.get('Image', '')})"

        item = Gtk.MenuItem.new_with_label(label)
        submenu = Gtk.Menu()
        cid = c.get("ID", "")

        if state == "running":
            stop = Gtk.MenuItem.new_with_label("Stop")
            stop.connect("activate", lambda *_: self.action("stop", cid, name))
            submenu.append(stop)
            restart = Gtk.MenuItem.new_with_label("Restart")
            restart.connect("activate", lambda *_: self.action("restart", cid, name))
            submenu.append(restart)
        else:
            start = Gtk.MenuItem.new_with_label("Start")
            start.connect("activate", lambda *_: self.action("start", cid, name))
            submenu.append(start)

        rm = Gtk.MenuItem.new_with_label("Delete")
        rm.connect("activate", lambda *_: self.delete_container(cid, name))
        submenu.append(rm)

        item.set_submenu(submenu)
        return item

    # ---------- actions ----------

    def action(self, verb, cid, name):
        def worker():
            ok, err = docker_simple(verb, cid)
            GLib.idle_add(self.action_done, ok, err, f"{verb} {name}")
        threading.Thread(target=worker, daemon=True).start()

    def action_done(self, ok, err, desc):
        if not ok:
            self.error_dialog(f"Failed to {desc}:\n{err}")
        self.rebuild_menu()
        return False

    def delete_container(self, cid, name):
        dialog = Gtk.MessageDialog(
            transient_for=None, flags=0,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
            text=f"Delete container '{name}'?",
        )
        dialog.format_secondary_text("This cannot be undone.")
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.YES:
            def worker():
                ok, err = docker_simple("rm", "-f", cid)
                GLib.idle_add(self.action_done, ok, err, f"delete {name}")
            threading.Thread(target=worker, daemon=True).start()

    def show_docker_error(self, *_):
        dialog = Gtk.MessageDialog(
            transient_for=None, flags=0,
            message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
            text="Docker command failed",
        )
        dialog.format_secondary_text(LAST_DOCKER_ERROR or "No details captured.")
        dialog.run()
        dialog.destroy()

    def error_dialog(self, message):
        dialog = Gtk.MessageDialog(
            transient_for=None, flags=0,
            message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
            text=message,
        )
        dialog.run()
        dialog.destroy()

    # ---------- images window ----------

    def show_images_window(self, *_):
        if self.images_window:
            self.images_window.present()
            self.refresh_images_store()
            return

        win = Gtk.Window(title="Docker Images")
        win.set_default_size(820, 480)
        win.connect("destroy", self.on_images_window_closed)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vbox.set_border_width(8)

        self.images_store = Gtk.ListStore(str, str, str, str, str, bool)
        # columns: id, repository, tag, size, status, in-use

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)

        tree = Gtk.TreeView(model=self.images_store)
        for col_idx, title in enumerate(("ID", "Repository", "Tag", "Size", "Status")):
            renderer = Gtk.CellRendererText()
            if col_idx == 0:
                renderer.set_property("ellipsize", 3)  # Pango.EllipsizeMode.END
            col = Gtk.TreeViewColumn(title, renderer, text=col_idx)
            if col_idx == 0:
                col.add_attribute(renderer, "text", 0)
            col.set_resizable(True)
            if col_idx in (2, 4):
                col.set_fixed_width(120)
            tree.append_column(col)

        toggle = Gtk.TreeViewColumn("In use", Gtk.CellRendererToggle(), active=5)
        tree.append_column(toggle)

        tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        scrolled.add(tree)
        vbox.pack_start(scrolled, True, True, 0)

        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        show_unused = Gtk.CheckButton(label="Show only unused images")
        show_unused.connect("toggled", self.on_filter_toggled)
        hbox.pack_start(show_unused, False, False, 0)

        del_btn = Gtk.Button.new_with_label("Delete selected image…")
        del_btn.connect("clicked", self.on_delete_image_clicked, tree)
        hbox.pack_end(del_btn, False, False, 0)

        refresh_btn = Gtk.Button.new_with_label("Refresh")
        refresh_btn.connect("clicked", lambda *_: self.refresh_images_store())
        hbox.pack_end(refresh_btn, False, False, 0)

        vbox.pack_start(hbox, False, False, 0)
        win.add(vbox)
        self.images_window = win
        self.images_tree = tree
        self.show_unused_only = False
        win.show_all()
        self.refresh_images_store()

    def on_images_window_closed(self, *_):
        self.images_window = None
        self.images_store = None

    def on_filter_toggled(self, check):
        self.show_unused_only = check.get_active()
        self.refresh_images_store()

    def refresh_images_store(self, *_):
        if not self.images_store:
            return
        self.images_store.clear()
        images = get_images() or []
        in_use = get_image_ids_in_use() or set()
        for img in images:
            repo = img.get("Repository", "<none>")
            tag = img.get("Tag", "<none>")
            iid = img.get("ID", "")[:12]
            size = img.get("Size", "")
            used = self.image_in_use(img, in_use)
            if self.show_unused_only and used:
                continue
            status = "In use" if used else "Unused"
            self.images_store.append([iid, repo, tag, size, status, used])

    @staticmethod
    def image_in_use(img, in_use):
        iid = img.get("ID", "").removeprefix("sha256:")
        for used in in_use:
            used = used.removeprefix("sha256:")
            if iid.startswith(used) or used.startswith(iid):
                return True
        full_ref = f"{img.get('Repository')}:{img.get('Tag')}"
        if full_ref in in_use or img.get("Repository") in in_use:
            return True
        return False

    def on_delete_image_clicked(self, btn, tree):
        model, paths = tree.get_selection().get_selected_rows()
        if not paths:
            self.error_dialog("Select an image first.")
            return
        row = model[paths[0]]
        iid, repo, tag = row[0], row[1], row[2]
        ref = f"{repo}:{tag}" if tag != "<none>" else iid

        dialog = Gtk.MessageDialog(
            transient_for=self.images_window, flags=0,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
            text=f"Delete image '{ref}'?",
        )
        dialog.format_secondary_text("This cannot be undone.")
        resp = dialog.run()
        dialog.destroy()
        if resp == Gtk.ResponseType.YES:
            def worker():
                ok, err = docker_simple("rmi", "-f", ref if repo != "<none>" else iid)
                GLib.idle_add(self.image_delete_done, ok, err)
            threading.Thread(target=worker, daemon=True).start()

    def image_delete_done(self, ok, err):
        if not ok:
            self.error_dialog(f"Failed to delete image:\n{err}")
        self.refresh_images_store()
        self.rebuild_menu()
        return False


if __name__ == "__main__":
    DockerTrayApp()
