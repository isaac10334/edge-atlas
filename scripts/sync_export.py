"""Decode current LevelDB records, including Edge Workspace V2 relationships.
Only dt (data) records are exported; md records contain sync bookkeeping.
"""
from leveldb import records,proto
import base64,collections,datetime
COLORS=['#8b949e','#5695ff','#f27782','#f4c668','#69c694','#e694ce','#bc98f4','#67cbd4','#ed9d63']
def fields(b):return {f:v for f,w,v in proto(b)}
def text(v):return v.decode('utf-8',errors='replace') if isinstance(v,bytes) else ''
def position(v):return base64.b64encode(v).decode() if isinstance(v,bytes) else ''
def decode_sync(folder):
 r=records(folder);workspaces={};groups={};tabs=[];errors=[];counts=collections.Counter()
 for k,v in r.items():
  namespace='workspace' if k.startswith(b'edge_workspace-dt-') else 'group' if k.startswith(b'saved_tab_group-dt-') else None
  if not namespace:continue
  try:
   wrapper=fields(v);o=fields(wrapper[2]);guid=text(o[1]);counts[namespace]+=1
   if 4 in o:
    m=fields(o[4])
    if namespace=='workspace':
     color=m.get(2,0)&0xffffff
     workspaces[guid]={'id':guid,'name':text(m.get(1,b'')) or 'Untitled workspace','color':f'#{color:06x}'}
    else:
     color=m.get(3,0)
     groups[guid]={'id':guid,'name':text(m.get(2,b'')) or 'Untitled group','color':COLORS[color] if 0<=color<len(COLORS) else COLORS[0],'workspaceId':text(m.get(1002,b'')) or None,'positionToken':position(m.get(1003,b'')),'savedPosition':m.get(4)}
   elif 5 in o:
    m=fields(o[5]);parent=text(m[1]);url=text(m.get(3,b''));title=text(m.get(4,b''))
    tabs.append({'id':guid,'syncType':namespace,'workspaceId':parent if namespace=='workspace' else None,'groupId':parent if namespace=='group' else None,'index':m.get(2,0) if isinstance(m.get(2),int) else 0,'positionToken':position(m.get(2,b'')) if namespace=='workspace' else '', 'url':url,'title':title or url or '(Untitled tab)','pinned':False,'pinnedKnown':False})
  except (ValueError,KeyError,TypeError) as e:errors.append(f'{k.decode(errors="replace")}: {e}')
 unknown='saved-groups-no-workspace'
 for t in tabs:
  if t['groupId']:
   g=groups.get(t['groupId'])
   if g:t['workspaceId']=g['workspaceId']
  if not t['workspaceId']:t['workspaceId']=unknown
  if t['workspaceId'] not in workspaces:
   wid=t['workspaceId'];workspaces[wid]={'id':wid,'name':'Saved groups — workspace unknown' if wid==unknown else f'Unresolved workspace {wid[:8]}','unresolved':True}
  t['windowId']=t['workspaceId']
 # Retain empty saved groups as selectable entries, including old standalone groups.
 for g in groups.values():
  if not g['workspaceId']:g['workspaceId']=unknown
  if g['workspaceId'] not in workspaces:workspaces[g['workspaceId']]={'id':g['workspaceId'],'name':'Saved groups — workspace unknown','unresolved':True}
 tabs.sort(key=lambda t:(t['workspaceId'],t['groupId'] or '',t['index'],t['positionToken'],t['id']))
 for t in tabs:
  if t['groupId'] not in groups and t['groupId']:
   groups[t['groupId']]={'id':t['groupId'],'name':'Unresolved group','workspaceId':t['workspaceId'],'color':COLORS[0]}
 return {'id':'workspace-sync','name':'All saved workspaces & groups (local sync snapshot)','kind':'sync','source':'Default/SyncLevelDB','modifiedAt':None,'tabs':tabs,'workspaces':list(workspaces.values()),'windows':[],'groups':list(groups.values()),'diagnostics':{'parseErrors':errors,'recordCounts':dict(counts),'sourceRecordCount':len(r)},'notes':['Local saved state, not proof that every tab is currently open or that cloud sync was up to date. Standalone/older saved groups are included and may overlap workspace tabs by URL.','Workspace and group membership come from explicit stored parent IDs. Unresolved membership is kept separate.','Within-group numeric tab order is preserved. Workspace-level ordering is best-effort; raw position tokens are retained in JSON. Pinned state is unavailable for sync records.','Session snapshots are separate views and are NOT added to this tab count. No external pages or favicons are fetched.']}
