import test from 'node:test';
import assert from 'node:assert/strict';
import { facets, normalize, project, reorder } from '../src/model.js';

const dataset = id => ({ id, name: id, kind:'sync', groups:[], windows:[], workspaces:[{ id:'1', name:'Space' }],
  tabs:['Topic 10','Other','Topic 2'].map((title,i) => ({ title, id:'same', workspaceId:'1', url:'https://example.invalid', index:i, pinnedKnown:false, pinned:false })) });
const rows = ['a','b'].flatMap(id => normalize(dataset(id)));
const base = { query:'', filters:{}, order:[] };

test('source-scoped identities, nullable state and filters', () => {
  assert.equal(new Set(rows.map(r => r.key)).size, 6);
  assert.equal(rows[0].pinned,null);
  const options = facets(rows,'workspace',true);
  assert.equal(options.length,2);
  assert.deepEqual(project(rows,{...base, filters:{workspace:options[0].id, group:'none'}}),rows.slice(0,3));
});
test('natural sorting, search and stable ties', () => {
  assert.deepEqual(project(rows,{...base,query:'example topic',sort:{field:'title',dir:1}}),[rows[2],rows[5],rows[0],rows[3]]);
});
test('filtered moves keep hidden slots and leave original order intact', () => {
  const order = reorder(rows,[],project(rows,{...base,query:'topic'}),0,2);
  assert.deepEqual(project(rows,{...base,order}),[2,1,3,0,4,5].map(i => rows[i]));
  assert.equal(rows[0].title,'Topic 10');
});
