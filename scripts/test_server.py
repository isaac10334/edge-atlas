import http.client,json,pathlib,shutil,subprocess,tempfile,threading,unittest
import open as launcher
from unittest.mock import patch
import server

class ReindexTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.temp.name);self.profile=self.root/'source';self.source=self.profile/'Sync Data'/'LevelDB'/'CURRENT';self.source.parent.mkdir(parents=True);self.source.write_text('fixture')
  self.public=self.root/'public';self.public.mkdir();self.data=self.public/'data.json';self.data.write_text('{"previous":true}')
  self.patches=[patch.object(server,'ROOT',self.root),patch.object(server,'DATA',self.data)]
  for p in self.patches:p.start()
 def tearDown(self):
  for p in self.patches:p.stop()
  self.temp.cleanup()
 def test_success_retains_source_and_previous_run(self):
  inventory={'datasets':[{'diagnostics':{'parseErrors':[]}}]}
  with patch.object(server,'build_inventory',return_value=inventory):
   result=server.reindex(self.profile)
  self.assertEqual(self.source.read_text(),'fixture');self.assertIn('snapshotPath',result)
  self.assertTrue((self.root/result['snapshotPath']/'Default'/'SyncLevelDB'/'CURRENT').exists())
  self.assertEqual(json.loads(self.data.read_text())['datasets'],inventory['datasets'])
 def test_locked_file_keeps_previous_index(self):
  with patch.object(server.shutil,'copy2',side_effect=PermissionError('locked')):
   with self.assertRaises(PermissionError):server.reindex(self.profile)
  self.assertEqual(self.data.read_text(),'{"previous":true}')
 def test_changing_source_keeps_previous_index(self):
  old=server.source_files(self.profile);new={k:(v[0],v[1]+1,v[2]) for k,v in old.items()}
  with patch.object(server,'source_files',side_effect=[old,new]):
   with self.assertRaisesRegex(ValueError,'changed'):server.reindex(self.profile)
  self.assertEqual(self.data.read_text(),'{"previous":true}')
 def test_parse_failure_keeps_previous_index(self):
  with patch.object(server,'build_inventory',return_value={'datasets':[{'diagnostics':{'parseErrors':['bad']}}]}):
   with self.assertRaisesRegex(ValueError,'decoded'):server.reindex(self.profile)
  self.assertEqual(self.data.read_text(),'{"previous":true}')
 def test_first_publish_creates_public(self):
  self.data.unlink();self.public.rmdir()
  with patch.object(server,'build_inventory',return_value={'datasets':[]}):
   server.reindex(self.profile)
  self.assertTrue(self.data.is_file())


class HttpTests(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  root=pathlib.Path(temp.name);dist=root/'dist';(dist/'assets').mkdir(parents=True)
  (dist/'index.html').write_text('viewer');(dist/'assets'/'app.js').write_text('app')
  (dist/'data.json').write_text('stale');self.data=root/'missing.json'
  for name,value in [('DIST',dist),('DATA',self.data),('reindex',lambda:{'datasets':[]})]:
   change=patch.object(server,name,value);change.start();self.addCleanup(change.stop)
  httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  self.port=httpd.server_port;self.origin=f'http://127.0.0.1:{self.port}'
  thread=threading.Thread(target=httpd.serve_forever,args=(.02,),daemon=True);thread.start()
  self.addCleanup(httpd.server_close);self.addCleanup(thread.join);self.addCleanup(httpd.shutdown)

 def request(self,path,method='GET',**headers):
  conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=2)
  try:
   conn.request(method,path,headers=headers);response=conn.getresponse()
   self.assertEqual(response.getheader('Cache-Control'),'no-store')
   return response.status,response.read()
  finally:conn.close()

 def test_first_launch_and_data(self):
  with patch.object(launcher,'PORT',self.port):self.assertTrue(launcher.ready())
  self.assertEqual(self.request('/api/data')[0],503)
  self.data.write_text('{"datasets":[]}')
  self.assertEqual(self.request('/api/data'),(200,b'{"datasets": []}'))

 def test_static(self):
  self.assertEqual(self.request('/'),(200,b'viewer'))
  self.assertEqual(self.request('/assets/app.js?v=1'),(200,b'app'))
  for method in ('GET','HEAD'):
   for path in ('/data.json','/assets/','/assets/%2e%2e/data.json','/public/data.json'):
    self.assertEqual(self.request(path,method)[0],404)
   self.assertEqual(self.request('/',method,Host='other.invalid')[0],403)
   self.assertEqual(self.request('/api/data',method,Origin='null')[0],403)
   self.assertEqual(self.request('/api/data',method,**{'Sec-Fetch-Site':'cross-site'})[0],403)

 def test_reindex_requires_exact_origin_and_header(self):
  def post(**headers):return self.request('/api/reindex','POST',**headers)
  marker={'X-Edge-Atlas':'1'}
  self.assertEqual(post(Origin=self.origin)[0],403)
  self.assertEqual(post(**marker)[0],403)
  self.assertEqual(post(Origin=f'http://localhost:{self.port}',**marker)[0],403)
  status,body=post(Origin=self.origin,**marker)
  self.assertEqual(status,200);self.assertEqual(json.loads(body)['data'],{'datasets':[]})


@unittest.skipUnless(shutil.which('node') and (server.ROOT/'node_modules/vite').is_dir(),'Requires Node and Vite')
class ViteTests(unittest.TestCase):
 def test_private_files_outside_dev_and_build(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp)
   for name in ['public/data.json','snapshot/private.txt','scripts/private.txt','viewer-browser/private.txt','secret.txt']:
    path=root/name;path.parent.mkdir(exist_ok=True);path.write_text('"SYNTHETIC_PRIVATE"')
   (root/'src').mkdir();(root/'src/main.js').write_text('console.log("fixture")')
   (root/'index.html').write_text('<script type="module" src="/src/main.js"></script>')
   subprocess.run(['node','--input-type=module','-',tmp],cwd=server.ROOT,check=True,text=True,timeout=30,input="""
import assert from 'node:assert/strict';
import {createServer,build} from 'vite';
import {createServer as createHttpServer} from 'node:http';
let calls=0;
const mock=createHttpServer((req,res)=>{
  calls++;
  assert.equal(req.headers.origin,'http://'+req.headers.host);
  assert.equal(req.headers['x-edge-atlas'],'1');
  res.end('fixture');
});
await new Promise(resolve=>mock.listen(0,'127.0.0.1',resolve));
process.env.EDGE_ATLAS_PORT=String(mock.address().port);
const {default:config}=await import('./vite.config.js');
const options={...config,root:process.argv[2],configFile:false,logLevel:'silent',
  server:{...config.server,port:0,watch:null,hmr:false}};
await build(options);
const server=await createServer(options);
try {
  await server.listen();
  const url='http://127.0.0.1:'+server.httpServer.address().port;
  for(const path of ['/','/src/main.js','/@vite/client']) {
    const r=await fetch(url+path);assert.equal(r.status,200,path);
  }
  for(const path of ['/data.json','/public/data.json?raw','/scripts/private.txt','/snapshot/private.txt','/viewer-browser/private.txt','/secret.txt']) {
    const r=await fetch(url+path);assert.ok(!(await r.text()).includes('SYNTHETIC_PRIVATE'),path);
  }
  const post=origin=>fetch(url+'/api/reindex',{method:'POST',headers:{Origin:origin,'X-Edge-Atlas':'1'}});
  assert.equal((await post('https://other.invalid')).status,403);
  assert.equal(calls,0);
  assert.equal(await (await post(url)).text(),'fixture');
  assert.equal(calls,1);
} finally {await server.close();mock.close()}
""")
   self.assertFalse((root/'dist/data.json').exists())
   self.assertTrue(list((root/'dist/assets').glob('*.js')))

if __name__=='__main__':unittest.main(verbosity=2)
