import React, { useRef, useState } from 'react';
import { fields, labels, move, defaults } from './model.js';

export function Columns({ columns, setColumns }) {
  return <details className="columns"><summary>Columns · {columns.length}</summary>
    <div className="panel">{[...columns, ...fields.filter(f => !columns.includes(f))].map((f,i) => {
      const on = columns.includes(f);
      return <div className="line" key={f}>
        <label><input type="checkbox" checked={on} disabled={on && columns.length === 1}
          onChange={() => setColumns(on ? columns.filter(c => c !== f) : [...columns, f])}/>{labels[f]}</label>
        {on && <><button disabled={!i} aria-label={`Move ${labels[f]} left`} onClick={() => setColumns(move(columns,i,i-1))}>←</button>
          <button disabled={i === columns.length-1} aria-label={`Move ${labels[f]} right`} onClick={() => setColumns(move(columns,i,i+1))}>→</button></>}
      </div>;
    })}<button onClick={() => setColumns(defaults)}>Restore defaults</button></div>
  </details>;
}

function Cell({ row, field }) {
  const value = row[field];
  if (value == null || value === '') return <span className="muted">—</span>;
  if (field === 'pinned') return value ? 'Yes' : 'No';
  if ((field === 'title' || field === 'url') && /^https?:\/\//i.test(row.url)) {
    return <a href={row.url} target="_blank" rel="noopener noreferrer" title={value}>{value}</a>;
  }
  return <span title={String(value)}>{value}</span>;
}

function Copy({ row }) {
  const [message, setMessage] = useState('Copy');
  return <button disabled={!row.url} aria-label={`Copy URL for ${row.title}`} onClick={async () => {
    try { await navigator.clipboard.writeText(row.url); setMessage('Copied'); }
    catch { setMessage('Failed'); }
  }}>{message}</button>;
}

export function Views({ mode, rows, offset, columns, setColumns, sort, setSort, selected, toggle, moveRow }) {
  const drag = useRef(null);
  const [target, setTarget] = useState('');
  function finish() { drag.current = null; setTarget(''); }
  function destination(type, index, change) {
    return {
      'data-drop': target === type + index,
      onDragOver(e) {
        if (drag.current?.type !== type) return;
        e.preventDefault(); setTarget(type + index);
      },
      onDrop(e) {
        if (drag.current?.type !== type) return;
        e.preventDefault(); change(drag.current.index, index); finish();
      }
    };
  }
  function grip(type, index, change, name) {
    const disabled = type === 'row' && !!sort;
    const keys = type === 'row' ? ['ArrowUp','ArrowDown'] : ['ArrowLeft','ArrowRight'];
    const hint = disabled ? 'Clear sorting to reorder rows' : `Drag or press Alt + ${keys.join(' / ')}`;
    return <button className="grip" disabled={disabled} title={hint} aria-label={`Move ${name}. ${hint}`}
      draggable={!disabled} onDragStart={e => { drag.current = { type, index }; e.dataTransfer.effectAllowed = 'move'; }}
      onDragEnd={finish} onKeyDown={e => {
        if (!e.altKey || !keys.includes(e.key)) return;
        e.preventDefault(); change(index, index + (e.key === keys[0] ? -1 : 1));
      }}>⠿</button>;
  }
  const checkbox = r => <input type="checkbox" aria-label={`Select ${r.title}`} checked={selected.has(r.key)} onChange={() => toggle(r.key)}/>;
  if (mode === 'Cards') return <div className="cards">{rows.map(r => <article key={r.key}>
    <div className="line">{checkbox(r)}<strong>{r.domain || 'Record'}</strong><Copy row={r}/></div>
    {columns.map(f => <div className="property" key={f}><small>{labels[f]}</small><Cell row={r} field={f}/></div>)}
  </article>)}</div>;
  const moveColumn = (i,j) => setColumns(move(columns,i,j));
  return <table aria-label="Library records"><thead><tr><th scope="col">Move</th><th scope="col">Pick</th>
    {columns.map((f,i) => {
      const dir = sort?.field === f ? sort.dir : 0;
      return <th key={f} scope="col" {...destination('col',i,moveColumn)} aria-sort={dir ? dir === 1 ? 'ascending' : 'descending' : 'none'}>
        {grip('col',i,moveColumn,labels[f])}<button className="sort" onClick={() => setSort(dir === -1 ? null : {field:f,dir:dir ? -1 : 1})}>
          {labels[f]} {dir === 1 ? '↑' : dir === -1 ? '↓' : '↕'}</button></th>;
    })}<th scope="col">URL action</th></tr></thead>
    <tbody>{rows.map((r,i) => <tr key={r.key} data-selected={selected.has(r.key)} {...destination('row',offset+i,moveRow)}>
      <td>{grip('row',offset+i,moveRow,`row ${offset+i+1}`)}</td><td>{checkbox(r)}</td>
      {columns.map(f => <td key={f} data-field={f}><Cell row={r} field={f}/></td>)}<td><Copy row={r}/></td>
    </tr>)}</tbody></table>;
}
