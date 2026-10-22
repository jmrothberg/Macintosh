#!/usr/bin/env python3
"""JMR Tkinter scanout/server pattern adapted to Macintosh RTL simulation."""
import argparse,queue,threading,subprocess,time,tempfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import Image
ROOT=Path(__file__).resolve().parent
class Backend:
    def __init__(self,disk):
        self.commands=queue.Queue();self.frames=queue.Queue(maxsize=2);self.running=True;self.closed=False
        self.disk=disk;self.error=None
        self.thread=threading.Thread(target=self.worker,daemon=True);self.thread.start()
    def worker(self):
        try:
            self.proc=subprocess.Popen([str(ROOT/'build/core/Vmac128_top'),str(self.disk),'--writable'],cwd=ROOT/'build',stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=(ROOT/'build/gui-server.log').open('w'),text=True)
            def q(cmd):
                self.proc.stdin.write(cmd+'\n');self.proc.stdin.flush();s=self.proc.stdout.readline()
                if not s:raise RuntimeError('RTL server exited; see build/gui-server.log')
                return s.strip()
            with tempfile.TemporaryDirectory(prefix='mac-frame-') as tmp:
                frame=Path(tmp)/'frame.pgm';button=0
                while not self.closed:
                    try:
                        while True:
                            cmd=self.commands.get_nowait()
                            if cmd[0]=='mouse':
                                _,dx,dy,b=cmd
                                # Movement is delivered as decoded PS/2 packets, never RAM patches.
                                while dx or dy:
                                    sx=max(-32,min(32,dx));sy=max(-32,min(32,dy));q(f'MOUSE {sx} {sy} {button}');q('RUN 600000');dx-=sx;dy-=sy
                                if b!=button:
                                    button=b;q(f'MOUSE 0 0 {button}');q('RUN 3000000')
                            elif cmd[0]=='key':q(f'KEY {cmd[1]} {cmd[2]}');q('RUN 1000000')
                            elif cmd[0]=='reset':q('RESET')
                    except queue.Empty:pass
                    if self.running:q('RUN 500000')
                    else:time.sleep(.05)
                    status=q('STATUS');(ROOT/'build/gui-status.txt').write_text(status+'\n');q(f'FRAME {frame}');im=Image.open(frame).copy()
                    try:self.frames.put_nowait((im,status))
                    except queue.Full:
                        try:self.frames.get_nowait()
                        except queue.Empty:pass
                        try:self.frames.put_nowait((im,status))
                        except queue.Full:pass
            q('QUIT');self.proc.wait(timeout=5)
        except Exception as e:self.error=str(e)
    def close(self):
        self.closed=True
        if hasattr(self,'proc'):self.proc.terminate()
class ScanoutScreen:
    """Adapted from reference/jmr-simulation/gui_jmr.py:ScanoutScreen."""
    def __init__(self,parent):
        self.canvas=tk.Canvas(parent,width=1024,height=684,bg='black',highlightthickness=0,takefocus=1)
        self.canvas.pack(padx=8,pady=8);self.item=self.canvas.create_image(0,0,anchor='nw');self.photo=None
    def update(self,image):
        im=image.resize((1024,684),Image.Resampling.NEAREST).convert("RGB"); self.photo=tk.PhotoImage(data=b"P6\n1024 684\n255\n"+im.tobytes());self.canvas.itemconfigure(self.item,image=self.photo)
class App:
    def __init__(self,disk):
        self.root=tk.Tk();self.root.title('Macintosh 128K — RTL simulation');self.backend=Backend(disk)
        bar=ttk.Frame(self.root);bar.pack(fill='x');self.pause=ttk.Button(bar,text='Pause',command=self.toggle);self.pause.pack(side='left',padx=8,pady=6)
        ttk.Button(bar,text='Cold reset',command=lambda:self.backend.commands.put(('reset',))).pack(side='left')
        ttk.Label(bar,text='128K RAM · original ROM · SD SPI + 8K track cache · writable working disk').pack(side='left',padx=16)
        self.screen=ScanoutScreen(self.root);self.status=tk.StringVar(value='Starting original ROM; RTL simulation runs slower than real hardware.');ttk.Label(self.root,textvariable=self.status).pack(fill='x',padx=8)
        ttk.Label(self.root,text='Click the Mac display to focus. Mouse movement and left button control the Mac. Initial boot takes several minutes.').pack(padx=8,pady=6)
        self.last=None;self.buttons=0;self.dx=0;self.dy=0;self.held=set()
        c=self.screen.canvas;c.bind('<Motion>',self.motion);c.bind('<Enter>',lambda e:setattr(self,'last',(e.x,e.y)));c.bind('<Leave>',self.leave)
        c.bind('<ButtonPress-1>',lambda e:self.button(e,1));c.bind('<ButtonRelease-1>',lambda e:self.button(e,0))
        c.bind('<KeyPress>',lambda e:self.key(e,1));c.bind('<KeyRelease>',lambda e:self.key(e,0));c.bind('<FocusOut>',self.leave)
        self.root.protocol('WM_DELETE_WINDOW',self.close);self.root.after(50,self.poll)
    def motion(self,e):
        if self.last:self.dx+=(e.x-self.last[0])/2;self.dy+=(e.y-self.last[1])/2
        self.last=(e.x,e.y)
    def flush_mouse(self):
        dx,dy=int(self.dx),int(self.dy)
        if dx or dy:self.backend.commands.put(('mouse',dx,dy,self.buttons));self.dx-=dx;self.dy-=dy
    def button(self,e,b):
        self.screen.canvas.focus_set();self.flush_mouse();self.buttons=b;self.backend.commands.put(('mouse',0,0,b))
    def leave(self,e):
        self.last=None
        if self.buttons:self.buttons=0;self.backend.commands.put(('mouse',0,0,0))
        if getattr(e,'type',None)==tk.EventType.FocusOut:
            for code in self.held:self.backend.commands.put(('key',code,0))
            self.held.clear()
    def key(self,e,down):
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
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--disk',type=Path,default=ROOT/'disks/MacWrite-1.0-MacPaint-1.0.dsk');p.add_argument('--macpaint',action='store_true',help='Create/use a separate working disk with MacPaint as the startup application');args=p.parse_args()
    source=args.disk.resolve()
    working=ROOT/'disks/working'/((source.stem+'-macpaint' if args.macpaint else source.stem)+'.dsk')
    working.parent.mkdir(parents=True,exist_ok=True)
    if not working.exists():
        image=bytearray(source.read_bytes())
        if len(image)!=409600:raise SystemExit('Expected a raw 400KiB disk image')
        if args.macpaint:
            if image[:2]!=b'LK':raise SystemExit('Boot block signature missing')
            # Standard boot-block bbHelloName; System and Finder are unchanged.
            image[90:106]=b'\x08MacPaint'+bytes(7)
        working.write_bytes(image)
    App(working).run()
