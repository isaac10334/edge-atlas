# Local privacy boundary

Edge Atlas is intended for one trusted user on a trusted computer. The Python server binds to `127.0.0.1` (default port 5178). Keep it and Vite local: no LAN binding, tunnels, port forwarding or generic directory servers. Stop them when finished. Loopback, Host/Origin checks and browser security headers are **not authentication**: other local software and users can read the API or imitate browser requests.

## What stays on disk

- Re-index reads selected Edge Default profile files and copies them into `snapshot-runs/` before decoding. Runs, including incomplete copies, can remain on disk. Older `snapshot/` and manifest files may also exist. Raw files can contain more information than the UI displays.
- `public/data.json` is the current private inventory, despite the directory name. Pending writes and per-run inventories are private too. URLs can include credentials or tokens. The isolated `viewer-browser/` directory can retain history and browser state. Reports, traces and screenshots can capture the same information.
- These files are not encrypted by the app. Store the project outside shared or cloud-synced folders, restrict OS access and use disk encryption. Ignore rules do not protect backups or files already tracked. To retire copies, stop the server and isolated browser first, then review and remove only the viewer-generated state you no longer need, including backups. Never remove the original Edge profile.

## Serving and reporting

Use `pnpm build` followed by `pnpm start` for normal viewing. Rebuild before using an older installation: previous builds may contain a copied inventory. Publish reviewed source files only, never a working-directory archive or old build output. The Python server serves the built entry page and assets, not directory listings or raw JSON files. `/api/health` checks readiness without reading inventory; `/api/data` can return 503 until the user requests a successful re-index.

Vite dev (port 5179) is for trusted development only. Its proxy can reach the local API. Use synthetic data in an isolated workspace, never import private files into source, and keep dependencies updated. Opening an external link leaves the viewer's privacy boundary.

Report security concerns privately to the maintainer with versions, expected behavior and a minimal synthetic reproduction. Do not attach real snapshots, URLs, paths, logs or browser profiles. If a copy was shared, restrict access promptly and revoke any exposed tokens.
