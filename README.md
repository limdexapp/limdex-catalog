# Limdex Catalog

Filter the Rolimon’s catalog, save presets, and export matching item IDs on Chrome and Firefox.

[Chrome Web Store](https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd) · [Firefox Add-ons](https://addons.mozilla.org/firefox/addon/limdex-catalog/) · [Watch Demo](https://youtu.be/97THMZBhzEc) · [Guide](https://limdex.app/docs-catalog) · [Discord](https://discord.gg/fBh9XFJJyP) · [Limdex Hub](https://github.com/limdexapp/limdex)

[![Chrome Web Store](https://img.shields.io/chrome-web-store/v/bhdhbhoeibkjhcajcpanjknkigcnkhmd?label=chrome)](https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd)
[![Firefox Add-ons](https://img.shields.io/amo/v/limdex-catalog?label=firefox)](https://addons.mozilla.org/firefox/addon/limdex-catalog/)
[![Checks](https://github.com/limdexapp/limdex-catalog/actions/workflows/checks.yml/badge.svg)](https://github.com/limdexapp/limdex-catalog/actions/workflows/checks.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/hero-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/hero-light.webp">
  <img src="docs/screenshots/hero-dark.webp" alt="Limdex Catalog filtering the Rolimon’s catalog live">
</picture>

- **Custom catalog filters:** filter Rolimon’s limiteds by sellers, owners, total copies, hoarded, and upmark.
- **Drop Detection:** hide risky drops across fixed value tiers with searchable item exemptions.
- **Deals & profiles:** apply saved catalog matches on Deals (`Catalog Filters`) and player profiles (`Catalog Limiteds`) when clicked.
- **Export anywhere:** copy IDs, download text files, or send shortlists to Limdex Market and Trades via **Catalog Setup**.

## Install

Add **Limdex Catalog** from the [Chrome Web Store](https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd) or [Firefox Add-ons](https://addons.mozilla.org/firefox/addon/limdex-catalog/), then reload any open Rolimon’s tabs. No desktop app is required.

Limdex is for ages 13+ (13–17 require parent or guardian review of the [Terms of Use](https://limdex.app/docs-terms)).

## Build from source

With Node.js 22+ and Python 3.12 from this repository’s root:

```powershell
node --test test/*.test.js
python -m unittest discover -s test
python tools/package_stores.py
```

See [store builds](stores/BUILD.md) for Chrome/Firefox store packaging and [Catalog Setup](https://limdex.app/docs-catalog) for Windows export integration. Run `python tools/package_extension.py` for the legacy unpacked Chrome companion (`install_host.bat` / `uninstall_host.bat`).

[Architecture](docs/architecture.md) · [Store Privacy](docs/store-privacy.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT License](LICENSE)
