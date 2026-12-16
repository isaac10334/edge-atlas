"""Local-only, dependency-free server. Serves dist; snapshots stay outside web root."""
import datetime, json, os, pathlib, shutil, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlsplit
from export import main as build_inventory

ROOT=pathlib.Path(__file__).resolve().parents[1]
DIST=ROOT/'dist'
DATA=ROOT/'public'/'data.json'
PROFILE=pathlib.Path(os.environ.get('LOCALAPPDATA',''))/'Microsoft'/'Edge'/'User Data'/'Default'
PORT=int(os.environ.get('EDGE_ATLAS_PORT','5178'))
LOCK=threading.Lock()
TARGETS={'Sessions':'Sessions','Workspaces':'Workspaces','Sync Data/LevelDB':'SyncLevelDB'}

def source_files(profile):
 result={}
 for source,dest in TARGETS.items():
  folder=profile/source
  if not folder.is_dir():continue
  for f in folder.rglob('*'):
   if f.is_file() and f.name not in ('LOCK','LOG','LOG.old'):
    rel=pathlib.Path(dest)/f.relative_to(folder);s=f.stat()
    result[str(rel)]=(f,s.st_size,s.st_mtime_ns)
 if not any(k.startswith('SyncLevelDB') for k in result):raise ValueError('Edge sync database not found in the Default profile.')
 return result

def reindex(profile=PROFILE):
 """Copy first, decode copies, publish atomically only after successful validation."""
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
 run=ROOT/'snapshot-runs'/stamp
 snapshot=run/'snapshot';dest=snapshot/'Default'
 before=source_files(profile)
 dest.mkdir(parents=True,exist_ok=False)
 for rel,(source,size,mtime) in before.items():
  target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True)
  shutil.copy2(source,target)
 after=source_files(profile)
 fingerprint=lambda x:{k:(v[1],v[2]) for k,v in x.items()}
 if fingerprint(before)!=fingerprint(after):raise ValueError('Edge changed its files during copying. Previous index preserved. Close your main Edge windows and retry.')
 result=build_inventory(snapshot,publish=False)
 errors=[e for ds in result['datasets'] for e in ds['diagnostics'].get('parseErrors',[])]
 if errors:raise ValueError(f'Copy could not be decoded cleanly ({len(errors)} parsing errors). Previous index preserved. Close Edge and retry.')
 result['snapshotPath']=str(snapshot.relative_to(ROOT))
 result['copyNote']='Source file sizes and timestamps were stable during copying. For strongest consistency, close your main Edge windows before re-indexing. This viewer can remain open in its isolated browser profile.'
 payload=json.dumps(result,ensure_ascii=False).encode('utf-8')
 (run/'inventory.json').write_bytes(payload)
 # Both paths are explicit children of the application's public directory; originals are never moved.
 temporary=DATA.with_suffix('.pending.json')
 assert DATA.parent.resolve()==(ROOT/'public').resolve() and temporary.parent==DATA.parent
 DATA.parent.mkdir(exist_ok=True)
 temporary.write_bytes(payload);os.replace(temporary,DATA)
 return result

class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(DIST),**kwargs)
 def end_headers(self):
  self.send_header('Cache-Control','no-store')
  self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('Referrer-Policy','no-referrer')
  self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
  super().end_headers()
 def local_request(self,require_origin=False):
  port=self.server.server_port
  host=self.headers.get('Host')
  if self.headers.get_all('Host')!=[host] or host not in (f'127.0.0.1:{port}',f'localhost:{port}'):return False
  if self.headers.get('Sec-Fetch-Site') not in (None,'none','same-origin'):return False
  origins=self.headers.get_all('Origin',[])
  return origins==[f'http://{host}'] or (not origins and not require_origin)
 def reply(self,status,value):
  b=json.dumps(value,ensure_ascii=False).encode('utf-8');self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers()
  if self.command!='HEAD':self.wfile.write(b)
 def do_HEAD(self):self.do_GET()
 def do_GET(self):
  if not self.local_request():return self.reply(403,{'error':'Local request required'})
  path=urlsplit(self.path).path
  if path=='/api/health':return self.reply(200,{'service':'edge-atlas'})
  if path=='/api/data':
   try:return self.reply(200,json.loads(DATA.read_text(encoding='utf-8')))
   except (OSError,ValueError):return self.reply(503,{'error':'No readable index. Use Re-index Edge.'})
  if path.startswith('/api/'):return self.reply(404,{'error':'Unknown endpoint'})
  # Old builds may contain a copy of the index. Never serve arbitrary dist files.
  if path in ('/','/index.html'):self.path='/index.html'
  elif not path.startswith('/assets/'):return self.reply(404,{'error':'Not found'})
  try:
   target=pathlib.Path(self.translate_path(self.path)).resolve()
   allowed=target==DIST/'index.html' or target.is_relative_to(DIST/'assets')
   if not allowed or target.suffix.lower()=='.json' or not target.is_file():raise ValueError
  except (OSError,RuntimeError,ValueError):return self.reply(404,{'error':'Not found'})
  if self.command=='HEAD':return super().do_HEAD()
  super().do_GET()
 def do_POST(self):
  if not self.local_request(require_origin=True) or self.headers.get('X-Edge-Atlas')!='1':return self.reply(403,{'error':'Same-origin request required'})
  if urlsplit(self.path).path!='/api/reindex':return self.reply(404,{'error':'Unknown endpoint'})
  if self.headers.get('Content-Length','0')!='0' or self.headers.get('Transfer-Encoding'):return self.reply(400,{'error':'Request body is not supported'})
  if not LOCK.acquire(blocking=False):return self.reply(409,{'error':'An index is already running.'})
  try:
   result=reindex();return self.reply(200,{'data':result,'message':'Fresh snapshot indexed. Previous snapshots retained.'})
  except (OSError,ValueError,KeyError,IndexError) as e:
   return self.reply(409,{'error':f'Re-index failed: {e}. Previous index preserved. If files are locked, close your main Edge browser and retry.'})
  finally:LOCK.release()
 def log_message(self,format,*args):
  # Do not write tab URLs/titles into server logs.
  pass

if __name__=='__main__':
 if not (DIST/'index.html').is_file():raise SystemExit('Build the frontend first: pnpm build')
 server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
 print(f'Edge Atlas ready: http://127.0.0.1:{PORT} (Default profile; snapshots stay local)',flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
