from pathlib import Path
import pcbnew as p
R=Path(__file__).resolve().parents[1]; O=R/'review/populated-render';O.mkdir(exist_ok=True)
M=O/'models';M.mkdir(exist_ok=True)
metal=(.65,.67,.7);black=(.045,.045,.05);gold=(.8,.61,.2)
def box(x,y,z,dx,dy,dz,c):
 return 'Transform { translation %s children [ Shape { appearance Appearance { material Material { diffuseColor %s } } geometry Box { size %s } } ] }\n'%(' '.join(str(v/2.54) for v in [x,y,z]),' '.join(map(str,c)),' '.join(str(v/2.54) for v in [dx,dy,dz]))
def cyl(x,y,z,r,h,c,rot='1 0 0 1.5707963'):
 import math
 pts=[]
 for a in [-h/2,h/2]:
  for i in range(32):
   u=r*math.cos(i*math.pi/16);v=r*math.sin(i*math.pi/16)
   pts.append((x+u,y+(a if rot=='0 0 1 0' else v),z+(v if rot=='0 0 1 0' else a)))
 faces=[]
 for i in range(32):j=(i+1)%32;faces += [i,j,j+32,i+32,-1]
 faces+=list(range(31,-1,-1))+[-1]+list(range(32,64))+[-1]
 return 'Shape { appearance Appearance { material Material { diffuseColor %s } } geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ %s ] } coordIndex [ %s ] } }\n'%(' '.join(map(str,c)),', '.join(' '.join(str(t/2.54) for t in q) for q in pts),' '.join(map(str,faces)))
def save(n,s):(M/(n+'.wrl')).write_text('#VRML V2.0 utf8\n'+s)
# Simplified visual bodies; no changes to manufacturing geometry.
save('fuse',box(0,0,.55,4.5,3.2,1.1,(.35,.48,.2))+box(-1.8,0,.56,.9,3.2,1.12,metal)+box(1.8,0,.56,.9,3.2,1.12,metal))
for n,w,d,h,cy in [('usb-c',8.9,7.4,3.2,1.3),('micro-usb',7.5,5.2,2.8,-.6)]:
 s=box(0,cy,h-.12,w,d,.24,metal)+box(0,cy,.12,w,d,.24,metal)
 for x in [-w/2+.12,w/2-.12]:s+=box(x,cy,h/2,.24,d,h,metal)
 s+=box(0,cy+d/2-.3,h/2,w-.5,.5,h-.5,black)+box(0,cy-1,h/2,w-1.5,3,.5,black)
 save(n,s)
s=box(2,-3.1,3,6,12,6,black)+cyl(2,4,3,2.8,2,black, '0 0 1 0')+cyl(2,5.02,3,1.75,.04,(.008,.008,.01),'0 0 1 0');save('audio',s)
s=box(0,-1.5,1.35,22,6.5,2.7,black)+box(0,-2.5,3.95,22,4.5,.5,black)
for x in [-10.5,10.5]:s+=box(x,-1.5,2.1,1,6.5,4.2,black)
for i in range(38):s+=box(-9.25+i*.5,-1,2.8,.22,4,.12,gold)
save('m2-socket',s)
s=box(-4.31,-2.5,5.8,30.8,12,11.6,black)+box(-4.31,4.1,6,31,1,12,metal)+box(-4.31,6,6,18,3,9,metal)+box(-4.31,7.55,6,16,.1,7,black)
for row in range(3):
 for col in range(5):s+=cyl(-9+col*2.29,7.65,3.8+row*2.0,.45,.1,metal,'0 0 1 0')
for x in [-16.805,8.185]:s+=cyl(x,5.5,6,2.3,3,metal,'0 0 1 0')
import re
s=re.sub(r'translation ([^ ]+) ([^ ]+) ([^ ]+)',lambda m:'translation '+m[1]+' '+str(-float(m[2]))+' '+m[3],s)
save('vga',s)
save('power-switch',box(2.5,-1.65,2.5,12.7,6.6,5,metal)+box(2.5,-6.2,2.5,3,4,3,black))
save('trn1sm',box(0,0,4,11.3,11.9,8,black))
save('epson25',box(0,0,.65,7,5,1.3,metal))
save('qfn64',box(0,0,.5,9,9,1,black)+cyl(-3.3,3.3,1.01,.35,.02,(.6,.6,.6)))
save('cap0402',box(0,0,.25,1,.5,.5,(.5,.36,.2)))
save('screw',cyl(0,0,0,1,2,metal)+cyl(0,0,1.25,1.9,1,metal)+box(0,0,1.76,2.7,.3,.02,black))
def add(f,path,z=0):
 m=p.FP_3DMODEL();m.m_Filename=str(path);m.m_Offset.z=z;f.Add3DModel(m)
card=p.LoadBoard(str(R/'sources/chipfoundry-card.kicad_pcb'))
for f in card.GetFootprints():
 f.Models().clear()
 if f.GetReference()=='U1':add(f,M/'qfn64.wrl')
 elif f.GetReference().startswith('C'):add(f,M/'cap0402.wrl')
p.SaveBoard(str(O/'card.kicad_pcb'),card)
b=p.LoadBoard(str(R/'jmr_carrier_c3.kicad_pcb'))
for f in b.GetFootprints():
 for m in f.Models():m.m_Filename=m.m_Filename.replace('${KIPRJMOD}',str(R))
 n={'F1':'fuse','J1':'usb-c','J4':'micro-usb','J9':'audio','J3':'vga','U5':'m2-socket','U11':'trn1sm','Y1':'epson25','SW2':'power-switch'}.get(f.GetReference())
 if n:f.Models().clear();add(f,M/(n+'.wrl'))
 if f.GetReference()=='J7':
  ss=''
  for pad in f.Pads():
   v=pad.GetFPRelativePosition();x=p.ToMM(v.x);y=-p.ToMM(v.y)
   ss+=box(x,y,1.25,2.54,2.54,2.5,black)+box(x,y,4.25,.64,.64,6,gold)
  save('gpio',ss);add(f,M/'gpio.wrl')
p.SaveBoard(str(O/'carrier-empty.kicad_pcb'),b)
# Card notch origin aligned to the board's existing retention support.
f=p.FOOTPRINT(b);f.SetReference('RENDER_CARD');f.Reference().SetVisible(False);f.Value().SetVisible(False);f.SetPosition(p.VECTOR2I(p.FromMM(104.0097),p.FromMM(65.7725)));add(f,M/'card.wrl',3.4);add(f,M/'screw.wrl',3.8);b.Add(f)
p.SaveBoard(str(O/'carrier-populated.kicad_pcb'),b)
(O/'README.md').write_text('Render-only copies. Manufacturing PCB and nets unchanged. USB-C, micro-USB, audio, VGA, isolated supply, oscillator, power switch and M.2 socket bodies are simplified visual models, not manufacturer-certified mechanical geometry. Card outline, copper and component positions come from the pinned ChipFoundry reference PCB. Card retention notch aligned to H5; nominal underside height 3 mm. Verify physical seating and insertion clearance before assembly approval. GPIO header uses official KiCad model.\n')
print(O)

for name in ['carrier-empty.kicad_pcb','carrier-populated.kicad_pcb']:
 q=O/name;q.write_text(q.read_text().replace('${KIPRJMOD}',str(R)))
