# Build the store editions of Limdex Catalog

Use Python 3.12 with its standard library. Extract the source archive into a new directory. Open a terminal in the directory containing `tools` and `manifest.json` and run

```sh
python tools/package_stores.py --from-source
```

No network connection, Git repository, Node.js or third-party packages are required. Compare the SHA-256 of each ZIP in `build/stores` with the file submitted for the corresponding store. The build runs on Windows, macOS and Linux. For an exact reproduction, use the original extracted files with their original line endings.

The Firefox 1.4.0 submission uses the existing ID catalog@limdex.app. Compare build/stores/limdex-catalog-firefox-1.4.0.zip with the uploaded package. The builder also reproduces the Chrome 1.4.0 package. Files named chrome-* under stores are shared templates. The Firefox build uses the browser promise APIs and adds Firefox-specific optional data consent. The root manifest is an input for the legacy manual build.

## Check the browser features

Load the generated Firefox ZIP as a temporary add-on in a clean desktop Firefox profile. Open https://www.rolimons.com/catalog and choose **Allow filtering** in Catalog. Reload the page, apply a seller count filter and reopen the popup. Compare the visible IDs with Copy and Download. In Settings, enable **Use matches on Deals and profiles**, reload the catalog, then open Deals or a player profile. Turn off the preference and reload to stop reusing the matches.

## Optional Windows transfer

Firefox requires Limdex Market 0.2.5 or later. Enable its Firefox connector during Windows setup or under **Settings → Extensions → Catalog** in Market. In Catalog settings choose **Connect to Market**. Firefox asks for native messaging and optional website content and activity consent. Denial leaves filtering and export available. Connecting probes only the local connector. Return to the preview and choose **Send to Market** to stage matching IDs and filter settings for manual review under **Adurite Deals → Catalog**. No monitoring or order starts. **Disconnect Market** revokes the permissions.

For a full repository build run the same command without --from-source on a clean commit. That also creates a deterministic reviewer source ZIP. No Market installation is needed to build or use the browser features.
