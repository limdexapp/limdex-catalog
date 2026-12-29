# Architecture

The unified [Chrome and Firefox store builds](../stores/BUILD.md) use an isolated
`stores/bridge.js` on the Rolimon’s catalog page. The popup requests numeric
IDs from that tab, applying pending filter edits before returning the list.
Configs and excluded IDs use the website’s local storage. The popup keeps
theme and separator choices in its own origin, while extension storage keeps
Drop Detection rules and passes only hidden IDs to the page. For the exclusion
picker, the popup requests catalog names, acronyms, and IDs from the active
tab, searches locally, and saves only selected IDs.

On-page helpers provide inactive controls on Deals (`Catalog Filters`) and
player profiles (`Catalog Limiteds`) that compare listings and inventory
against saved catalog matches when clicked. With the optional per-user
**Catalog Setup** native-messaging connector, **Export to Limdex** can stage
displayed IDs and filter settings for both Limdex Market and Limdex Trades on
Windows. Disconnecting in the popup revokes optional browser permissions.

## Legacy unpacked companion

`content.js` runs in the catalog page's MAIN world. `bridge.js` relays between
the extension and that page. `popup.html`, `popup.css`, and `popup.js`
implement export preview and drop-detection settings. `profile.js` and
`deals_uncap.js` support their corresponding page integrations.

`presence.js` is a Manifest V3 service worker that schedules one named Chrome
alarm and posts a fixed availability message to Market over loopback. It omits
credentials, refuses redirects, and ignores responses. Detection does not
establish sender identity or verify the Windows staging host.

`rolimons_sync_host.py` receives native messages and stages IDs and filter data
in the desktop app's local configuration. Generated host-registration files and
runtime configuration are not part of this repository.

The extension stores its preferences locally. Visiting third-party sites
still makes those sites' normal requests; no claim of a completely offline
live catalog is implied.
