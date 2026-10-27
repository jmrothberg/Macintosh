#!/usr/bin/env python3
"""Local HTTP frontend for the genuine Verilator Macintosh, using a FAT32 card FILE."""
import argparse
import fcntl
import hashlib
from collections import deque
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import queue
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit, parse_qs
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from GUI import InputQueue, InputSequencer
from mac_software import library

def boot_flags(card):
    """boot-required flag per 8.3 card name. Match by the disk's volume label
    first: the card filename is not the disk's identity (a boot action swaps
    8.3 names with BOOT.DSK). Fall back to the copy_disks.py hash name, or the
    Z-prefixed boot name, when the label is not in the library or maps to both
    flag values."""
    default,entries=library()
    by_name={}
    for e in entries:
        digest=hashlib.sha256(e['id'].encode()).hexdigest()[:8].upper().encode()
        flag=bool(e.get('boot'))
        # copy_disks.py marks a boot-only game with a leading Z. BOOT.DSK is matched by label.
        by_name[digest+b'DSK']=flag
        by_name[b'Z'+digest[:7]+b'DSK']=flag
    by_label={}
    for e in entries:
        flag=bool(e.get('boot'))
        # Duplicate labels with different flags are ambiguous: None keeps them
        # from deciding, so the hash name decides instead.
        if e['label'] in by_label and by_label[e['label']]!=flag:by_label[e['label']]=None
        else:by_label.setdefault(e['label'],flag)
    flags={}
    for name in card.files:
        flag=by_label.get(card.label(name))
        flags[name]=by_name.get(name,False) if flag is None else flag
    return flags

class Card:
    """Read-only export of existing fixed-size images; RTL owns all writes."""
    def __init__(self, path):
        self.path = Path(path)
        self.files = {}
        self.refresh()

    def refresh(self):
        with self.path.open('rb') as f:
            def block(lba):
                f.seek(lba*512); data=f.read(512)
                if len(data)!=512: raise ValueError('Card sector outside image')
                return data
            mbr=block(0)
            if mbr[510:512]!=b'\x55\xaa' or mbr[450] not in (11,12): raise ValueError('Expected MBR FAT32 card')
            partition=struct.unpack_from('<I',mbr,454)[0];b=block(partition)
            u16=lambda n:struct.unpack_from('<H',b,n)[0]
            u32=lambda n:struct.unpack_from('<I',b,n)[0]
            spc=b[13];fat=partition+u16(14);fat_size=u32(36);start=fat+b[16]*fat_size
            if u16(11)!=512 or spc not in (1,2,4,8,16,32,64,128):raise ValueError('Unsupported FAT32 geometry')
            max_cluster=(u32(32)-(start-partition))//spc+2
            def chain(c,limit):
                seen=set()
                while c<0x0ffffff8:
                    if c<2 or c>=max_cluster or c in seen or len(seen)>=limit:raise ValueError('Invalid FAT chain')
                    seen.add(c);yield c
                    data=block(fat+c//128);c=struct.unpack_from('<I',data,(c%128)*4)[0]&0xfffffff
            files={};done=False
            for cluster in chain(u32(44),128):
                for sector in range(spc):
                    data=block(start+(cluster-2)*spc+sector)
                    for off in range(0,512,32):
                        e=data[off:off+32]
                        if e[0]==0:done=True;break
                        if e[0]==229 or e[11]&0x18 or e[8:11]!=b'DSK' or struct.unpack_from('<I',e,28)[0]!=409600:continue
                        first=struct.unpack_from('<H',e,26)[0]+(struct.unpack_from('<H',e,20)[0]<<16)
                        sectors=[]
                        for c in chain(first,800):sectors.extend(start+(c-2)*spc+i for i in range(spc))
                        if len(sectors)<800 or len(sectors)>800+spc-1:raise ValueError('Incorrect disk extent')
                        if e[:11] in files:raise ValueError('Duplicate disk filename')
                        files[e[:11]]=sectors[:800]
                    if done:break
                if done:break
            self.files=files

    def read(self, name):
        sectors=self.files[name]
        with self.path.open('rb') as f:
            data=bytearray()
            for lba in sectors:
                f.seek(lba*512);data.extend(f.read(512))
        if len(data)!=409600:raise ValueError('Incomplete disk image')
        return bytes(data)

    def rename_boot(self, target):
        """Swap root 8.3 names so the chosen disk becomes BOOT.DSK. The RTL
        process must be stopped first: it owns the image while running."""
        boot=b'BOOT    DSK'
        if target==boot:return
        if len(target)!=11 or target[8:11]!=b'DSK':raise ValueError('Not a card disk name')
        with self.path.open('r+b') as f:
            def block(lba):
                f.seek(lba*512);data=f.read(512)
                if len(data)!=512:raise ValueError('Card sector outside image')
                return data
            mbr=block(0)
            if mbr[510:512]!=b'\x55\xaa' or mbr[450] not in (11,12):raise ValueError('Expected MBR FAT32 card')
            partition=struct.unpack_from('<I',mbr,454)[0];b=block(partition)
            u16=lambda n:struct.unpack_from('<H',b,n)[0]
            u32=lambda n:struct.unpack_from('<I',b,n)[0]
            spc=b[13];fat=partition+u16(14);fat_size=u32(36);start=fat+b[16]*fat_size
            if u16(11)!=512 or spc not in (1,2,4,8,16,32,64,128):raise ValueError('Unsupported FAT32 geometry')
            max_cluster=(u32(32)-(start-partition))//spc+2
            def chain(c,limit):
                seen=set()
                while c<0x0ffffff8:
                    if c<2 or c>=max_cluster or c in seen or len(seen)>=limit:raise ValueError('Invalid FAT chain')
                    seen.add(c);yield c
                    data=block(fat+c//128);c=struct.unpack_from('<I',data,(c%128)*4)[0]&0xfffffff
            spots={};done=False
            for cluster in chain(u32(44),128):
                for sector in range(spc):
                    lba=start+(cluster-2)*spc+sector;data=block(lba)
                    for off in range(0,512,32):
                        e=data[off:off+32]
                        if e[0]==0:done=True;break
                        if e[0]==229 or e[11]&0x18 or e[8:11]!=b'DSK':continue
                        if e[:11] in (boot,target):
                            if e[:11] in spots:raise ValueError('Duplicate disk filename')
                            spots[e[:11]]=(lba,off)
                    if done:break
                if done:break
            if boot not in spots or target not in spots:raise ValueError('Boot disk or selected disk missing from card')
            writes={}
            for lba,off in (spots[boot],spots[target]):
                if lba not in writes:writes[lba]=bytearray(block(lba))
            writes[spots[boot][0]][spots[boot][1]:spots[boot][1]+11]=target
            writes[spots[target][0]][spots[target][1]:spots[target][1]+11]=boot
            for lba,data in writes.items():
                f.seek(lba*512);f.write(data)

    def label(self,name):
        with self.path.open('rb') as source:
            source.seek(self.files[name][2]*512);data=source.read(512)
        size=data[36]
        return data[37:37+size].decode('mac_roman') if data[:2]==b'\xd2\xd7' and 0<size<=27 else name[:8].decode('ascii','replace').rstrip()

class Runtime:
    def __init__(self,card):
        self.card_lock=Path(str(card)+'.lock').open('a')
        try:fcntl.flock(self.card_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('This card image is already open in another RTL server')
        self.card=Card(card);self.inputs=InputQueue();self.jobs=queue.Queue(maxsize=8);self.flags=boot_flags(self.card)
        self.log_path=ROOT/'build'/ ('rtl-'+hashlib.sha256(str(Path(card).resolve()).encode()).hexdigest()[:12]+'.log')
        self.closed=False;self.lock=threading.Lock();self.drive_map={};self.pending={}
        self.status={'running':False,'disks':[],'inserted':[False,False],'busy':True,'error':None}
        image=Image.new('L',(512,342),0);buffer=io.BytesIO();image.save(buffer,format='PNG');self.frame=buffer.getvalue()
        self.thread=threading.Thread(target=self.worker,daemon=True);self.thread.start()

    def worker(self):
        try:
            log=self.log_path.open('w')
            def spawn():
                self.proc=subprocess.Popen([str(ROOT/'build/core-fat32/Vmac128_top'),str(self.card.path),'--writable'],cwd=ROOT/'build',stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True)
            spawn()
            def q(cmd):
                self.proc.stdin.write(cmd+'\n');self.proc.stdin.flush();line=self.proc.stdout.readline()
                if not line:raise RuntimeError(f'RTL process stopped; see {self.log_path}')
                return line.strip()
            with tempfile.TemporaryDirectory(prefix='mac-rtl-http-') as tmp:
                path=Path(tmp)/'frame.pgm';steps=InputSequencer(self.inputs).steps();remaining=0;names=[]
                while not self.closed:
                    try:
                        job=self.jobs.get_nowait()
                        with job['lock']:
                            if not job.get('cancelled'):
                                request=job['request']
                                if request['action']=='insert':
                                    result=q(f"INSERT {request['index']} {request['drive']}")
                                    if result=='OK':self.pending[request['drive']]=request['index']
                                elif request['action']=='boot':
                                    # Boot-protected games must be the startup disk: swap their 8.3
                                    # name with BOOT.DSK on the card, then restart the machine.
                                    target=names[request['index']] if request['index']<len(names) else None
                                    if target is None:result='ERROR invalid disk selection'
                                    else:
                                        try:self.proc.stdin.write('QUIT\n');self.proc.stdin.flush();self.proc.wait(timeout=5)
                                        except (BrokenPipeError,subprocess.TimeoutExpired):self.proc.terminate();self.proc.wait(timeout=5)
                                        try:self.card.rename_boot(target);result='OK'
                                        except ValueError as error:result='ERROR '+str(error)
                                        spawn();steps=InputSequencer(self.inputs).steps();remaining=0
                                        self.drive_map.clear();self.pending.clear()
                                        if result=='OK':self.card.refresh();self.flags=boot_flags(self.card)
                                else:result=q('RESCAN')
                                job['result']={'accepted':result=='OK','busy':result.startswith('BUSY'),'error':None if result=='OK' else result}
                                if result=='OK' and request['action']=='rescan':self.card.refresh();self.flags=boot_flags(self.card)
                            job['event'].set()
                    except queue.Empty:pass
                    if remaining==0:
                        step=next(steps)
                        if step is not None:
                            command,remaining=step;q(command)
                    count=min(remaining,250000) if remaining else 250000
                    q(f'RUN {count}');remaining=max(0,remaining-count)
                    raw=q('STATUS');parts=dict(x.split('=',1) for x in raw.split()[1:])
                    catalog=q('CATALOG').split();mask=int(catalog[3]);names=[bytes.fromhex(n) for n in catalog[4:]]
                    disks=[]
                    for drive in (0,1):
                        if not mask&(1<<drive):self.drive_map.pop(drive,None)
                        elif f'drive{drive}' in parts:
                            self.drive_map[drive]=int(parts[f'drive{drive}']);self.pending.pop(drive,None)
                        elif drive in self.pending:self.drive_map[drive]=self.pending.pop(drive)
                        elif drive==0 and drive not in self.drive_map and b'BOOT    DSK' in names:self.drive_map[0]=names.index(b'BOOT    DSK')
                    fault=int(parts['sd'])&4
                    if fault:self.pending.clear()
                    for index,name in enumerate(names):
                        disks.append({'index':index,'name':self.card.label(name),'filename':name.decode('ascii','replace'),'boot':self.flags.get(name,False),'drive':next((d for d,i in self.drive_map.items() if i==index),None)})
                    q('FRAME '+str(path));buffer=io.BytesIO()
                    with Image.open(path) as image:image.save(buffer,format='PNG')
                    with self.lock:
                        self.frame=buffer.getvalue()
                        self.status={'running':True,'disks':disks,'inserted':[bool(mask&1),bool(mask&2)],'busy':bool(self.pending),'error':'RTL storage operation failed' if fault else None,'detail':raw,'cursor':{'x':int(parts.get('cursor_x','0')),'y':int(parts.get('cursor_y','0'))},'core_menu':bool(int(parts.get('core_menu','0'))),'overflow':bool(int(catalog[2])),'storageBusy':bool(int(parts['sd'])&2),'inputBusy':bool(remaining or self.inputs.qsize())}
        except Exception as error:
            with self.lock:self.status.update(running=False,error=str(error),busy=False)
        finally:
            if hasattr(self,'proc'):
                try:self.proc.stdin.write('QUIT\n');self.proc.stdin.flush();self.proc.wait(timeout=3)
                except (BrokenPipeError,subprocess.TimeoutExpired):self.proc.terminate()

    def media(self,request):
        job={'request':request,'event':threading.Event(),'lock':threading.Lock()}
        try:self.jobs.put_nowait(job)
        except queue.Full:return {'accepted':False,'busy':True,'error':'Control queue full'}
        if not job['event'].wait(10):
            with job['lock']:
                if 'result' not in job:job['cancelled']=True;return {'accepted':False,'busy':True,'error':'RTL busy; retry'}
        return job['result']

class Handler(SimpleHTTPRequestHandler):
    def payload(self,data,kind='application/json',status=200):
        if kind=='application/json':data=json.dumps(data).encode()
        self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
    def valid_host(self):
        return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
    def do_GET(self):
        if not self.valid_host():self.send_error(403);return
        path=urlsplit(self.path)
        if path.path=='/rtl/server.json':
            self.payload({'application':'jmr-macintosh-rtl','card':str(self.server.runtime.card.path)})
        elif path.path=='/rtl/status':
            with self.server.runtime.lock:data=dict(self.server.runtime.status)
            self.payload(data)
        elif path.path=='/rtl/frame.png':
            with self.server.runtime.lock:data=self.server.runtime.frame
            self.payload(data,'image/png')
        elif path.path=='/rtl/download':
            try:
                index=int(parse_qs(path.query)['index'][0])
                with self.server.runtime.lock:
                    status=self.server.runtime.status
                    if status.get('storageBusy') or status.get('inputBusy') or status.get('busy'):
                        self.payload({'error':'Wait for input and storage operations to finish'},status=409);return
                    entry=next(d for d in status['disks'] if d['index']==index)
                self.payload(self.server.runtime.card.read(entry['filename'].encode('ascii')),'application/octet-stream')
            except (ValueError,KeyError,StopIteration):self.send_error(404)
        else:
            resolved=Path(self.translate_path(path.path)).resolve()
            if not resolved.is_relative_to((ROOT/'web-emulator').resolve()):self.send_error(403);return
            super().do_GET()
    def do_POST(self):
        expected=f'http://{self.headers.get("Host")}'
        if not self.valid_host() or self.headers.get('Origin')!=expected or self.headers.get('Content-Type')!='application/json':self.send_error(403);return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=2048:raise ValueError('Invalid request size')
            value=json.loads(self.rfile.read(size));runtime=self.server.runtime
            if self.path=='/rtl/input':
                if runtime.inputs.qsize()>256:raise ValueError('Input queue full')
                if value['type']=='mouse':
                    dx,dy,buttons=(value[k] for k in ('dx','dy','buttons'))
                    if not all(type(v)==int for v in (dx,dy,buttons)) or abs(dx)>1024 or abs(dy)>1024 or buttons not in (0,1):raise ValueError('Invalid mouse event')
                    runtime.inputs.put(('mouse',dx,dy,buttons))
                elif value['type']=='key':
                    code,down=value['code'],value['down']
                    if type(code)!=int or not 0<=code<=511 or down not in (0,1):raise ValueError('Invalid key event')
                    runtime.inputs.put(('key',code,down))
                else:raise ValueError('Invalid input type')
                self.payload({'accepted':True})
            elif self.path=='/rtl/media':
                if value['action']=='insert':
                    if type(value['index'])!=int or not 0<=value['index']<64 or value['drive'] not in (0,1):raise ValueError('Invalid disk selection')
                elif value['action']=='boot':
                    if type(value['index'])!=int or not 0<=value['index']<64:raise ValueError('Invalid disk selection')
                elif value['action']!='rescan':raise ValueError('Invalid media action')
                self.payload(runtime.media(value))
            else:self.send_error(404)
        except (KeyError,ValueError,TypeError) as error:self.payload({'accepted':False,'error':str(error)},status=400)
    def log_message(self,*args):pass

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--card',required=True,type=Path,help='Writable FAT32 simulation card image; never a device')
    parser.add_argument('--port',type=int,default=8089);parser.add_argument('--open',action='store_true')
    args=parser.parse_args();card=args.card.resolve()
    if not card.is_file() or card.is_symlink():parser.error('Use a regular card-image file')
    try:server=ThreadingHTTPServer(('127.0.0.1',args.port),partial(Handler,directory=str(ROOT/'web-emulator')))
    except OSError as error:
        if args.open:
            from urllib.request import urlopen
            try:
                with urlopen(f'http://127.0.0.1:{args.port}/rtl/server.json',timeout=2) as response:existing=json.load(response)
                if existing.get('application')=='jmr-macintosh-rtl' and existing.get('card')==str(card):
                    import webbrowser
                    webbrowser.open(f'http://127.0.0.1:{args.port}/rtl.html');return
            except (OSError,ValueError):pass
        parser.error(f'Cannot bind RTL port {args.port}: {error}; choose another --port')
    try:runtime=Runtime(card)
    except Exception:
        server.server_close();raise
    server.runtime=runtime
    print(f'Genuine RTL simulator: http://127.0.0.1:{args.port}/rtl.html',flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(f'http://127.0.0.1:{args.port}/rtl.html')
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:runtime.closed=True;server.server_close();runtime.thread.join(timeout=5)
if __name__=='__main__':main()
