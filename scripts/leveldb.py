"""Small read-only LevelDB table/log reader for the copied Edge sync store.
No database library opens, locks, compacts, or writes to the database.
"""
import pathlib,struct,collections

def varint(b,p):
 v=0;s=0
 while p<len(b) and s<70:
  x=b[p];p+=1;v|=(x&127)<<s
  if x<128:return v,p
  s+=7
 raise ValueError('invalid varint')
def snappy(b):
 expected,p=varint(b,0);out=bytearray()
 while p<len(b):
  tag=b[p];p+=1;t=tag&3
  if t==0:
   n=tag>>2
   if n<60:n+=1
   else:
    k=n-59;n=int.from_bytes(b[p:p+k],'little')+1;p+=k
   out.extend(b[p:p+n]);p+=n
  else:
   if t==1:n=4+((tag>>2)&7);off=((tag&224)<<3)|b[p];p+=1
   elif t==2:n=1+(tag>>2);off=int.from_bytes(b[p:p+2],'little');p+=2
   else:n=1+(tag>>2);off=int.from_bytes(b[p:p+4],'little');p+=4
   if off<=0 or off>len(out):raise ValueError('invalid snappy copy')
   for _ in range(n):out.append(out[-off])
 if len(out)!=expected:raise ValueError('snappy length mismatch')
 return bytes(out)
def block(b,off,n):
 raw=b[off:off+n];typ=b[off+n]
 if typ==1:return snappy(raw)
 if typ==0:return raw
 raise ValueError(f'Unsupported block compression {typ}')
def entries(b):
 if len(b)<4:return
 n=struct.unpack_from('<I',b,len(b)-4)[0];end=len(b)-4-4*n;p=0;key=b''
 while p<end:
  shared,p=varint(b,p);non,p=varint(b,p);size,p=varint(b,p)
  key=key[:shared]+b[p:p+non];p+=non;val=b[p:p+size];p+=size
  if p>end:raise ValueError('bad block entry')
  yield key,val

def log_entries(b):
 p=0;parts=bytearray()
 while p+7<=len(b):
  remain=32768-p%32768
  if remain<7:p+=remain;continue
  n=int.from_bytes(b[p+4:p+6],'little');typ=b[p+6];p+=7
  if typ==0 and n==0:p+=remain-7;continue
  if n>remain-7 or p+n>len(b):raise ValueError('Truncated LevelDB log record')
  chunk=b[p:p+n];p+=n
  if typ in (1,2):parts=bytearray(chunk)
  elif typ in (3,4):parts.extend(chunk)
  else:raise ValueError('Invalid LevelDB log record')
  if typ in (1,4):yield bytes(parts);parts=bytearray()
 if parts:raise ValueError('Incomplete LevelDB log record')

def live_layout(folder):
 folder=pathlib.Path(folder);name=(folder/'CURRENT').read_text().strip()
 if pathlib.Path(name).name!=name or not name.startswith('MANIFEST-'):raise ValueError('Invalid manifest reference')
 active=set();log=prev=0
 def skip(data,q):
  n,q=varint(data,q)
  if q+n>len(data):raise ValueError('Truncated manifest field')
  return q+n
 for data in log_entries((folder/name).read_bytes()):
  q=0
  while q<len(data):
   tag,q=varint(data,q)
   if tag==1:q=skip(data,q)
   elif tag in (2,3,4,9):
    v,q=varint(data,q)
    if tag==2:log=v
    if tag==9:prev=v
   elif tag==5:_,q=varint(data,q);q=skip(data,q)
   elif tag==6:_,q=varint(data,q);num,q=varint(data,q);active.discard(num)
   elif tag==7:
    _,q=varint(data,q);num,q=varint(data,q);_,q=varint(data,q);q=skip(data,q);q=skip(data,q);active.add(num)
   else:raise ValueError(f'Unsupported manifest tag {tag}')
 present={int(f.stem) for f in folder.iterdir() if f.suffix in ('.ldb','.sst')}
 if not active<=present:raise ValueError('Snapshot is missing live LevelDB tables')
 return active,log,prev

def records(folder):
 latest={};active,log,prev=live_layout(folder)
 def put(key,val,seq,typ):
  if key not in latest or seq>=latest[key][0]:latest[key]=(seq,val if typ==1 else None)
 for f in sorted(pathlib.Path(folder).glob('*')):
  if f.suffix in ('.ldb','.sst'):
   if int(f.stem) not in active:continue
   b=f.read_bytes()
   if b[-8:]!=bytes.fromhex('57fb808b247547db'):raise ValueError('bad table magic')
   p=len(b)-48;_,p=varint(b,p);_,p=varint(b,p);off,p=varint(b,p);size,p=varint(b,p)
   for _,handle in entries(block(b,off,size)):
    off,q=varint(handle,0);size,q=varint(handle,q)
    for key,val in entries(block(b,off,size)):
     seqtype=int.from_bytes(key[-8:],'little');put(key[:-8],val,seqtype>>8,seqtype&255)
  elif f.suffix=='.log':
   if int(f.stem)<log and int(f.stem)!=prev:continue
   for data in log_entries(f.read_bytes()):
    if len(data)<12:raise ValueError('Truncated write batch')
    seq,count=struct.unpack_from('<QI',data);q=12
    for i in range(count):
     t=data[q];q+=1;nk,q=varint(data,q);key=data[q:q+nk];q+=nk;v=None
     if t==1:nv,q=varint(data,q);v=data[q:q+nv];q+=nv
     elif t!=0:raise ValueError('Invalid write batch entry')
     if q>len(data):raise ValueError('Truncated write batch entry')
     put(key,v,seq+i,t)
    if q!=len(data):raise ValueError('Write batch size mismatch')
 return {k:v for k,(_,v) in latest.items() if v is not None}

def proto(b):
 out=[];p=0
 while p<len(b):
  tag,p=varint(b,p);field=tag>>3;wire=tag&7
  if not field:raise ValueError('zero field')
  if wire==0:v,p=varint(b,p)
  elif wire in (1,5):n=8 if wire==1 else 4;v=b[p:p+n];p+=n
  elif wire==2:n,p=varint(b,p);v=b[p:p+n];p+=n
  else:raise ValueError('unsupported protobuf wire')
  if p>len(b):raise ValueError('truncated protobuf')
  out.append((field,wire,v))
 return out
