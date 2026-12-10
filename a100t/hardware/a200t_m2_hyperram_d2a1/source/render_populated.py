"""Create a populated render snapshot without changing the routed design.

Standard package models are copied from the installed KiCad model library.
The three explicit manufacturer-dimension body envelopes are visual aids,
not evidence that a land pattern is qualified.
"""
from pathlib import Path
import shutil, json
import pcbnew as p

root = Path(__file__).resolve().parents[1]
render = root / 'renders'
render.mkdir(exist_ok=True)
models = root / 'library/3dmodels'
custom = models / 'JMR'
custom.mkdir(parents=True, exist_ok=True)
cache = Path('/home/jonathan/JMR-BASIC-FPGA-COMPUTER/pcb/Draft Boards/a200t_daughtercard_d1/library/3dmodels')

def box(x, y, z, dx, dy, dz, color):
    return 'Transform { translation %s children [ Shape { appearance Appearance { material Material { diffuseColor %s } } geometry Box { size %s } } ] }\n' % (
        ' '.join(str(v/2.54) for v in [x,y,z]), ' '.join(map(str,color)),
        ' '.join(str(v/2.54) for v in [dx,dy,dz]))

metal = (.68,.69,.71)
dark = (.065,.07,.075)
# Nominal 6 x 8 mm HyperRAM body, 1.0 mm maximum package height.
hr = box(0,0,.59,6,8,.72,dark)
hr += box(-2.45,3.4,.956,.42,.42,.012,(.42,.43,.44))
for row in range(5):
    for col in range(5):
        if row == col == 0: continue
        hr += box(col-2,2-row,.14,.36,.36,.28,metal)
(custom/'S80KS5122-6x8-envelope.wrl').write_text('#VRML V2.0 utf8\n'+hr)
# XAL5030: 5.28 x 5.48 mm body, 3.1 mm maximum height.
ind = box(0,0,1.6,5.28,5.48,3.0,(.20,.21,.22))
for x in [-1.655,1.655]: ind += box(x,0,.12,1,4.2,.24,metal)
ind += box(-1.8,0,3.105,.18,4.6,.012,(.50,.51,.52))
(custom/'XAL5030-envelope.wrl').write_text('#VRML V2.0 utf8\n'+ind)
# Panasonic TPF D3L body; positive band corresponds to footprint pin 1.
cap = box(0,0,1.5,7.3,4.3,2.8,(.22,.20,.17))
for x in [-3,3]: cap += box(x,0,.12,1.3,2.4,.24,metal)
cap += box(-2.65,0,2.906,.7,4.15,.012,(.78,.65,.34))
(custom/'TPF-D3L-680u-envelope.wrl').write_text('#VRML V2.0 utf8\n'+cap)

replace = {
 'Package_BGA.3dshapes/Xilinx_FBG484.step': 'Package_BGA.3dshapes/BGA-484_23.0x23.0mm_Layout22x22_P1.0mm.step',
 'Package_BGA.3dshapes/BGA-24_6x8mm_Layout5x5_P1.0mm.step': 'JMR/S80KS5122-6x8-envelope.wrl',
}
explicit = {'L1':'JMR/XAL5030-envelope.wrl','C84':'JMR/TPF-D3L-680u-envelope.wrl','C85':'JMR/TPF-D3L-680u-envelope.wrl'}
board = p.LoadBoard(str(root/'jmr_a200t_hyperram_d2.kicad_pcb'))
coverage=[]
for f in board.GetFootprints():
    old = list(f.Models())
    f.Models().clear()
    names = [explicit[f.GetReference()]] if f.GetReference() in explicit else [replace.get(m.m_Filename.split('/')[-2]+'/'+m.m_Filename.split('/')[-1], m.m_Filename.split('/')[-2]+'/'+m.m_Filename.split('/')[-1]) for m in old]
    for index,name in enumerate(names):
        target = models/name
        if not target.exists():
            source = Path('/usr/share/kicad/3dmodels')/name
            if not source.exists(): source = cache/name
            assert source.exists(), name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(source,target)
        model = old[index] if index < len(old) else p.FP_3DMODEL()
        model.m_Filename = str(target)
        f.Add3DModel(model)
    coverage.append({'reference':f.GetReference(),'models':names})
    if not names:
        assert f.GetReference() in ['J1','LOGO1','TP1','TP2'], f.GetReference()
out = render/'M2_A200T_64MB.kicad_pcb'
p.SaveBoard(str(out),board)
shutil.copy2(root/'jmr_a200t_hyperram_d2.kicad_pro',out.with_suffix('.kicad_pro'))
(render/'model-coverage.json').write_text(json.dumps(coverage,indent=2)+'\n')
(models/'PROVENANCE.txt').write_text('Standard STEP models copied from KiCad packages3D library installed on this computer or the existing local KiCad cache. KiCad library license: CC-BY-SA 4.0 with library exception. https://www.kicad.org/libraries/license/\nJMR/*.wrl: nominal dimensional visual envelopes created for this design from manufacturer package drawings. They do not qualify PCB land patterns.\n')
print(out)
print('Populated models:',sum(bool(x['models']) for x in coverage),'of',len(coverage),'footprints; contacts/logo/test points intentionally have no body.')
