#!/usr/bin/env python3
"""JMR Tkinter scanout/server pattern adapted to Macintosh RTL simulation."""
import argparse,queue,threading,subprocess,time,tempfile,os,signal
from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import Image
ROOT=Path(__file__).resolve().parent
class InputQueue:
    """Merge adjacent motion, but never move an event across a button/key edge."""
    def __init__(self):self.items=deque();self.lock=threading.Lock()
    def put(self,item):
        with self.lock:
            if item[0]=='mouse' and self.items and self.items[-1][0]=='mouse' and self.items[-1][3]==item[3] and (item[1] or item[2]) and (self.items[-1][1] or self.items[-1][2]):
                old=self.items.pop();item=('mouse',old[1]+item[1],old[2]+item[2],item[3])
            self.items.append(item)
    def get_nowait(self):
        with self.lock:
            if not self.items:raise queue.Empty
            return self.items.popleft()
    def qsize(self):
        with self.lock:return len(self.items)

class InputSequencer:
    def __init__(self,commands):self.commands=commands;self.button=0
    def steps(self):
        while True:
            try:cmd=self.commands.get_nowait()
            except queue.Empty:yield None;continue
            if cmd[0]=='mouse':
                _,dx,dy,b=cmd
                while dx or dy:
                    sx=max(-32,min(32,dx));sy=max(-32,min(32,dy))
                    yield (f'MOUSE {sx} {sy} {self.button}',20000*max(abs(sx),abs(sy)))
                    dx-=sx;dy-=sy
                if b!=self.button:
                    self.button=b;yield (f'MOUSE 0 0 {b}',3000000)
            elif cmd[0]=='key':yield (f'KEY {cmd[1]} {cmd[2]}',1000000)
            elif cmd[0]=='reset':self.button=0;yield ('RESET',0)

class Backend:
    FRAME_QUANTUM=250000
    def __init__(self,disk,attach_server=None):
        self.commands=InputQueue();self.frames=queue.Queue(maxsize=2);self.running=True;self.closed=False
        self.disk=disk;self.error=None;self.attach_server=attach_server
        self.thread=threading.Thread(target=self.worker,daemon=True);self.thread.start()
    def worker(self):
        try:
            if self.attach_server:
                # Linux-only frontend handoff; the old frontend must be stopped first.
                # These are the existing server's pipes, not guest memory or a replay.
                self.pid=self.attach_server
                self.writer=open(f'/proc/{self.pid}/fd/0','w',buffering=1)
                self.reader=open(f'/proc/{self.pid}/fd/1','r',buffering=1)
                self.writer.write('GUI_HANDOFF_SYNC\n');self.writer.flush()
                while True:
                    line=self.reader.readline()
                    if not line:raise RuntimeError('Existing RTL server disconnected')
                    if line.strip()=='ERROR unknown command':break
            else:
                self.proc=subprocess.Popen([str(ROOT/'build/core/Vmac128_top'),str(self.disk),'--writable'],cwd=ROOT/'build',stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=(ROOT/'build/gui-server.log').open('w'),text=True)
                self.pid=self.proc.pid;self.writer=self.proc.stdin;self.reader=self.proc.stdout
            def q(cmd):
                self.writer.write(cmd+'\n');self.writer.flush();line=self.reader.readline()
                if not line:raise RuntimeError('RTL server exited; see build/gui-server.log')
                return line.strip()
            with tempfile.TemporaryDirectory(prefix='mac-frame-') as tmp:
                frame=Path(tmp)/'frame.pgm';steps=InputSequencer(self.commands).steps();remaining=0
                while not self.closed:
                    if remaining==0:
                        step=next(steps)
                        if step is not None:
                            command,remaining=step;q(command)
                    # Always publish a frame between bounded slices, including while
                    # draining input. A moving mouse cannot starve raster refresh.
                    if remaining:
                        count=min(remaining,self.FRAME_QUANTUM);q(f'RUN {count}');remaining-=count
                    elif self.running:q(f'RUN {self.FRAME_QUANTUM}')
                    else:time.sleep(.05)
                    status=q('STATUS')+f' input_queue={self.commands.qsize()}'
                    (ROOT/'build/gui-status.txt').write_text(status+'\n');q(f'FRAME {frame}');im=Image.open(frame).copy()
                    try:self.frames.put_nowait((im,status))
                    except queue.Full:
                        try:self.frames.get_nowait()
                        except queue.Empty:pass
                        try:self.frames.put_nowait((im,status))
                        except queue.Full:pass
            q('QUIT')
        except Exception as e:
            if not self.closed:self.error=str(e)
    def close(self):
        self.closed=True
        if hasattr(self,'pid'):
            try:os.kill(self.pid,signal.SIGTERM)
            except ProcessLookupError:pass
class ScanoutScreen:
    """Adapted from reference/jmr-simulation/gui_jmr.py:ScanoutScreen."""
    def __init__(self,parent):
        self.canvas=tk.Canvas(parent,width=1024,height=684,bg='black',highlightthickness=0,takefocus=1)
        self.canvas.pack(padx=8,pady=8);self.item=self.canvas.create_image(0,0,anchor='nw');self.photo=None
    def update(self,image):
        im=image.resize((1024,684),Image.Resampling.NEAREST).convert("RGB"); self.photo=tk.PhotoImage(data=b"P6\n1024 684\n255\n"+im.tobytes());self.canvas.itemconfigure(self.item,image=self.photo)
class App:
    def __init__(self,disk,attach_server=None):
        self.root=tk.Tk();self.root.title('Macintosh 128K — RTL simulation');self.backend=Backend(disk,attach_server)
        bar=ttk.Frame(self.root);bar.pack(fill='x');self.pause=ttk.Button(bar,text='Pause',command=self.toggle);self.pause.pack(side='left',padx=8,pady=6)
        ttk.Button(bar,text='Cold reset',command=lambda:self.backend.commands.put(('reset',))).pack(side='left')
        ttk.Label(bar,text='128K RAM · original ROM · SD SPI + 8K track cache · writable working disk').pack(side='left',padx=16)
        self.screen=ScanoutScreen(self.root);self.status=tk.StringVar(value='Starting original ROM; RTL simulation runs slower than real hardware.');ttk.Label(self.root,textvariable=self.status).pack(fill='x',padx=8)
        self.input_help=tk.StringVar(value='Click the display to activate Mac mouse control. Escape releases it. The first click only activates; then click tools or draw.')
        ttk.Label(self.root,textvariable=self.input_help).pack(padx=8,pady=6)
        self.captured=False;self.last=None;self.buttons=0;self.dx=0;self.dy=0;self.held=set()
        c=self.screen.canvas;c.bind('<Motion>',self.motion);c.bind('<Leave>',self.leave)
        c.bind('<ButtonPress-1>',lambda e:self.button(e,1));c.bind('<ButtonRelease-1>',lambda e:self.button(e,0))
        c.bind('<KeyPress>',lambda e:self.key(e,1));c.bind('<KeyRelease>',lambda e:self.key(e,0));c.bind('<FocusOut>',self.leave)
        self.root.protocol('WM_DELETE_WINDOW',self.close);self.root.after(50,self.poll)
    def capture_mouse(self,e):
        self.captured=True;self.last=(e.x,e.y)
        self.screen.canvas.focus_set();self.screen.canvas.config(cursor='none')
        self.input_help.set('Mac mouse active — move inside the display. Escape or leaving the display releases it. Input is slower than real time.')
    def motion(self,e):
        if not self.captured:return
        if self.last:
            self.dx+=(e.x-self.last[0])/2;self.dy+=(e.y-self.last[1])/2
        self.last=(e.x,e.y)
    def flush_mouse(self):
        dx,dy=int(self.dx),int(self.dy)
        if dx or dy:self.backend.commands.put(('mouse',dx,dy,self.buttons));self.dx-=dx;self.dy-=dy
    def button(self,e,b):
        if not self.captured:
            if b:self.capture_mouse(e)
            return
        self.flush_mouse()
        if b!=self.buttons:self.buttons=b;self.backend.commands.put(('mouse',0,0,b))
    def leave(self,e=None):
        self.flush_mouse();self.captured=False;self.last=None;self.screen.canvas.config(cursor='')
        self.input_help.set('Mouse released — click the display to activate again. Escape releases it.')
        if self.buttons:self.buttons=0;self.backend.commands.put(('mouse',0,0,0))
        for code in self.held:self.backend.commands.put(('key',code,0))
        self.held.clear()
    def key(self,e,down):
        if e.keysym=='Escape':
            if down:self.leave()
            return 'break'
        keys={'Return':0x5a,'Escape':0x76,'BackSpace':0x66,'Tab':0x0d,'space':0x29,'Shift_L':0x12,'Shift_R':0x59,'Control_L':0x14,'Alt_L':0x11,'Super_L':0x11f}
        keys.update(dict(zip('0123456789',[0x45,0x16,0x1e,0x26,0x25,0x2e,0x36,0x3d,0x3e,0x46])))
        keys.update({'minus':0x4e,'equal':0x55,'bracketleft':0x54,'bracketright':0x5b,'backslash':0x5d,'semicolon':0x4c,'apostrophe':0x52,'comma':0x41,'period':0x49,'slash':0x4a,'grave':0x0e})
        letters=dict(zip('abcdefghijklmnopqrstuvwxyz',[0x1c,0x32,0x21,0x23,0x24,0x2b,0x34,0x33,0x43,0x3b,0x42,0x4b,0x3a,0x31,0x44,0x4d,0x15,0x2d,0x1b,0x2c,0x3c,0x2a,0x1d,0x22,0x35,0x1a]));keys.update(letters)
        code=keys.get(e.keysym.lower(),keys.get(e.keysym))
        if code is not None:
            if down and code in self.held:return
            if down:self.held.add(code)
            else:self.held.discard(code)
            self.backend.commands.put(('key',code,down))
    def toggle(self):self.backend.running=not self.backend.running;self.pause.config(text='Pause' if self.backend.running else 'Run')
    def poll(self):
        self.flush_mouse()
        try:
            while True:
                im,status=self.backend.frames.get_nowait();self.screen.update(im);self.status.set(status)
        except queue.Empty:pass
        if self.backend.error:self.status.set(self.backend.error)
        self.root.after(100,self.poll)
    def close(self):self.backend.close();self.root.destroy()
    def run(self):self.root.mainloop()
def prepare_working_disk(source,macpaint=False,working_dir=None):
    """Use the shared disk in place. MacPaint startup is a separate file beside it."""
    source=Path(source).resolve()
    # Same folder as the disk. disks/ stays flat; there is no working subdirectory.
    folder=Path(working_dir) if working_dir is not None else source.parent
    working=folder/((source.stem+'-macpaint' if macpaint else source.stem)+'.dsk')
    if working.resolve()==source:
        return source
    if working.exists():
        if working.stat().st_size!=409600:
            raise ValueError(f'Working disk must be 409600 bytes: {working}')
        return working
    image=bytearray(source.read_bytes())
    if len(image)!=409600:raise ValueError('Expected a raw 400KiB disk image')
    if macpaint:
        if image[:2]!=b'LK':raise ValueError('Boot block signature missing')
        # Standard boot-block bbHelloName; System and Finder are unchanged.
        image[90:106]=b'\x08MacPaint'+bytes(7)
    folder.mkdir(parents=True,exist_ok=True)
    # Exclusive creation prevents replacing a working disk created concurrently.
    with working.open('xb') as out:out.write(image)
    return working

def main():
    from mac_software import disk_path, installed_disks
    p=argparse.ArgumentParser()
    selection=p.add_mutually_exclusive_group()
    selection.add_argument('--disk',type=Path,help='Override the shared default with your own disk image')
    selection.add_argument('--software',help='Installed software disk ID (see --list-software)')
    p.add_argument('--list-software',action='store_true')
    p.add_argument('--tk',action='store_true',help='Use the diagnostic single-disk Tk frontend')
    p.add_argument('--card',type=Path,help='Use an existing writable FAT32 simulation card file')
    p.add_argument('--port',type=int,default=8089,help='Local RTL browser port')
    p.add_argument('--attach-server',type=int,help=argparse.SUPPRESS)
    p.add_argument('--macpaint',action='store_true',help='Use a separate working disk with MacPaint as the startup application')
    args=p.parse_args()
    if args.list_software:
        for entry in installed_disks():print(entry['id']+' — '+entry['label'])
        return
    if args.card and (args.tk or args.attach_server or args.disk or args.software or args.macpaint):
        p.error('--card selects an existing RTL card; do not combine it with disk/startup or Tk options')
    if args.card:
        card=args.card.resolve()
        if not card.is_file():p.error('The specified card image does not exist')
    else:
        try:working=prepare_working_disk(args.disk or disk_path(args.software),args.macpaint)
        except (OSError,ValueError) as error:p.error(str(error))
        if args.tk or args.attach_server:
            App(working,args.attach_server).run()
            return
        # The default circuit GUI shares the browser interface, but its pixels
        # and input come from Verilator. Preserve this card after first launch.
        from scripts.make_sim_card import make_card
        card=working.with_suffix('.card.img')
        if not card.exists():
            images=[disk_path(e['id']) for e in installed_disks() if disk_path(e['id']).resolve() != (args.disk or disk_path(args.software)).resolve()]
            make_card(working,card,images,personalize=True)
    executable=ROOT/'build/core-fat32/Vmac128_top'
    sources=[ROOT/'build.py',ROOT/'sim/main.cpp',ROOT/'sim/sd_card.h',*ROOT.glob('rtl/*.sv'),*ROOT.glob('rtl/*.v'),*ROOT.glob('rtl/board/*.sv'),*ROOT.glob('rtl/board/*.vh')]
    if not executable.exists() or any(p.stat().st_mtime>executable.stat().st_mtime for p in sources):subprocess.run([os.sys.executable,str(ROOT/'build.py'),'--fat32'],cwd=ROOT,check=True)
    os.execv(os.sys.executable,[os.sys.executable,str(ROOT/'scripts/serve_rtl.py'),'--card',str(card),'--port',str(args.port),'--open'])

if __name__=='__main__':main()
