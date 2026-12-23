
"""Catalog Setup installs a catalog-only Windows native messaging connector."""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import platform
import re
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
import webbrowser

from catalog_host import NAME, catalog_dir, read_json, write_json


VERSION = "1.0.0"
GUIDE_URL = "https://limdex.app/docs-catalog#catalog-import"
CHROME_ID = "bhdhbhoeibkjhcajcpanjknkigcnkhmd"
FIREFOX_ID = "catalog@limdex.app"
HOST = "CatalogHost.exe"
MANIFESTS = {"Chrome": "chrome.json", "Firefox": "firefox.json"}
KEYS = {
    "Chrome": r"Software\Google\Chrome\NativeMessagingHosts" + "\\" + NAME,
    "Firefox": r"Software\Mozilla\NativeMessagingHosts" + "\\" + NAME,
}
SAFE_DIR = re.compile(r"connector-[a-f0-9]{32}")


class WindowsRegistry:
    @staticmethod
    def get(browser):
        import winreg
        try:
            value = winreg.QueryValue(winreg.HKEY_CURRENT_USER, KEYS[browser])
        except FileNotFoundError:
            return None
        if not value:
            raise ValueError("An existing connector entry requires manual review.")
        return value

    @staticmethod
    def set(browser, value):
        import winreg
        if value is None:
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEYS[browser])
            except FileNotFoundError:
                pass
        else:
            winreg.SetValue(winreg.HKEY_CURRENT_USER, KEYS[browser], winreg.REG_SZ, value)


class DemoRegistry:
    def __init__(self):
        self.entries = {}

    def get(self, browser):
        return self.entries.get(browser)

    def set(self, browser, value):
        if value is None:
            self.entries.pop(browser, None)
        else:
            self.entries[browser] = value


class Helper:
    def __init__(self, root, registry, payload):
        self.root = root.resolve()
        self.registry = registry
        self.payload = payload

    @contextmanager
    def lock(self):
        import msvcrt
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / ".setup.lock").open("a+b") as guard:
            guard.seek(0)
            msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                yield
            finally:
                guard.seek(0)
                msvcrt.locking(guard.fileno(), msvcrt.LK_UNLCK, 1)

    def state(self):
        try:
            state = read_json(self.root / "setup.json")
        except FileNotFoundError:
            return {"current": None, "previous": None}
        if not isinstance(state, dict) or set(state) != {"current", "previous"}:
            raise ValueError("Catalog Setup could not read the existing connector record.")
        for item in state.values():
            if item is None:
                continue
            if (not isinstance(item, dict) or not isinstance(item.get("folder"), str)
                    or not SAFE_DIR.fullmatch(item["folder"])
                    or not isinstance(item.get("browsers"), list) or not item["browsers"]
                    or any(browser not in KEYS for browser in item["browsers"])
                    or not isinstance(item.get("chrome_id"), str)
                    or item["chrome_id"] and not re.fullmatch(r"[a-p]{32}", item["chrome_id"])):
                raise ValueError("Catalog Setup could not verify the existing connector record.")
        return state

    def locations(self, item):
        return {
            browser: str(self.root / item["folder"] / MANIFESTS[browser])
            for browser in item["browsers"]
        } if item else {}

    def snapshot_registry(self, plan, browsers):
        expected = self.locations(plan)
        previous = {}
        for browser in browsers:
            value = self.registry.get(browser)
            if value is not None and value != expected.get(browser):
                raise ValueError("A browser entry belongs to a different setup. Keep it and check the existing installation.")
            previous[browser] = value
        return previous

    def apply(self, state, next_state):
        old_locations = self.locations(state["current"])
        new_locations = self.locations(next_state["current"])
        browsers = old_locations.keys() | new_locations.keys()
        previous = self.snapshot_registry(state["current"], browsers)
        changed = []
        try:
            for browser in sorted(browsers):
                if previous[browser] != new_locations.get(browser):
                    self.registry.set(browser, new_locations.get(browser))
                    changed.append(browser)
            write_json(self.root / "setup.json", next_state)
        except (OSError, ValueError):
            for browser in reversed(changed):
                self.registry.set(browser, previous[browser])
            raise

    def manifest(self, browser, path, chrome_id):
        value = {"name": NAME, "description": "Limdex Catalog item export", "path": str(path), "type": "stdio"}
        if browser == "Chrome":
            origins = sorted({CHROME_ID, chrome_id} - {""})
            value["allowed_origins"] = ["chrome-extension://" + item + "/" for item in origins]
        else:
            value["allowed_extensions"] = [FIREFOX_ID]
        return value

    def remove_files(self, item):
        if not item:
            return
        folder = self.root / item["folder"]
        if not folder.is_dir() or folder.resolve() != folder:
            return
        try:
            for name in [HOST, *MANIFESTS.values()]:
                (folder / name).unlink(missing_ok=True)
            folder.rmdir()
        except OSError:
            pass

    def doctor(self, plan=None, read_registry=True):
        if plan is None:
            plan = self.state()["current"]
        if not plan:
            return "MISSING_HELPER"
        folder = self.root / plan["folder"]
        exe = folder / HOST
        if not exe.is_file() or exe.resolve() != exe:
            return "MISSING_HELPER"
        if sha256(exe.read_bytes()).hexdigest() != plan.get("sha256"):
            return "HELPER_CHANGED"
        for browser, location in self.locations(plan).items():
            manifest = Path(location)
            try:
                if (manifest.resolve() != manifest or
                        read_json(manifest) != self.manifest(browser, exe, plan["chrome_id"])):
                    return "MANIFEST_CHANGED"
            except (OSError, ValueError, RecursionError):
                return "MANIFEST_CHANGED"
            if read_registry:
                registered = self.registry.get(browser)
                if registered is None:
                    return "REGISTRATION_MISSING"
                if registered != location:
                    return "REGISTRATION_CONFLICT"
        return "CONFIGURED"

    def install(self, browsers, chrome_id, repair=False):
        with self.lock():
            state = self.state()
            if repair and state["current"]:
                browsers = state["current"]["browsers"]
                chrome_id = state["current"]["chrome_id"]
                if self.doctor(state["current"]) == "CONFIGURED":
                    return "Installation checks passed."
            if not browsers:
                raise ValueError("Select Chrome or Firefox.")
            if chrome_id and not re.fullmatch(r"[a-p]{32}", chrome_id):
                raise ValueError("Enter the 32-letter Chrome extension ID shown in chrome://extensions.")
            self.snapshot_registry(state["current"], set(browsers) | self.locations(state["current"]).keys())
            content = self.payload.read_bytes()
            plan = {"version": VERSION, "folder": "connector-" + uuid4().hex,
                    "browsers": sorted(browsers), "chrome_id": chrome_id,
                    "sha256": sha256(content).hexdigest()}
            target = self.root / plan["folder"]
            target.mkdir()
            try:
                exe = target / HOST
                exe.write_bytes(content)
                for browser in plan["browsers"]:
                    write_json(target / MANIFESTS[browser], self.manifest(browser, exe, chrome_id))
                if self.doctor(plan, read_registry=False) != "CONFIGURED":
                    raise ValueError("The replacement connector did not pass the file check.")
                keep = state["current"] if state["current"] and self.doctor(state["current"], False) == "CONFIGURED" else state["previous"]
                self.apply(state, {"current": plan, "previous": keep})
            except (OSError, ValueError):
                # If the registry rollback failed, keep the staged files for recovery.
                if all(self.registry.get(browser) != location for browser, location in self.locations(plan).items()):
                    self.remove_files(plan)
                raise
            for item in state.values():
                if item and item != keep:
                    self.remove_files(item)
            return "Catalog files and browser entries passed the check. Open Catalog Settings and choose Connect to Limdex."

    def remove(self):
        with self.lock():
            state = self.state()
            self.apply(state, {"current": None, "previous": None})
            for item in state.values():
                self.remove_files(item)
        return "Catalog helper removed. The last Catalog export and both apps' lists stay available."

    def rollback(self):
        with self.lock():
            state = self.state()
            previous = state["previous"]
            if not previous or self.doctor(previous, read_registry=False) != "CONFIGURED":
                raise ValueError("No verified previous connector is available.")
            self.apply(state, {"current": previous, "previous": state["current"]})
        return "Previous Catalog helper restored. Open Catalog Settings and choose Connect to Limdex."


def wizard(helper, applications, *, demo=False):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    window = tk.Tk()
    window.title("Catalog Setup" + (" (demo)" if demo else ""))
    window.geometry("660x560")
    window.minsize(600, 520)

    result = tk.StringVar(value="Select your browser, then check or install the helper.")
    app_status = tk.StringVar()
    browsers = {name: tk.BooleanVar(value=name == "Chrome") for name in KEYS}
    chrome_id = tk.StringVar()
    app_choices = {}
    app_names = {"Market": "RolimonsApp.exe", "Trades": "UnifiedApp.exe"}
    found = {
        "CONFIGURED": "Helper files and browser entries are configured. Open Catalog Settings, then choose Connect to Limdex to check Firefox or Chrome.",
        "MISSING_HELPER": "Catalog helper files are missing. Choose Install Catalog helper or Repair installation.",
        "HELPER_CHANGED": "The helper file is missing or changed. Choose Repair installation.",
        "MANIFEST_CHANGED": "A browser connector file is missing or outdated. Choose Repair installation.",
        "REGISTRATION_MISSING": "A browser entry is missing. Choose Repair installation.",
        "REGISTRATION_CONFLICT": "A browser entry points to a different Catalog installation. Use Remove helper in that installation, then return here and check again.",
    }

    def app_check():
        detected = [name for name, exe in app_names.items()
                    if any((path / exe).is_file() for path in (
                        app_choices.get(name, applications / name), applications / ("Limdex " + name)))]
        app_status.set("Apps detected: " + (", ".join(detected) if detected else "none") +
                       ". Catalog filtering and file export work without the helper.")

    def browse():
        path = filedialog.askdirectory(parent=window, title="Choose a Market or Trades folder")
        if not path:
            return
        valid = False
        for name, exe in app_names.items():
            if (Path(path) / exe).is_file():
                app_choices[name] = Path(path)
                valid = True
        app_check()
        if not valid:
            result.set("That folder has no Market or Trades application. Choose its extracted app folder.")

    def check():
        app_check()
        try:
            result.set(found[helper.doctor()])
        except (OSError, ValueError):
            result.set("Could not check the connector. Close this wizard and try again.")

    def watch_guide():
        try:
            if webbrowser.open(GUIDE_URL, new=2):
                return
        except (OSError, webbrowser.Error):
            pass
        messagebox.showerror("Catalog guide", "The guide could not open in your browser.", parent=window)

    def run(action, detail, work):
        if not messagebox.askokcancel(action, detail, parent=window):
            return
        try:
            result.set(work())
        except ValueError as error:
            result.set(str(error))
        except OSError:
            result.set("Catalog Setup could not finish the file or browser update. Close other setup windows, then check the installation.")

    def diagnostics():
        try:
            state = helper.doctor()
        except (OSError, ValueError):
            state = "CHECK_FAILED"
        machine = {"amd64":"x64", "x86_64":"x64", "arm64":"arm64", "x86":"x86"}.get(platform.machine().lower(), "unknown")
        text = "Catalog Setup " + VERSION + "\nOS architecture: " + machine + "\nCheck: " + state
        dialog = tk.Toplevel(window)
        dialog.title("Diagnostics preview")
        dialog.transient(window)
        dialog.grab_set()
        ttk.Label(dialog, text=text, padding=16, justify="left").pack(fill="x")
        def copy():
            window.clipboard_clear()
            window.clipboard_append(text)
            result.set("Diagnostics copied.")
            dialog.destroy()
        ttk.Button(dialog, text="Copy to clipboard", command=copy).pack(side="left", padx=16, pady=(0,16))
        ttk.Button(dialog, text="Close", command=dialog.destroy).pack(side="right", padx=16, pady=(0,16))
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.focus_set()

    body = ttk.Frame(window, padding=22)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Set up Catalog", font=("Segoe UI", 18, "bold")).pack(anchor="w")
    ttk.Label(body, text="Export Catalog results to Market and Trades.",
              font=("Segoe UI", 10)).pack(anchor="w", pady=(3, 15))
    step_font = ("Segoe UI", 11, "bold")
    ttk.Label(body, text="1. Check for Limdex apps", font=step_font).pack(anchor="w")
    ttk.Label(body, textvariable=app_status, wraplength=550).pack(anchor="w", pady=(5, 0))
    ttk.Button(body, text="Choose app folder", command=browse).pack(anchor="w", pady=(4,10))
    ttk.Label(body, text="2. Choose your browser", font=step_font).pack(anchor="w", pady=(4, 5))
    choices = ttk.Frame(body)
    choices.pack(fill="x")
    for name, variable in browsers.items():
        ttk.Checkbutton(choices, text=name, variable=variable).pack(side="left", padx=(0,18))
    ttk.Label(body, text="Chrome unpacked extension ID (optional)").pack(anchor="w", pady=(10,2))
    ttk.Entry(body, textvariable=chrome_id, width=43).pack(anchor="w")
    ttk.Label(body, text="For Load unpacked, copy the ID from chrome://extensions.").pack(anchor="w", pady=(3,9))
    ttk.Label(body, text="3. Finish setup", font=step_font).pack(anchor="w", pady=(4, 2))
    primary = ttk.Frame(body)
    primary.pack(fill="x", pady=(4,5))

    def explain(action):
        selected = [name for name, variable in browsers.items() if variable.get()]
        if action == "Repair installation":
            try:
                current = helper.state().get("current")
                if current:
                    selected = current["browsers"]
            except (OSError, ValueError):
                pass
        label = ", ".join(selected) if selected else "none selected"
        return "Browser entries: " + label + ". Catalog app lists and the latest export stay available."

    def selected():
        return [name for name, variable in browsers.items() if variable.get()]

    ttk.Button(primary, text="Check installation", command=check).pack(side="left", padx=(0,8))
    ttk.Button(primary, text="Install Catalog helper", command=lambda:
               run("Install Catalog helper", explain("Install Catalog helper"),
                   lambda: helper.install(selected(), chrome_id.get().strip()))).pack(side="left", padx=(0,8))
    ttk.Button(primary, text="Repair installation", command=lambda:
               run("Repair installation", explain("Repair installation"),
                   lambda: helper.install(selected(), chrome_id.get().strip(), repair=True))).pack(side="left", padx=(0,8))
    ttk.Button(primary, text="Watch guide", command=watch_guide).pack(side="left")
    secondary = ttk.Frame(body)
    secondary.pack(fill="x", pady=(0,12))
    ttk.Button(secondary, text="Roll back helper", command=lambda:
               run("Roll back helper", "Restore the previous Catalog connector and check it in the browser.",
                   helper.rollback)).pack(side="left", padx=(0,8))
    ttk.Button(secondary, text="Remove helper", command=lambda:
               run("Remove helper", "Remove this Catalog connector and its two browser entries. Keep local exports.",
                   helper.remove)).pack(side="left", padx=(0,8))
    ttk.Button(secondary, text="Copy diagnostics", command=diagnostics).pack(side="left")
    ttk.Label(body, textvariable=result, wraplength=550, foreground="#285d85",
              justify="left").pack(fill="x", anchor="w")
    app_check()
    window.mainloop()


if __name__ == "__main__":
    bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / HOST
    if sys.argv[1:] == ["--demo"]:
        with TemporaryDirectory(prefix="limdex-catalog-demo-") as fixture:
            temp = Path(fixture)
            for product, name in (("Market", "RolimonsApp.exe"), ("Trades", "UnifiedApp.exe")):
                (temp / product).mkdir()
                (temp / product / name).touch()
            payload = bundled if bundled.is_file() else Path(__file__)
            wizard(Helper(temp / "Catalog", DemoRegistry(), payload), temp, demo=True)
    else:
        root = catalog_dir()
        wizard(Helper(root, WindowsRegistry(), bundled), root.parent)
