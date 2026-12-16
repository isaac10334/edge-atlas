import assert from 'node:assert/strict';
import test from 'node:test';
import { serialize } from '../src/export.js';

const exportedAt = '2026-01-02T00:00:00Z';
const datasets = [{ key: 'raw', extra: { tabs: ['雪', 'omitted'], metadata: false } }];
const rows = [
  { key: 'internal', id: 2, title: '雪🪐', pinned: false, position: 0, url: 'hidden' },
  { key: 'internal', id: 1, title: 'e\u0301', pinned: true, position: null },
];
const columns = ['title', 'id', 'key', 'other'];
const output = (format, overrides = {}) => serialize({
  format, scope: 'view', exportedAt, datasets, rows, columns, ...overrides,
});

test('source JSON preserves complete original datasets, including unknown properties', () => {
  const before = structuredClone(datasets);
  assert.deepEqual(JSON.parse(output('json', { scope: 'source', rows: [] })), {
    version: 1, scope: 'source', exportedAt, datasets: before,
  });
  assert.deepEqual(datasets, before);
});

test('source flat formats include all normalized fields, never raw datasets or internal keys', () => {
  const opts = { scope: 'source', columns: ['title', 'id'] };
  const fields = 'title id sourceId source kind url domain workspace group window pinned position workspaceId groupId windowId'.split(' ');
  const [first] = output('jsonl', opts).trimEnd().split('\n').map(JSON.parse);
  assert.deepEqual(Object.keys(first), fields);
  assert.equal(first.pinned, false);
  assert.equal(first.position, 0);
  assert.equal(first.workspaceId, null);
  assert.equal(output('csv', opts).split('\r\n')[0], `"${fields.join('","')}"`);
  assert.equal(output('md', opts).split('\n')[0], `| ${fields.join(' | ')} |`);
  for (const format of ['jsonl', 'csv', 'md']) assert.doesNotMatch(output(format, opts), /internal|omitted/);
});

for (const scope of ['view', 'selected']) {
  test(`${scope} exports only ordered projected values`, () => {
    const projected = [{ title: '雪🪐', id: 2 }, { title: 'e\u0301', id: 1 }];
    assert.deepEqual(JSON.parse(output('json', { scope })), { version: 1, scope, exportedAt, rows: projected });
    assert.equal(output('jsonl', { scope }), projected.map(row => JSON.stringify(row) + '\n').join(''));
    assert.equal(output('csv', { scope }), '"title","id"\r\n"雪🪐","2"\r\n"e\u0301","1"\r\n');
    assert.equal(output('md', { scope }), '| title | id |\n| --- | --- |\n| 雪🪐 | 2 |\n| e\u0301 | 1 |\n');
  });
}

test('CSV protects formula-like strings and quotes embedded separators and newlines', () => {
  const cell = title => output('csv', { columns: ['title'], rows: [{ title }] });
  for (const value of ['=1', '+2', '-3', '@x', '\ttext', '\rtext', '\ntext', ' \u200b=1', '\ufeff＋2']) {
    assert.equal(cell(value), `"title"\r\n"'${value}"\r\n`);
  }
  assert.equal(cell('a,"b"\r\nc'), '"title"\r\n"a,""b""\r\nc"\r\n');
  assert.equal(cell(-3), '"title"\r\n"-3"\r\n');
});

test('Markdown escapes markup, entities, backslashes, pipes and physical line breaks', () => {
  const title = '🪐\\|`[x](y)<b>&amp;\r\na\rb\nc\u2028d';
  const opts = { rows: [{ title }], columns: ['title'] };
  assert.equal(output('md', opts), '| title |\n| --- |\n| 🪐&#92;&#124;&#96;&#91;x&#93;(y)&#60;b&#62;&#38;amp;<br>a<br>b<br>c<br>d |\n');
  assert.deepEqual(JSON.parse(output('jsonl', opts)), { title });
});

test('empty selections stay empty and invalid options fail closed', () => {
  const opts = { scope: 'selected', rows: [] };
  assert.deepEqual(JSON.parse(output('json', opts)).rows, []);
  assert.equal(output('jsonl', opts), '');
  assert.equal(output('csv', opts), '"title","id"\r\n');
  assert.equal(output('md', opts), '| title | id |\n| --- | --- |\n');
  assert.throws(() => output('xml'), RangeError);
  assert.throws(() => output('json', { scope: 'unknown' }), RangeError);
  assert.throws(() => output('json', { scope: 'source', datasets: undefined }), TypeError);
});
