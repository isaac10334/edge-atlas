export const labels = {
  title: 'Title', domain: 'Domain', workspace: 'Workspace', group: 'Group', source: 'Source',
  url: 'URL', window: 'Window', pinned: 'Pinned', position: 'Position', kind: 'Source type',
  id: 'Record ID', sourceId: 'Source ID', workspaceId: 'Workspace ID', groupId: 'Group ID', windowId: 'Window ID'
};
export const fields = Object.keys(labels);
export const defaults = ['title', 'url', 'workspace', 'group', 'source'];

// Keep original datasets intact. A historical GUID can occur in multiple windows.
export function normalize(ds) {
  const names = items => new Map(items.map(x => [x.id, x.name]));
  const spaces = names(ds.workspaces), groups = names(ds.groups), windows = names(ds.windows);
  return ds.tabs.map((t, i) => {
    let domain = '';
    try { domain = new URL(t.url).hostname; } catch { /* Preserve incomplete records. */ }
    return {
      key: JSON.stringify([ds.id, i]), sourceId: ds.id, source: ds.name, kind: ds.kind,
      id: t.id, title: t.title ?? '', url: t.url ?? '', domain,
      workspace: spaces.get(t.workspaceId) ?? null, group: groups.get(t.groupId) ?? null,
      window: windows.get(t.windowId) ?? null, workspaceId: t.workspaceId ?? null,
      groupId: t.groupId ?? null, windowId: ds.kind === 'sync' ? null : t.windowId ?? null,
      pinned: t.pinnedKnown === false ? null : t.pinned ?? null,
      position: t.syncType === 'workspace' || !Number.isInteger(t.index) ? null : t.index + 1
    };
  });
}

export function facetId(row, name) {
  const id = row[name + 'Id'];
  return id == null ? 'none' : JSON.stringify([row.sourceId, id]);
}

export function facets(rows, name, multi) {
  const options = new Map();
  for (const r of rows) {
    const id = facetId(r, name);
    if (!options.has(id)) {
      const text = id === 'none' ? (name === 'group' ? 'Ungrouped' : 'Unassigned') :
        (r[name] || r[name + 'Id']) + (multi ? ` · ${r.source}` : '');
      options.set(id, { id, text, count: 0 });
    }
    options.get(id).count++;
  }
  return [...options.values()].sort((a,b) => compare(a.text,b.text));
}

const compare = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' }).compare;
export function project(rows, { query, filters, sort, order }) {
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const active = Object.entries(filters).filter(([,value]) => value);
  const result = rows.filter(r => {
    if (!active.every(([name,value]) => facetId(r,name) === value)) return false;
    if (!terms.length) return true;
    const text = fields.map(f => r[f]).join(' ').toLowerCase();
    return terms.every(term => text.includes(term));
  });
  if (order.length) {
    const rank = new Map(order.map((key,i) => [key,i]));
    result.sort((a,b) => rank.get(a.key) - rank.get(b.key));
  }
  if (sort) result.sort((a,b) => {
    const x = a[sort.field], y = b[sort.field];
    if (x == null || y == null) return Number(x == null) - Number(y == null);
    return sort.dir * (typeof x === 'number' ? x-y : compare(x,y));
  });
  return result;
}

export function move(list, from, to) {
  if (from < 0 || to < 0 || from >= list.length || to >= list.length || from === to) return list;
  const next = list.slice();
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
}

// Reorder only matching slots, preserving hidden rows and source order for raw exports.
export function reorder(rows, order, visible, from, to) {
  const keys = move(visible.map(r => r.key), from, to);
  const matches = new Set(keys);
  let i = 0;
  return (order.length ? order : rows.map(r => r.key)).map(key => matches.has(key) ? keys[i++] : key);
}
