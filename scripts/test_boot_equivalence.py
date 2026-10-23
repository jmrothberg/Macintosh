from pathlib import Path
import subprocess,json
r=Path(__file__).resolve().parents[1];d=r/'build/boot-equivalence';d.mkdir(exist_ok=True)
b=bytearray((r/'disks/MacWrite-1.0-MacPaint-1.0.dsk').read_bytes());b[90:106]=b'\x08MacPaint'+bytes(7);(d/'test.dsk').write_bytes(b)
p=subprocess.Popen([str(r/'build/core/Vmac128_top'),str(d/'test.dsk'),'--writable'],cwd=r/'build',stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=(d/'stderr.log').open('w'),text=True)
expected=[(5000000,'STATUS cycles=5001024 frames=10 addr=40025a halted_n=1 track=0 ready=1 sd=9 reads=12 writes=0 fills=1 motor=0'),(50000000,'STATUS cycles=55001024 frames=102 addr=400274 halted_n=1 track=0 ready=1 sd=9 reads=12 writes=0 fills=1 motor=0'),(50000000,'STATUS cycles=105001024 frames=194 addr=40141a halted_n=1 track=0 ready=1 sd=9 reads=32 writes=0 fills=2 motor=1')]
def q(c):p.stdin.write(c+'\n');p.stdin.flush();return p.stdout.readline().strip()
results=[]
try:
 for n,want in expected:
  assert q('RUN '+str(n))=='OK';got=q('STATUS');print(got,flush=True);assert got.replace(' core_menu=0','')==want,(got,want);results.append(got)
 q('FRAME '+str(d/'screen.pgm'))
 (d/'results.json').write_text(json.dumps({'passed':True,'comparison':'Exact status trace before and after BRAM-friendly memory refactor at 5M,55M,105M cycles','status':results},indent=2)+'\n')
 print('PASS memory refactor: identical ROM/RAM startup and initial disk boot trace through 105 million cycles',flush=True)
finally:q('QUIT');p.wait()
