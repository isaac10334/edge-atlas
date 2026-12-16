import React, { useRef, useState } from 'react';
import { serialize } from './export.js';
import { fields } from './model.js';

const formats = { json: 'JSON', jsonl: 'JSON Lines', csv: 'CSV', md: 'Markdown' };
export function ExportDialog({ datasets, exportedAt, rows, visible, selected, columns }) {
  const dialog = useRef(null);
  const [scope, setScope] = useState('view');
  const [format, setFormat] = useState('json');
  const picked = visible.filter(r => selected.has(r.key));
  const output = { source: rows, selected: picked, view: visible }[scope];
  function download() {
    const text = serialize({ scope, format, datasets, exportedAt, rows: output, columns: scope === 'source' ? fields : columns });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], {type:'application/octet-stream'}));
    a.download = `atlas-${scope}-${new Date().toISOString().slice(0,10)}.${format}`;
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    dialog.current.close();
  }
  return <><button className="primary" onClick={() => {
    setScope(picked.length ? 'selected' : 'view'); dialog.current.showModal();
  }}>Export ↓</button>
    <dialog ref={dialog} aria-labelledby="export-title">
      <h2 id="export-title">Export records</h2>
      <label>Include<select aria-label="Include" value={scope} onChange={e => setScope(e.target.value)}>
        <option value="view">Current view · {visible.length}</option>
        <option value="selected" disabled={!picked.length}>Selected in view · {picked.length}</option>
        <option value="source">Full sources ({datasets.length}) · {rows.length}</option>
      </select></label>
      <label>Format<select value={format} onChange={e => setFormat(e.target.value)}>
        {Object.entries(formats).map(([value,name]) => <option value={value} key={value}>{name}</option>)}
      </select></label>
      <p>{scope !== 'source' ? `All matching pages in display order. Fields: ${columns.join(', ')}.` :
        format === 'json' ? 'Complete datasets, including source metadata, IDs, and diagnostics. Ignores view settings.' :
        'All records and normalized fields, in original order. Use JSON for complete source metadata.'}</p>
      <p>May contain private URLs and titles. Save outside the project.</p>
      <div className="actions"><button onClick={() => dialog.current.close()}>Cancel</button>
        <button disabled={!output.length && scope !== 'source'} className="primary" onClick={download}>Download {formats[format]}</button></div>
    </dialog></>;
}
