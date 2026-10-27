"""Independent idealized 2D sections, not a full channel/production qualification."""
from pathlib import Path
from PIL import Image,ImageDraw
import subprocess,re,json
R=Path(__file__).resolve().parents[1];out=R/'evidence/impedance';out.mkdir(exist_ok=True)
exe='/tmp/ku5p-atlc/usr/bin/atlc';results=[]
# JLC08081H-1080 API read 2026-10-26; NP155F Dk table from current JLC guide.
# 0.075-mm core uses the published 0.08-mm core Dk=3.99 as the nearest entry.
for name,width,surface,gap,mesh in [(f'{typ}_{int(w*1000)}um',w,typ=='outer',None,.004) for typ in ['outer','inner'] for w in [.1,.12,.125,.15]]+ [('clock_outer_100um_gap180um',.1,True,.18,.004),('clock_outer_125um_gap180um',.125,True,.18,.004)]:
 W=1.6;H=.45 if surface else .25;px=lambda x:round(x/mesh)
 im=Image.new('RGB',(px(W),px(H)),(255,255,255) if surface else (200,100,100));d=ImageDraw.Draw(im)
 lower=.0764 if surface else .075;upper=.1088;t=.04064 if surface else .0152
 ground=H-.015;bottom=ground-lower;top=bottom-t
 if surface:
  d.rectangle((0,px(bottom),px(W)-1,px(ground)-1),fill=(100,100,100))
  d.rectangle((0,px(bottom-.03048),px(W)-1,px(bottom)-1),fill=(150,100,100))
 else:
  d.rectangle((0,px(bottom),px(W)-1,px(ground)-1),fill=(100,100,200))
  d.rectangle((0,0,px(W)-1,px(top-upper)-1),fill=(0,255,0))
 # Approximate trapezoidal etch: base width specified in CAD, top 0.7 mil narrower.
 pairs=[(W/2-width/2,(255,0,0))] if gap is None else [(W/2-gap/2-width,(255,0,0)),(W/2+gap/2,(0,0,255))]
 for left,color in pairs:
  if surface:d.rectangle((px(left-.01524),px(top-.01524),px(left+width+.01524),px(bottom)-1),fill=(150,100,100))
  d.polygon([(px(left+.00889),px(top)),(px(left+width-.00889)-1,px(top)),(px(left+width)-1,px(bottom)-1),(px(left),px(bottom)-1)],fill=color)
 d.rectangle((0,px(ground),px(W)-1,px(H)-1),fill=(0,255,0));path=out/(name+'.bmp');im.save(path)
 cmd=[exe,'-s','-S','-c','.0001','-d','646464=3.91','-d','6464c8=3.99','-d','c86464=4.16','-d','966464=3.8',str(path)]
 q=subprocess.run(cmd,capture_output=True,text=True,timeout=180);(out/(name+'.log')).write_text(q.stdout+q.stderr)
 vals=re.findall(r'(?:Zo|Zdiff)=\s*([\d.]+)',q.stdout)
 if q.returncode or not vals:raise RuntimeError(q.stdout+q.stderr)
 result=dict(case=name,mesh_mm=mesh,width_mm=width,gap_mm=gap,section='outer microstrip with approximate conformal mask' if surface else 'In2/In5 asymmetric stripline',impedance_ohm=float(vals[-1]),differential=gap is not None)
 results.append(result);print(result,flush=True)
 (out/'results.json').write_text(json.dumps(dict(solver='atlc 4.6.1',source_date='2026-10-26',limits='Ideal uniform sections; no production corners, package, vias, plane voids, loss or crosstalk. NP155F 0.075 core approximated by published 0.08 Dk=3.99.',cases=results),indent=2)+'\n')
