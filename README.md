# Edge Atlas

A local Windows desktop viewer for consolidating Microsoft Edge records before moving them into another tool. Inspect saved workspaces, groups, session files and partial historical logs together or separately. The viewer runs in an isolated Edge app window backed by a Python loopback server. No sign-in, cloud API or browser extension is required.

## Start

Install Microsoft Edge, Python 3.10+, Node.js 22.12+ and pnpm 10. From the project directory:

```powershell
pnpm install --frozen-lockfile
pnpm build
& '.\Open Edge Atlas.cmd'
```

Or double-click **Open Edge Atlas.cmd** after building. Set `PYTHON` to an executable path if `python` is not on PATH. On first launch, close your main Edge windows and choose **Re-index Edge**. The isolated viewer can stay open. If port 5178 is occupied, stop any older Atlas server or set `EDGE_ATLAS_PORT` before launch. Rebuild and restart the server after updating.

**This repository contains code, not a sample inventory.** Use a private, non-synced directory. Read [the privacy boundary](SECURITY.md) before indexing. Don't share your working folder, downloads, builds, or screenshots of real records.

## Explore and export

1. Click a source name to isolate it or use checkboxes to combine snapshots. Similar URLs and IDs may occur in multiple sources. Records are not deduplicated, and counts are not live tab counts.
2. Search across fields, including hidden ones. Narrow by workspace, group or window. Dropdown counts describe the active sources before filtering.
3. Switch between **Table** and **Cards**. Click a table header to cycle ascending, descending and unsorted. Drag the dotted handles to move rows or columns, or focus a handle and press Alt + the corresponding arrow key. Clear sorting before moving rows. Filtering leaves hidden rows in their original slots.
4. Choose columns and their order. The viewer remembers the layout locally, not your searches or selections. Changing sources clears manual row order, filters and selections. Reordering never modifies Edge.
5. **Export** the current view across all pages, the selected records still matching it, or the full active sources. Choose JSON, JSON Lines, CSV or Markdown. For migration, **Full sources → JSON** preserves original parsed IDs, relationships, position tokens, diagnostics and metadata. View exports use only displayed fields, not auxiliary links or controls. See [export schema and tradeoffs](EXPORT.md).

## Coverage and limits

The indexer reads the standard Windows Edge **Default** profile. It copies Sessions, Workspaces and the sync LevelDB to a new local run. Decoding uses the copies, checks file sizes and timestamps, and replaces the inventory only after validation. A locked or changing source can prevent an update; close Edge and retry. Earlier runs remain on disk. This is not a transactional backup.

Saved sync state may lag the cloud. Workspace associations use stored parent IDs and exact window GUID matches, not OS desktop identifiers. Workspace-level order is unverified; missing values display as a dash. Historical logs may reflect closed tabs or earlier navigations. Session decoding is best effort; see [Chromium's session commands](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/components/sessions/core/session_service_commands.cc). Edge-specific formats can change. Bookmarks, full history and non-Edge connectors are not included.

## Develop and verify

`pnpm start` serves the build at `http://127.0.0.1:5178`. For development, run `pnpm dev` in another terminal on port 5179; it proxies the API. See [working rules](AGENTS.md) before contributing.

```powershell
python -B -m unittest discover -s scripts -p 'test_*.py'
pnpm test
pnpm build
pnpm test:ui
```

Tests use synthetic inputs. The UI suite runs installed Edge headlessly with intercepted requests, without the local server or a real re-index.
