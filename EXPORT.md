# Export contract

`serialize({ format, datasets, exportedAt, rows, columns, scope })` in [export.js](src/export.js) returns text without a BOM. Save it as UTF-8. The serializer does no I/O, filtering, sorting, or selection. Supply an ISO timestamp as `exportedAt`, preordered normalized `rows` for the requested scope, and `columns` as ordered field names.

| Scope | `json` | `jsonl`, `csv`, `md` |
| --- | --- | --- |
| `source` | Complete original `datasets` as JSON values, including unknown fields | All source rows and all normalized fields |
| `view` | Projected view rows | Projected view rows |
| `selected` | Projected selected rows | Projected selected rows |

**Source JSON includes data hidden by the view.** Use a projection to share only chosen rows and columns. Review titles and URLs before sharing; exports are not redacted.

Normalized fields: `sourceId`, `source`, `kind`, `id`, `title`, `url`, `domain`, `workspace`, `group`, `window`, `pinned`, `position`, `workspaceId`, `groupId`, `windowId`. Unknown fields and the internal `key` are excluded from normalized exports. Source tables append missing fields in the order above. Projections never add fields.

- **JSON:** Version 1 envelopes contain `version`, `scope`, `exportedAt`, and exactly one of `datasets` or `rows`. Source preserves the parsed data, not original file whitespace. Missing normalized values become `null`.
- **JSONL:** One normalized JSON object per LF-terminated line, without an envelope. Zero rows produce an empty string.
- **CSV:** Quoted headers and cells, doubled embedded quotes, CRLF records. Formula-like strings receive a leading apostrophe, including after leading whitespace or invisible controls. For fidelity use JSON; spreadsheet importers can reinterpret text.
- **Markdown:** A GitHub-style table with escaped punctuation and HTML, and `<br>` for embedded line breaks. URLs are text, not constructed links.

CSV and Markdown retain headers for empty results and render nulls as empty cells. Run synthetic checks with `node --test scripts/export.test.mjs`.
