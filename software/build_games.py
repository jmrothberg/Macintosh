#!/usr/bin/env python3
"""Build two known 400K MFS images from user-provided original media.

New project code. Format references: Inside Macintosh II, File Manager;
https://ciderpress2.com/formatdoc/MFS-notes.html
This is deliberately a constrained assembler, not a general filesystem editor.
Never writes the input disk. Checks allocation chains and retained fork bytes.
"""
from pathlib import Path
import struct,hashlib
ROOT=Path(__file__).resolve().parents[1]
def u16(b,o):return struct.unpack_from('>H',b,o)[0]
def u32(b,o):return struct.unpack_from('>I',b,o)[0]
def w16(b,o,v):struct.pack_into('>H',b,o,v)
def w32(b,o,v):struct.pack_into('>I',b,o,v)
class MFS:
 def __init__(self,b):
  self.b=bytearray(b); assert len(b)==409600 and b[1024:1026]==b'\xd2\xd7'
  self.n=u16(b,1042);self.bs=u32(b,1044);self.base=u16(b,1052)*512;self.ds=u16(b,1038)*512;self.dlen=u16(b,1040)*512
  self.fat=[]
  for i in range(self.n):
   p=1088+(i//2)*3;x=int.from_bytes(b[p:p+3],'big');self.fat.append((x>>12 if i%2==0 else x)&4095)
  self.entries=[]
  for sec in range(self.ds,self.ds+self.dlen,512):
   pos=sec
   while pos+51<=sec+512 and b[pos]&128:
    n=b[pos+50];end=pos+((51+n+1)//2)*2;assert end<=sec+512
    self.entries.append(bytearray(b[pos:end]));pos=end
  assert len(self.entries)==u16(b,1036),(len(self.entries),u16(b,1036))
 def name(self,e):return bytes(e[51:51+e[50]]).decode('mac_roman')
 def chain(self,start):
  out=[]
  while start>=2:
   assert start-2<self.n and start not in out
   out.append(start);start=self.fat[start-2]
  assert not out or start==1
  return out
 def fork(self,e,resource=False):
  o=32 if resource else 22;return b''.join(self.b[self.base+(i-2)*self.bs:self.base+(i-1)*self.bs] for i in self.chain(u16(e,o)))[:u32(e,o+2)]
 def remove(self,names):
  for e in self.entries[:]:
   if self.name(e) in names:
    for o in [22,32]:
     for i in self.chain(u16(e,o)):self.fat[i-2]=0
    self.entries.remove(e)
 def addbin(self,p):
  b=p.read_bytes();name=b[2:2+b[1]];dl=u32(b,83);rl=u32(b,87);rp=128+((dl+127)//128)*128
  assert len(b)>=rp+rl
  e=bytearray(((51+len(name)+1)//2)*2);e[0]=128;e[2:10]=b[65:73];e[50]=len(name);e[51:51+len(name)]=name
  w32(e,18,u32(self.b,1054));w32(self.b,1054,u32(self.b,1054)+1)
  for o,data in [(22,b[128:128+dl]),(32,b[rp:rp+rl])]:
   count=(len(data)+self.bs-1)//self.bs;free=[i+2 for i,x in enumerate(self.fat) if x==0][:count];assert len(free)==count
   for k,i in enumerate(free):
    self.fat[i-2]=free[k+1] if k+1<count else 1;off=self.base+(i-2)*self.bs;self.b[off:off+self.bs]=data[k*self.bs:(k+1)*self.bs].ljust(self.bs,b'\0')
   w16(e,o,free[0] if free else 0);w32(e,o+2,len(data));w32(e,o+6,count*self.bs)
  e[42:50]=b[91:99];self.entries.append(e)
 def finish(self,name):
  self.b[self.ds:self.ds+self.dlen]=bytes(self.dlen);pos=self.ds
  for e in self.entries:
   if pos//512!=(pos+len(e)-1)//512:pos=((pos//512)+1)*512
   assert pos+len(e)<=self.ds+self.dlen
   self.b[pos:pos+len(e)]=e;pos+=len(e)
  for i in range(0,self.n,2):
   p=1088+(i//2)*3;v=(self.fat[i]<<12)|(self.fat[i+1] if i+1<self.n else 0);self.b[p:p+3]=v.to_bytes(3,'big')
  w16(self.b,1036,len(self.entries));w16(self.b,1058,self.fat.count(0));self.b[1060:1088]=bytes([len(name)])+name.encode()+bytes(27-len(name))
  # Distinct creation dates prevent cloned volumes being confused by Finder.
  w32(self.b,1026,0x969102f1 + (1 if name == "Write & Paint" else 2))
  # Keep the backup master directory consistent with the primary copy.
  self.b[-1024:]=self.b[1024:2048]
  return bytes(self.b)

def main():
 import argparse,json,urllib.request
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--download',action='store_true',help='Fetch pinned game binaries from their author')
 ap.add_argument('--force',action='store_true',help='Replace generated library images; never original disk')
 args=ap.parse_args()
 manifest=json.loads((ROOT/'software/game-sources.json').read_text())
 for item in manifest['downloads']:
  p=ROOT/item['path']
  if not p.exists() and args.download:
   data=urllib.request.urlopen(item['url'],timeout=30).read()
   if hashlib.sha256(data).hexdigest()!=item['sha256']:raise ValueError('Downloaded hash mismatch: '+item['url'])
   p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  if not p.exists():raise SystemExit('Missing '+str(p)+'; run with --download')
  if hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Input hash mismatch: '+str(p))
 original=(ROOT/'disks/MacWrite-1.0-MacPaint-1.0.dsk').read_bytes()
 if hashlib.sha256(original).hexdigest()!=manifest['original_disk_sha256']:raise ValueError('Unexpected original disk; preserve it and use the documented original')
 (ROOT/'disks/library').mkdir(parents=True,exist_ok=True)
 for label,remove,bins,out in [('Write & Paint',['DeskTop'],['missile-23.bin'],'write-paint-missile.dsk'),('Missile & Orion',['DeskTop','MacPaint','MacWrite','Font Mover','Sample Memo'],['missile-23.bin','orion-1.82.bin'],'games-128k.dsk')]:
  v=MFS(original);v.remove(remove)
  for f in bins:v.addbin(ROOT/'downloads/games'/f)
  result=v.finish(label);check=MFS(result);orig=MFS(original)
  for e in orig.entries:
   n=orig.name(e)
   if n not in remove:
    new=next(x for x in check.entries if check.name(x)==n)
    assert check.fork(new)==orig.fork(e) and check.fork(new,True)==orig.fork(e,True)
  p=ROOT/'disks/library'/out
  if p.exists() and p.read_bytes()!=result and not args.force:raise FileExistsError(str(p)+' differs; preserve it or use --force')
  p.write_bytes(result)
  print(p, 'free',check.fat.count(0)*check.bs,'files',[check.name(e) for e in check.entries],hashlib.sha256(result).hexdigest())

if __name__=='__main__':main()
