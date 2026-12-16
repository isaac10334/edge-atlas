import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { defaults, facets, fields, labels, normalize, project, reorder } from './model.js';
import { Views, Columns } from './Views.jsx';
import { ExportDialog } from './ExportDialog.jsx';
import './style.css';

const size = 100;
const number = n => n.toLocaleString();
function readColumns() {
  try {
    const saved = JSON.parse(localStorage.getItem('atlas.columns'));
    if (Array.isArray(saved) && saved.length && saved.every(f => fields.includes(f))) return [...new Set(saved)];
  } catch { /* Storage can be disabled. */ }
  return defaults;
}

function Library({ data, refresh }) {
  const [ids, setIds] = useState([data.datasets[0].id]);
  const [mode, setMode] = useState('Table');
  const [columns, updateColumns] = useState(readColumns);
  const [filters, setFilters] = useState({});
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState(null);
  const [order, setOrder] = useState([]);
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState(new Set());
  const scroll = useRef(null);
  const datasets = useMemo(() => data.datasets.filter(d => ids.includes(d.id)), [data,ids]);
  const rows = useMemo(() => datasets.flatMap(normalize), [datasets]);
  const options = useMemo(() => Object.fromEntries(['workspace','group','window'].map(name =>
    [name, facets(rows,name,ids.length > 1)])), [rows,ids]);
  const visible = useMemo(() => project(rows,{query, filters, sort, order}), [rows,query,filters,sort,order]);
  const picked = visible.filter(r => selected.has(r.key)).length;
  const pages = Math.max(1, Math.ceil(visible.length / size));
  const offset = page * size;
  useEffect(() => { if (scroll.current) scroll.current.scrollTop = 0; }, [page,query,filters,sort,ids,mode]);
  function reset() { setQuery(''); setFilters({}); setPage(0); }
  function sources(next) {
    setIds(next); reset(); setSelected(new Set()); setOrder([]);
  }
  function changeSort(next) { setSort(next); setPage(0); }
  function setColumns(next) {
    if (!next.includes(sort?.field) && sort) changeSort(null);
    updateColumns(next);
    try { localStorage.setItem('atlas.columns', JSON.stringify(next)); } catch { /* Session only. */ }
  }
  function toggle(key) {
    const next = new Set(selected);
    if (!next.delete(key)) next.add(key);
    setSelected(next);
  }
  function moveRow(from,to) {
    if (sort || to < 0 || to >= visible.length) return;
    setOrder(reorder(rows,order,visible,from,to)); setPage(Math.floor(to / size));
  }
  return <div className="app">
    <aside>
      <div className="brand"><b>EA</b> Edge Atlas</div>
      <div className="line"><h2>Sources</h2><button onClick={() => sources(data.datasets.map(d => d.id))}>All</button></div>
      <nav aria-label="Sources">{data.datasets.map(d => <div className="source" key={d.id} data-selected={ids.includes(d.id)}>
        <input type="checkbox" aria-label={`Include ${d.name}`} checked={ids.includes(d.id)} disabled={ids.length === 1 && ids.includes(d.id)}
          onChange={e => sources(e.target.checked ? [...ids,d.id] : ids.filter(id => id !== d.id))}/>
        <button onClick={() => sources([d.id])} title="Show only this source">{d.name}<small>{d.kind} · {number(d.tabs.length)} records</small></button>
      </div>)}</nav>
      <p>Click a name to isolate it. Check boxes to combine sources. Overlapping records stay separate.</p>
      <div className="local"><strong>Local snapshot</strong><p>{new Date(data.exportedAt).toLocaleString()}</p>
        {refresh}<p>Close main Edge windows before indexing. Your browser data is read only.</p></div>
    </aside>
    <main>
      <header className="line"><div><small>LIBRARY / {ids.length} {ids.length === 1 ? 'SOURCE' : 'SOURCES'}</small>
        <h1>{number(rows.length)} records</h1></div>
        <ExportDialog {...{datasets,rows,visible,selected,columns}} exportedAt={data.exportedAt}/></header>
      <details className="notes"><summary>{datasets.some(d => d.kind === 'historical') ? 'Includes incomplete historical logs — not current tabs' : 'Snapshot coverage & diagnostics'}</summary>
        {datasets.map(d => <section key={d.id}><strong>{d.name}</strong> · {d.source}
          <p>{d.workspaces.length} workspaces · {d.groups.length} groups · {d.windows.length} windows · {d.diagnostics?.parseErrors?.length || 0} parse errors · {d.diagnostics?.navigationFallbacks || 0} navigation fallbacks</p>
          <ul>{d.notes.map((n,i) => <li key={i}>{n}</li>)}</ul></section>)}</details>
      <div className="tools"><input type="search" aria-label="Search records" placeholder="Search across all fields…" value={query} onChange={e => { setQuery(e.target.value); setPage(0); }}/>
        {Object.entries(options).map(([name,items]) => name === 'window' && !datasets.some(d => d.windows.length) ? null :
          <select key={name} aria-label={labels[name]} value={filters[name] || ''} onChange={e => { setFilters({...filters,[name]:e.target.value}); setPage(0); }}>
            <option value="">All {name}s</option>{items.map(o => <option key={o.id} value={o.id}>{o.text} ({o.count})</option>)}
          </select>)}<button onClick={reset}>Clear filters</button></div>
      <div className="actions"><div className="switch">{['Table','Cards'].map(m => <button key={m} aria-pressed={mode === m} onClick={() => setMode(m)}>{m}</button>)}</div>
        <Columns {...{columns,setColumns}}/>
        {sort && <button onClick={() => changeSort(null)}>Clear sort: {labels[sort.field]} {sort.dir === 1 ? '↑' : '↓'} ×</button>}
        {!!order.length && <button onClick={() => setOrder([])}>Reset row order</button>}
        <span className="spacer"/><strong aria-live="polite">{number(visible.length)} results</strong>
        <button disabled={!visible.length} onClick={() => setSelected(new Set(visible.map(r => r.key)))}>Select results</button>
        {!!selected.size && <button onClick={() => setSelected(new Set())}>Clear {picked} selected{selected.size > picked ? ` + ${selected.size-picked} hidden` : ''}</button>}
      </div>
      <div className="viewport" ref={scroll}>{visible.length ? <Views {...{mode,offset,columns,setColumns,sort,selected,toggle,moveRow}} setSort={changeSort} rows={visible.slice(offset,offset+size)}/> :
        <div className="empty"><h2>No matching records</h2><button onClick={reset}>Clear search and filters</button></div>}</div>
      <footer className="actions"><span>{mode === 'Table' ? 'Drag ⠿ or use Alt + arrows to reorder' : 'Switch to Table to reorder or sort'}</span><span className="spacer"/>
        <button disabled={!page} onClick={() => setPage(page-1)}>← Previous</button>{page+1} / {pages}<button disabled={page+1 >= pages} onClick={() => setPage(page+1)}>Next →</button></footer>
    </main>
  </div>;
}

function App() {
  const [data,setData] = useState(null);
  const [message,setMessage] = useState('');
  const [failed,setFailed] = useState(false);
  const [busy,setBusy] = useState(true);
  async function load(reindex = false) {
    setBusy(true); setFailed(false); setMessage(reindex ? 'Building local snapshot…' : 'Loading…');
    try {
      const response = await fetch(reindex ? '/api/reindex' : '/api/data', reindex ? { method:'POST', headers:{'X-Edge-Atlas':'1'} } : {});
      const result = await response.json();
      if (!response.ok) throw Error(result.error || 'Snapshot unavailable');
      const next = reindex ? result.data : result;
      if (!next.datasets?.length) throw Error('No sources indexed yet.');
      setData(next); setMessage(reindex ? `${result.message} ${next.copyNote || ''}` : '');
    } catch (e) { setFailed(true); setMessage(e.message); }
    finally { setBusy(false); }
  }
  useEffect(() => { load(); }, []);
  const refresh = <><button disabled={busy} onClick={() => load(true)}>Re-index Edge</button>
    {message && <p role={failed ? 'alert' : 'status'}>{message}</p>}</>;
  if (!data) return <main><h1>Edge Atlas</h1><p>Close your main Edge windows before creating a local snapshot of the Default profile.</p>{refresh}</main>;
  return <Library key={data.exportedAt} data={data} refresh={refresh}/>;
}
createRoot(document.getElementById('root')).render(<App/>);
