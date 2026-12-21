# Build the store editions of Limdex Catalog

Use Python 3.12 with its standard library. Extract the source archive into a new directory. Open a terminal in the directory containing `tools` and `manifest.json` and run

```sh
python tools/package_stores.py --from-source
```

No network connection, Git repository, Node.js or third-party packages are required. Compare the SHA-256 of each ZIP in `build/stores` with the file submitted for the corresponding store. The build runs on Windows, macOS and Linux. For an exact reproduction, use the original extracted files with their original line endings.

Chrome 1.4.0 uses the existing listing. Firefox 1.3.1 remains unchanged. This source bundle is for Chrome review only. Do not replace the pending Firefox package.

The store builder produces a Chrome manifest with storage and optional native messaging. Catalog filtering keeps its existing opt-in. Deals and player pages use a second, initially disabled preference. The shared page code receives no desktop permission. Only the popup can request a native connection. Connect sends a version probe. Send validates the current catalog matches against the preview, then stages IDs and filter settings in Market. A separate Windows app is needed only for this optional action.

To test the browser features, load the extracted Chrome build in a clean Chrome profile. Choose **Allow filtering**, reload the catalog, set a minimum seller count and try Copy. In Settings, enable **Use matches on Deals and profiles**, reload the catalog, then reload a Deals page or a player profile. Turn it off and reload these tabs to restore ordinary browsing. To test the optional Windows path use the signed listing identity. The connector rejects other extension IDs.

When building from the full repository use `python tools/package_stores.py` on a clean commit. It produces deterministic store ZIPs and a reviewer source ZIP. The Firefox artifact is generated for reproducibility only. Chrome 1.4 is the only update in this release.
