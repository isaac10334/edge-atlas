const fields = [
  'sourceId', 'source', 'kind', 'id', 'title', 'url', 'domain', 'workspace',
  'group', 'window', 'pinned', 'position', 'workspaceId', 'groupId', 'windowId',
];

function csvCell(value) {
  let text = String(value ?? '');
  // Quoting alone doesn't stop spreadsheets from evaluating cell contents.
  if (typeof value === 'string' && /^[\s\p{Cc}\p{Cf}]*[=+@\-＝＋－＠\t\r\n]/u.test(text)) {
    text = "'" + text;
  }
  return `"${text.replaceAll('"', '""')}"`;
}

function markdownCell(value) {
  // Character references avoid backslash/pipe interactions in table parsers.
  return String(value ?? '')
    .replace(/[&<>|\\`*_~[\]$!]/g, char => `&#${char.charCodeAt(0)};`)
    .replace(/\r\n|[\r\n\u0085\u2028\u2029]/g, '<br>');
}

export function serialize({ format, datasets, exportedAt, rows, columns = [], scope }) {
  if (!['source', 'view', 'selected'].includes(scope)) throw new RangeError('Invalid export scope');
  const envelope = { version: 1, scope, exportedAt };
  if (format === 'json' && scope === 'source') {
    if (datasets == null) throw new TypeError('Source JSON requires datasets');
    return JSON.stringify({ ...envelope, datasets }, null, 2);
  }

  const keys = new Set(columns.filter(key => fields.includes(key)));
  if (scope === 'source') fields.forEach(key => keys.add(key));
  const headers = [...keys];
  const project = row => Object.fromEntries(headers.map(key => [key, row[key] ?? null]));
  const csvLine = values => values.map(csvCell).join(',') + '\r\n';
  const mdLine = values => `| ${values.map(markdownCell).join(' | ')} |\n`;

  switch (format) {
    case 'json':
      return JSON.stringify({ ...envelope, rows: rows.map(project) }, null, 2);
    case 'jsonl':
      return rows.map(row => JSON.stringify(project(row)) + '\n').join('');
    case 'csv':
      return csvLine(headers) + rows.map(row => csvLine(headers.map(key => row[key]))).join('');
    case 'md':
      return mdLine(headers) + mdLine(headers.map(() => '---')) +
        rows.map(row => mdLine(headers.map(key => row[key]))).join('');
    default:
      throw new RangeError('Invalid export format');
  }
}
