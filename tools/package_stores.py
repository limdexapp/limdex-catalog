"""Build reproducible Catalog packages with optional Windows integration."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

if __package__:
    from .release_files import ROOT, check_path, revision
else:
    from release_files import ROOT, check_path, revision

TARGETS = ("chrome", "firefox")
STORE_VERSION = "1.4.0"
INTEGRATION_INPUTS = ("profile.js", "deals_uncap.js", "stores/chrome-pages.js", "stores/chrome-filters.js",
                 "stores/chrome-options.html", "stores/chrome-options.css", "stores/chrome-options.js")
SHARED = ("icon16.png", "icon32.png", "icon48.png", "icon128.png", "palette.css",
          "scrollbars.css", "LICENSE")
CATALOG = "https://www.rolimons.com/catalog*"
STORE_INPUTS = ("stores/bridge.js", "stores/drop_build.py", "stores/drop_main.js",
                "stores/start-main.js", "stores/start-bridge.js", "stores/consent.js",
                "stores/consent.html", "stores/consent.css")


def manifest(target):
    if target not in TARGETS:
        raise ValueError("Unknown browser")
    base = json.loads((ROOT / "manifest.json").read_bytes())
    value = {key: base[key] for key in ("manifest_version", "name", "version", "icons", "action")}
    value.update(
        version=STORE_VERSION,
        description="Filter Rolimon’s limiteds, reuse matches on Deals and profiles, export item IDs and optionally send them to Limdex Market.",
        permissions=["storage"],
        incognito="not_allowed",
        content_scripts=[
            dict(matches=[CATALOG], js=[name], world=world, run_at="document_idle")
            for name, world in (("content.js", "MAIN"), ("bridge.js", "ISOLATED"))
        ],
    )
    if target == "chrome":
        value["minimum_chrome_version"] = "111"
    value["optional_permissions"] = ["nativeMessaging"]
    if target == "firefox":
        value["browser_specific_settings"] = {"gecko": {
            "id": "catalog@limdex.app", "strict_min_version": "140.0",
            "data_collection_permissions": {"required": ["none"],
                                            "optional": ["websiteContent", "websiteActivity"]},
        }, "gecko_android": {"strict_min_version": "142.0"}}
    pages = ["https://www.rolimons.com/deals*", "https://www.rolimons.com/player/*"]
    value["content_scripts"].extend([
        dict(matches=pages, js=["matches.js"], world="MAIN", run_at="document_idle"),
        dict(matches=pages, js=["pages.js"], world="ISOLATED", run_at="document_idle"),
    ])
    return value


def standalone(source, expected, keep=()):
    """Strip only marked companion blocks and fail on incomplete source edits."""
    result = []
    count = 0
    skipping = False
    for line in source.splitlines(keepends=True):
        if line.strip() == "// @companion" and not skipping:
            skipping = True
            count += 1
        elif line.strip() == "// @end-companion" and skipping:
            skipping = False
        elif "@companion" in line or "@end-companion" in line:
            raise ValueError("Unexpected companion marker")
        elif not skipping or count in keep:
            result.append(line)
    if skipping or count != expected:
        raise ValueError("Unexpected companion blocks")
    return "".join(result)


def insert(source, marker, value):
    if source.count(marker) != 1:
        raise ValueError(f"Missing or repeated store template marker: {marker}")
    return source.replace(marker, value)


def transform(content):
    spec = spec_from_file_location("store_drop", ROOT / "stores/drop_build.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.transform(content)


def integration_payload(generated, text):
    """Add opt-in match reuse and local staging to both store builds."""
    # Keep the two match-list writers, never the legacy page-controlled snapshot.
    main = transform(standalone(text("content.js"), 4, keep=(2, 3)))
    writer = "localStorage.setItem('rcf_allowed_items', JSON.stringify(getExportIds()));"
    if main.count(writer) != 2:
        raise ValueError("Review the matching-ID writers")
    main = main.replace(writer, "if (reuseMatches) " + writer)
    wrapper = insert(text("stores/start-main.js"), "startFilters();",
                     "startFilters(event.data.reuseMatches === true);")
    wrapper = insert(wrapper, "function startFilters()", "function startFilters(reuseMatches)")
    generated["content.js"] = insert(wrapper, "// STORE_FILTERS", main)
    bridge = insert(generated["bridge.js"], "function exportIds(", text("stores/chrome-filters.js") + "\n  function exportIds(")
    bridge = insert(bridge, "['RCF_EXPORT_REQUEST', 'RCF_CHOICES_REQUEST']",
                    "['RCF_EXPORT_REQUEST', 'RCF_CHOICES_REQUEST', 'LIMDEX_STAGE_REQUEST']")
    bridge = insert(bridge, "finish({ ids: verified });", """if (message.type !== 'LIMDEX_STAGE_REQUEST') return finish({ids:verified});
      try { finish({ids:verified, filters:marketFilters(config)}); }
      catch { finish({error:'filters'}); }""")
    bridge = insert(bridge, "type: message.type", "type: choicesOnly ? 'RCF_CHOICES_REQUEST' : 'RCF_EXPORT_REQUEST'")
    bridge = insert(bridge, "['rcfConsentV1', 'rcfDropCfg']", "['rcfConsentV1', 'rcfDropCfg', 'reuseMatches']")
    generated["bridge.js"] = insert(bridge, "type: 'LIMDEX_FILTERS_READY'",
                                    "type: 'LIMDEX_FILTERS_READY', reuseMatches: saved.reuseMatches === true")
    generated["matches.js"] = """(() => {
  function start(event) {
    if (event.source !== window || event.origin !== location.origin ||
        event.data?.type !== 'LIMDEX_ENABLE_MATCHES') return;
    window.removeEventListener('message', start);
    if (/^\\/deals\\/?$/.test(location.pathname)) {
""" + text("deals_uncap.js") + """
    } else if (/^\\/player\\/[^/]+\\/?$/.test(location.pathname)) {
""" + text("profile.js") + """
    }
  }
  window.addEventListener('message', start);
})();
"""
    generated["pages.js"] = text("stores/chrome-pages.js")
    html = generated["popup.html"]
    off = html.index('    <button type="button" id="turn-off"')
    end = html.index('  </div>', off)
    html = html[:off] + '    <p role="status" id="send-result"></p>\n' + html[end:]
    download = '<button id="btn-download" disabled>Download</button>'
    html = insert(html, download, download + '\n      <button id="market-send" hidden disabled>Send to Market</button>')
    html = html.replace("Drop Detection settings", "Settings").replace('aria-controls="settings-view"', 'aria-controls="preferences"')
    marker = '<div class="body" id="settings-view"'
    html = insert(html, marker, text("stores/chrome-options.html") + marker)
    popup = generated["popup.js"]
    start = popup.index("document.getElementById('btn-settings').addEventListener")
    end = popup.index("function clearSettingsFeedback", start)
    popup = popup[:start] + popup[end:]
    start = popup.index("  mainView.style.display = 'block';", popup.index("function leaveSettings()"))
    end = popup.index("  if (refreshOnBack)", start)
    generated["popup.js"] = popup[:start] + "  showPreferences();\n" + popup[end:]
    generated["popup.html"] = insert(html, "Copy or download them only when you choose.",
        "You can also reuse matches on Deals and profiles or send them to Market. Both options start off.")
    generated["popup.css"] += "\n" + text("stores/chrome-options.css")
    generated["popup.js"] += "\n" + text("stores/chrome-options.js")
    generated["consent.js"] = insert(generated["consent.js"], "await api.storage.local.set({ [key]: enabled });",
        """await api.storage.local.set(enabled ? {[key]: true} : {[key]: false, reuseMatches:false});
      if (!enabled) await chrome.permissions.remove({permissions:['nativeMessaging']}).catch(() => {});""")


def firefox_apis(generated):
    """Firefox uses promise APIs and explicit optional data consent for native messaging."""
    permission = "{permissions:['nativeMessaging'], data_collection:['websiteContent','websiteActivity']}"
    for name in ("consent.js", "popup.js", "pages.js", "bridge.js"):
        generated[name] = generated[name].replace("chrome.", "browser.")
    generated["consent.js"] = insert(generated["consent.js"], "{permissions:['nativeMessaging']}", permission)
    popup = insert(generated["popup.js"], "{permissions: ['nativeMessaging']}", permission)
    # Fail closed when Firefox's built-in data consent is unavailable or partially revoked.
    popup = insert(popup, "await browser.permissions.contains(permission);",
                   """await browser.permissions.contains(permission) &&
      await browser.permissions.getAll().then(all =>
        permission.data_collection.every(key => all.data_collection?.includes(key)));""")
    popup = insert(popup, "if (!await allowed()) return;",
                   "if (!await allowed()) throw new Error('Missing Firefox data consent');")
    popup = insert(popup, "if (change.permissions?.includes('nativeMessaging'))",
                   """if (change.permissions?.includes('nativeMessaging') ||
        change.data_collection?.some(key => permission.data_collection.includes(key)))""")
    popup = insert(popup, "connect.onclick = async () => {\n    busy = true;",
                   "connect.onclick = async () => {\n    message.textContent = '';\n    busy = true;")
    popup = insert(popup, "In Market 0.2.4 or later, open Settings → Extensions → Catalog and enable the connector.",
                   "In Market 0.2.5 or later, enable Firefox in Settings → Extensions → Catalog.")
    generated["popup.js"] = popup.replace("Chrome permissions", "Firefox permissions").replace(
        "Send shares IDs and filters with Market on this PC.",
        "Send shares matching IDs and filters only with Market on this PC. No data goes to the developer.")


def payload(target):
    def text(name):
        return (ROOT / name).read_text(encoding="utf8")

    files = {name: (ROOT / name).read_bytes() if name.endswith(".png") else text(name).encode("utf8")
             for name in SHARED}
    html = text("popup.html")
    lines = [line for line in html.splitlines(keepends=True) if 'id="btn-app-export"' not in line]
    if len(lines) != len(html.splitlines()) - 1:
        raise ValueError("Expected one staging button")
    css = text("popup.css").replace("#btn-app-export", "#btn-copy")
    html = insert("".join(lines), '<div class="theme-picker">', '<div class="theme-picker" hidden>')
    html = insert(html, 'id="btn-settings"', 'id="btn-settings" hidden')
    html = insert(html, '<div class="body" id="main-view">',
                  text("stores/consent.html") + '\n  <div class="body" id="main-view" hidden>')
    html = insert(html, '  </div>\n\n  <div class="body" id="settings-view"',
                  '    <button type="button" id="turn-off" aria-label="Turn off filtering">Turn off</button>\n'
                  '    <span class="hint" role="status" id="access-status"></span>\n'
                  '  </div>\n\n  <div class="body" id="settings-view"')
    html = insert(html, '<script src="popup.js">', '<script src="consent.js">')
    main = transform(standalone(text("content.js"), 4))
    popup = insert(standalone(text("popup.js"), 4),
                   "// bridge.js syncs rcfDropCfg into the page's localStorage as rcf_drop_cfg.)",
                   "// Only the isolated script reads settings to compute the result.)")
    generated = {
        "manifest.json": json.dumps(manifest(target), ensure_ascii=False, indent=2) + "\n",
        "popup.html": html, "popup.css": css + "\n" + text("stores/consent.css"),
        "consent.js": text("stores/consent.js"),
        "popup.js": popup,
        "content.js": insert(text("stores/start-main.js"), "// STORE_FILTERS", main),
        "bridge.js": insert(text("stores/start-bridge.js"), "// STORE_BRIDGE", text("stores/bridge.js")),
        "ATTRIBUTION.txt": text("docs/attribution.md"),
    }
    integration_payload(generated, text)
    if target == "firefox":
        firefox_apis(generated)
    for name, source in generated.items():
        forbidden = ["btn-app-export", "127.0.0.1", "rcfSnapshotFilters"]

        if any(token in source for token in forbidden):
            raise ValueError(f"Companion integration remained in {name}")
        files[name] = source.encode("utf8")
    return files


def archive(files):
    buf = BytesIO()
    with ZipFile(buf, "w") as out:
        for filename, data in sorted(files.items()):
            info = ZipInfo(filename)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            out.writestr(info, data, compress_type=ZIP_DEFLATED)
    buf.seek(0)
    with ZipFile(buf) as check:
        if sorted(check.namelist()) != sorted(files) or any(check.read(f) != files[f] for f in files):
            raise RuntimeError("Store ZIP verification failed")
    return buf.getvalue()


def reviewer_sources():
    # No Git database, native host or dependency installation is needed to rebuild.
    names = (*SHARED, "manifest.json", "content.js", "popup.js", "popup.css", "popup.html",
             *STORE_INPUTS, *INTEGRATION_INPUTS, "tools/package_stores.py", "tools/release_files.py",
             "docs/attribution.md", "stores/BUILD.md")
    # Match payload() when a Git checkout converts text to CRLF on Windows.
    return {name: (ROOT / name).read_bytes() if name.endswith(".png") else
            (ROOT / name).read_text(encoding="utf8").encode("utf8") for name in names}


def package(from_source=False):
    source = {} if from_source else revision()
    out = ROOT / "build" / "stores"
    for folder in (out.parent, out):
        check_path(folder)
        folder.mkdir(exist_ok=True)
    packages = {target: payload(target) for target in TARGETS}
    if not from_source:
        packages["source"] = reviewer_sources()
    for target, files in packages.items():
        data = archive(files)
        version = STORE_VERSION if target == "source" else json.loads(files["manifest.json"])["version"]
        name = f"limdex-catalog-{target}-{version}.zip"
        digest = sha256(data).hexdigest()
        record = {**source, "sha256": digest, "files": {
            k: sha256(v).hexdigest() for k, v in sorted(files.items())}}
        outputs = {name: data, name + ".sha256": f"{digest}  {name}\n".encode(),
                   name + ".build.json": (json.dumps(record, indent=2) + "\n").encode()}
        for filename, contents in outputs.items():
            check_path(out / filename)
            (out / filename).write_bytes(contents)
        print(name, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-source", action="store_true",
                        help="Rebuild extension ZIPs from an extracted reviewer source archive")
    package(parser.parse_args().from_source)
