"""Read ONLY the local snapshot. No Edge profile is opened or changed.
SNSS layout reference: Chromium components/sessions/core/session_service_commands.cc.
Edge-specific commands are not assumed to have Chromium meanings.
"""
import collections, datetime, hashlib, json, pathlib, struct
ROOT = pathlib.Path(__file__).resolve().parents[1]
SNAP = ROOT / 'snapshot'
COLORS = ['#8b949e','#5695ff','#f27782','#f4c668','#69c694','#e694ce','#bc98f4','#67cbd4','#ed9d63']
class Pickle:
 def __init__(self, b): self.b=b; self.p=4
 def take(self,n):
  if n<0 or self.p+n>len(self.b): raise ValueError('truncated pickle')
  x=self.b[self.p:self.p+n];self.p+=n;return x
 def integer(self): return struct.unpack('<i',self.take(4))[0]
 def string(self,wide=False):
  n=self.integer(); raw=self.take(n*(2 if wide else 1));self.p=(self.p+3)&~3
  return raw.decode('utf-16-le' if wide else 'utf-8',errors='replace')
def commands(b):
 if b[:4]!=b'SNSS' or struct.unpack_from('<I',b,4)[0]!=3: raise ValueError('Unsupported SNSS version')
 p=8
 while p<len(b):
  if p+2>len(b):raise ValueError('Truncated command length')
  n=struct.unpack_from('<H',b,p)[0];p+=2
  if n<1 or p+n>len(b):raise ValueError('Truncated command')
  yield b[p],b[p+1:p+n]
  p+=n

def parse_session(file):
 tabs={}; windows={}; groups={}; errors=[]; counts=collections.Counter()
 def tab(i):return tabs.setdefault(i,{'id':str(i),'windowId':None,'index':0,'selectedNavigation':0,'pinned':False,'groupId':None,'navs':{}})
 def win(i):return windows.setdefault(i,{'id':str(i),'name':f'Window {i}','workspaceId':None})
 try:
  for c,d in commands(file.read_bytes()):
   counts[c]+=1
   try:
    if c==0:
     w,t=struct.unpack_from('<ii',d);tab(t)['windowId']=str(w);win(w)
    elif c in (2,7):
     t,n=struct.unpack_from('<ii',d);tab(t)['index' if c==2 else 'selectedNavigation']=n
    elif c==6:
     p=Pickle(d);t=p.integer();n=p.integer();url=p.string();title=p.string(True)
     tab(t)['navs'][n]={'url':url,'title':title}
    elif c==12:
     t=struct.unpack_from('<i',d)[0];tab(t)['pinned']=bool(d[4])
    elif c==16:tabs.pop(struct.unpack_from('<i',d)[0],None)
    elif c==17:
     w=struct.unpack_from('<i',d)[0];windows.pop(w,None)
     tabs={i:t for i,t in tabs.items() if t['windowId']!=str(w)}
    elif c==25:
     t=struct.unpack_from('<i',d)[0];tab(t)['groupId']=d[8:24].hex() if d[24] else None
    elif c==27:
     p=Pickle(d);gid=p.take(16).hex();title=p.string(True);color=p.integer();collapsed=bool(p.integer())
     groups[gid]={'id':gid,'name':title or 'Untitled group','color':COLORS[color] if 0<=color<len(COLORS) else COLORS[0],'collapsed':collapsed}
    elif c==31:
     p=Pickle(d);w=p.integer();win(w)['name']=p.string()
    elif c==24:
     t,start,count=struct.unpack_from('<iii',d);o=tab(t);o['navs']={i if i<start else i-count:v for i,v in o['navs'].items() if not start<=i<start+count}
    elif c==5:
     t,n=struct.unpack_from('<ii',d);o=tab(t);o['navs']={i:v for i,v in o['navs'].items() if i<n}
    elif c==11:
     t,n=struct.unpack_from('<ii',d);o=tab(t);o['navs']={i-n:v for i,v in o['navs'].items() if i>=n}
    # 23 is the OS virtual desktop, NOT an Edge Workspace.
    # 48 is an undocumented Edge window GUID: preserved, not called a workspace.
    elif c==48:
     p=Pickle(d);w=p.integer();win(w)['edgeWindowGuid']=p.string()
   except (ValueError,IndexError,struct.error) as e: errors.append(f'Command {c}: {e}')
 except ValueError as e:errors.append(str(e))
 out=[];fallback=0
 for t in tabs.values():
  if not t['windowId'] or not t['navs']:continue
  nav=t['navs'].get(t['selectedNavigation'])
  if nav is None:
   keys=sorted(t['navs']);k=next((k for k in keys if k>=t['selectedNavigation']),keys[-1]);nav=t['navs'][k];fallback+=1
  t.pop('navs');t.update(nav);t['title']=t['title'] or t['url'] or '(Untitled tab)'
  out.append(t)
 out.sort(key=lambda t:(int(t['windowId']),t['index'],int(t['id'])))
 ws=[w for w in windows.values() if any(t['windowId']==w['id'] for t in out)]
 used={t['groupId'] for t in out if t['groupId']}
 for g in used:groups.setdefault(g,{'id':g,'name':'Unknown group','color':COLORS[0]})
 return {'id':file.name,'name':file.name,'kind':'session','source':f'Default/Sessions/{file.name}','modifiedAt':datetime.datetime.fromtimestamp(file.stat().st_mtime,datetime.timezone.utc).isoformat(),'tabs':out,'windows':ws,'groups':[groups[g] for g in used],'workspaces':[],'diagnostics':{'commandCounts':dict(counts),'parseErrors':errors,'navigationFallbacks':fallback},'notes':['Reconstructed saved session; not a live browser connection.','Edge Workspace names/membership were not recovered from this session. Use the window filter; OS virtual-desktop IDs are not Edge Workspaces.','Unknown Edge commands are skipped. Validate the recovered order and groups against Edge.']}

def historical_workspaces(snapshot=SNAP):
 names={};tabs={};dates=[]
 folder=snapshot/'Default'/'Workspaces'/'Logs'
 for file in sorted(folder.glob('*')):
  if not file.is_file():continue
  for line in file.read_text(encoding='utf-8',errors='replace').splitlines():
   # Edge's log prefix isn't valid JSON: {"logTime": "...", {actual JSON}}
   try:
    start=line.find('{',1);event=json.loads(line[start:-1]) if start>=0 else json.loads(line)
   except (ValueError,TypeError):continue
   e=event.get('extraInfo',{});stamp=event.get('timestamp')
   if not isinstance(e,dict):continue
   w=e.get('workspace')
   if isinstance(w,dict) and w.get('id') and w.get('name'):names[w['id']]={'id':w['id'],'name':w['name'],'reportedTabCount':w.get('tab_count'),'lastSeen':stamp}
   if e.get('id') and e.get('name') and 'tabCount' in e:names[e['id']]={'id':e['id'],'name':e['name'],'reportedTabCount':e['tabCount'],'lastSeen':stamp}
   wc=e.get('web_contents');wid=e.get('internal_id')
   if isinstance(wc,dict) and wid and wc.get('guid') and wc.get('navigation_stack'):
    # Diagnostic evidence only: log navigation ordering isn't treated as current state.
    navs=wc['navigation_stack'];nav=navs[0];url=nav.get('virtual_url','')
    tabs[(wid,wc['guid'])]={'id':wc['guid'],'windowId':wid,'workspaceId':wid,'index':e.get('index',0),'title':nav.get('title') or url,'url':url,'groupId':None,'pinned':bool(wc.get('pinned')),'lastSeen':stamp}
    if stamp:dates.append(stamp)
 if not names and not tabs:return None
 for wid,_ in tabs:names.setdefault(wid,{'id':wid,'name':f'Workspace {wid[:8]}'})
 return {'id':'historical-workspace-logs','name':'Historical workspace logs (NOT current)','kind':'historical','source':'Default/Workspaces/Logs','modifiedAt':max(dates) if dates else None,'tabs':sorted(tabs.values(),key=lambda t:(t['workspaceId'],t['index'])),'windows':[{'id':w['id'],'name':w['name'],'workspaceId':w['id']} for w in names.values()],'groups':[],'workspaces':list(names.values()),'diagnostics':{},'notes':['OLD, PARTIAL LOG EVIDENCE — not a current workspace export. Names can be listed even when no tabs survive in the logs.','Log tabs may have subsequently been closed or moved. Displayed URL is the first recorded navigation, not a verified current navigation.','No group membership is inferred from these logs. Unopened/cloud-only workspaces may be absent.']}

def main(snapshot=SNAP, publish=True):
 files=sorted((snapshot/'Default'/'Sessions').glob('Session_*'),reverse=True)
 from sync_export import decode_sync
 sync=decode_sync(snapshot/'Default'/'SyncLevelDB')
 datasets=[sync]+[parse_session(f) for f in files if f.stat().st_size>8]
 workspace_map={w['id']:w for w in sync['workspaces']}
 for ds in datasets[1:]:
  for w in ds['windows']:
   match=workspace_map.get(w.get('edgeWindowGuid'))
   if match:
    w['workspaceId']=match['id'];w['name']=match['name']
    ds['workspaces'].append(match)
  wm={w['id']:w.get('workspaceId') for w in ds['windows']}
  for t in ds['tabs']:t['workspaceId']=wm.get(t['windowId'])
  ds['notes'][1]='Workspace names are joined by exact Edge window GUID to a workspace GUID in the local sync data; unmatched windows remain unresolved.'
 h=historical_workspaces(snapshot)
 if h:datasets.append(h)
 manifest=[]
 for f in sorted(snapshot.rglob('*')):
  if f.is_file():manifest.append({'path':str(f.relative_to(snapshot)),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
 (snapshot.parent/'snapshot-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 result={'exportedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'profile':'Default','datasets':datasets}
 if publish:(ROOT/'public'/'data.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
 for d in datasets:print(f"{d['name']}: {len(d['tabs'])} tabs, {len(d['windows'])} windows, {len(d['groups'])} groups, {len(d['workspaces'])} named workspaces; errors={len(d['diagnostics'].get('parseErrors',[]))}")
 return result
if __name__=='__main__':main()
