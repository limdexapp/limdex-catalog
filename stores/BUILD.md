# Build the store editions of Limdex Catalog

Use Python 3.12 and its standard library. Open the extracted reviewer source in a terminal.

    python tools/package_stores.py --from-source

Compare the SHA-256 of the ZIPs in build/stores with the submitted artifacts. The browser build works on Windows, macOS and Linux. The Firefox edition retains catalog@limdex.app. To produce the reviewer ZIP, omit --from-source and run from a clean Git commit.

## Check filtering and file export

Load a build in a disposable desktop browser profile. Open the Rolimon's catalog, choose Enable filtering and reload the page. Apply a filter, reopen Catalog and compare the IDs from Copy and Download. Enable Use matches on Deals and profiles in Catalog Settings to test reuse, then disable it and reload the open tabs.

## Check the optional Windows helper

Run Catalog Setup and choose Chrome or Firefox. For an unpacked Chrome edition, copy the extension ID from the browser's Extensions page into Catalog Setup. After installation, go to Catalog Settings and choose Connect to Limdex. Firefox also requests optional website content and activity consent. Declining keeps filtering, Copy and Download available.

Choose Export to Limdex in the popup. The helper writes the current item IDs and filter settings to a local snapshot. Use Import from Catalog inside Market or in the Upgrade and Downgrade Only include lists in Trades. Review and save the list in the app. Disconnect Limdex revokes access in the browser and retains the latest snapshot.
