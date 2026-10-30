"""Derive a NEW KiCad card from frozen A100T D4; never modify the baseline.

This builds a placement/electrical candidate. release_status.json is authoritative;
generating a board is not manufacturing approval.
"""
from pathlib import Path
import csv, json, hashlib, math, shutil, re
import pcbnew as p

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
BASE=REPO/'board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin'
NAME='jmr_a200t_hyperram_d2'
mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
removed=[]
def xy(a):return (p.ToMM(a.GetPosition().x),p.ToMM(a.GetPosition().y))
def clean(n):return None if not n or n.startswith('unconnected-') else n
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()

def build():
    root=ROOT;lib=root/'library/Card.pretty';lib.mkdir(parents=True,exist_ok=True)
    old=p.LoadBoard(str(BASE/'jmr_a100t_m2_plug.kicad_pcb'))
    oldfs={f.GetReference():f for f in old.GetFootprints()}
    # D3 incident regression: physical VIN is 4, physical FB is 5.
    up={a.GetNumber():a.GetNetname() for a in oldfs['U2'].Pads()}
    assert up['4']=='FPGA_3V3' and up['5']=='FB_1V0',up
    sources={str(f.relative_to(REPO)):digest(f) for f in [BASE/'jmr_a100t_m2_plug.kicad_pcb',BASE/'jmr_a100t_m2_plug.kicad_sch',BASE/'jmr_a100t_m2_plug.kicad_pro']}
    (root/'evidence/d4-baseline.json').write_text(json.dumps({'source_revision':'A100T D4 3V3 U2VIN','sha256':sources,'U2_physical_pin_nets':up},indent=2)+'\n')
    b=p.BOARD();b.SetCopperLayerCount(8);b.GetDesignSettings().SetBoardThickness(mm(.8))
    netnames={clean(a.GetNetname()) for f in old.GetFootprints() for a in f.Pads()}
    netnames.update(['HR_1V8','HR_CK_P','HR_CK_N','HR_CK_P_SRC','HR_CK_N_SRC','HR_RWDS','HR_CS_N','HR_RESET_N','ADC_1V8','PUDC_B','MODE_M0'])
    netnames.update('HR_DQ'+str(i) for i in range(8))
    for n in sorted(netnames-{None}):b.Add(p.NETINFO_ITEM(b,n))
    nets=b.GetNetsByName();fs={};parts=[]
    purchase={a['Reference']:a for a in json.loads((BASE/'review/quote-parts.json').read_text())}
    def install(f,ref,pins,mpn='',lcsc='',section='support',names=None,types=None):
        f.SetReference(ref);f.Reference().SetVisible(True);f.Reference().SetLayer(p.B_Fab if f.IsFlipped() else p.F_Fab)
        f.Reference().SetTextSize(v(.6,.6));f.Value().SetVisible(False)
        for a in f.Pads():
            n=pins.get(a.GetNumber());a.SetNet(nets[n] if n else nets[''])
        b.Add(f);fs[ref]=f
        if any(a.GetNumber() for a in f.Pads()):
            parts.append(dict(ref=ref,value=f.GetValue(),mpn=mpn,lcsc=lcsc,pins=pins,names=names or {},types=types or {},section=section,footprint=f.GetFPIDAsString(),side='B' if f.IsFlipped() else 'F'))
        return f
    for ref,f0 in oldfs.items():
        if ref in ['U1','H1']:continue
        f=p.FOOTPRINT(f0);pins={a.GetNumber():clean(a.GetNetname()) for a in f0.Pads() if a.GetNumber()}
        info=dict(purchase.get(ref,{}))
        if ref=='J2':info.update(MPN='TSW-102-07-T-S',LCSC='')
        install(f,ref,pins,info.get('MPN',''),info.get('LCSC',''),'connector' if ref.startswith('J') else 'power' if ref in ['U2','U4','L1','R1','R2'] else 'decoupling' if ref.startswith('C') else 'configuration')
    def new(ref,fp,val,pins,pos,mpn,section='hyperram',side='F',angle=0,types=None,names=None):
        libname,fn=fp.split(':');f=p.FootprintLoad('/usr/share/kicad/footprints/'+libname+'.pretty',fn)
        assert f,fp
        f.SetFPID(p.LIB_ID(libname,fn));f.SetValue(val);f.SetPosition(v(*pos));f.SetOrientationDegrees(angle)
        install(f,ref,{str(k):z for k,z in pins.items()},mpn,section=section,types=types,names=names)
        if side=='B':f.Flip(f.GetPosition(),False)
        return f
    pp=list(csv.DictReader((root/'evidence/vivado-package-pins.csv').open()))
    pm={};pn={};pt={}
    # Retain D4 motherboard net contract EXACTLY; FPGA package pins are remapped.
    host=[clean(a.GetNetname()) for a in oldfs['J1'].Pads() if clean(a.GetNetname()) not in [None,'GND']]
    host+=['PIXEL_CLK','VIDEO_DE']
    assert len(host)==len(set(host))
    io={};used=set()
    sys=next(a for a in pp if a['bank']=='34' and 'MRCC' in a['pin_function'] and a['pin_function'].startswith('IO_'))
    io[sys['ball']]='SYS_CLK';used.add('SYS_CLK')
    candidates=[a for a in pp if a['bank']=='34' and a['pin_function'].startswith('IO_') and a['ball'] not in io]
    for n,a in zip([n for n in host if n not in used],candidates):io[a['ball']]=n
    assert set(host)<=set(io.values())
    # Dedicated 1.8 V bank 13. Clock output uses a real P/N package pair.
    hr={'Y16':'HR_CK_P_SRC','AA16':'HR_CK_N_SRC','W11':'HR_RWDS','Y17':'HR_CS_N','AB16':'HR_RESET_N'}
    for i,ball in enumerate(['AA13','AB13','AA15','AB15','Y13','AA14','W14','Y14']):hr[ball]='HR_DQ'+str(i)
    assert not set(hr)&set(io);io.update(hr)
    for a in pp:
        ball=a['ball'];n=a['pin_function'];pn[ball]=n;typ='passive';net=None
        if ball in io:net=io[ball];typ='bidirectional'
        elif n.startswith(('VCCINT','VCCBRAM')):net='FPGA_1V0';typ='power_in'
        elif n.startswith('VCCO'):net='HR_1V8' if a['bank']=='13' else 'FPGA_3V3';typ='power_in'
        elif n=='VCCAUX':net='FPGA_1V8';typ='power_in'
        elif n=='VCCADC_0':net='ADC_1V8';typ='power_in'
        elif n.startswith('GND') or n in ['VCCBATT_0','VP_0','VN_0','VREFP_0','VREFN_0','MGTAVCC','MGTAVTT','MGTRREF_216'] or n.startswith(('MGTPRX','MGTREFCLK')):net='GND'
        elif n in ['TDI_0','TDO_0','TMS_0','TCK_0']:net=n.split('_')[0];typ='tri_state' if n=='TDO_0' else 'input'
        elif n=='CCLK_0':net='CCLK';typ='output'
        elif n=='PROGRAM_B_0':net='PROGRAM_B';typ='input'
        elif n=='INIT_B_0':net='INIT_B';typ='open_collector'
        elif n=='DONE_0':net='DONE';typ='open_collector'
        elif n=='CFGBVS_0':net='FPGA_3V3';typ='input'
        elif n=='M0_0':net='MODE_M0';typ='input'
        elif n in ['M1_0','M2_0']:net='GND';typ='input'
        elif 'D00_MOSI' in n:net='MOSI';typ='output'
        elif 'D01_DIN' in n:net='DIN';typ='input'
        elif 'FCS_B' in n:net='FCS_B';typ='output'
        elif 'PUDC_B' in n:net='PUDC_B';typ='input'
        pm[ball]=net;pt[ball]=typ
    new('U1','Package_BGA:Xilinx_FBG484','XC7A200T-1FBG484I',pm,(11,25),'XC7A200T-1FBG484I','fpga',names=pn,types=pt)
    # 24 balls, A1 intentionally absent. Manufacturer TOP VIEW, rows A..E.
    hp={'A2':None,'A3':'HR_CS_N','A4':'HR_RESET_N','A5':None,'B1':'HR_CK_N','B2':'HR_CK_P','B3':'GND','B4':'HR_1V8','B5':None,'C1':'GND','C2':None,'C3':'HR_RWDS','C4':'HR_DQ2','C5':None,'D1':'HR_1V8','D2':'HR_DQ1','D3':'HR_DQ0','D4':'HR_DQ3','D5':'HR_DQ4','E1':'HR_DQ7','E2':'HR_DQ6','E3':'HR_DQ5','E4':'HR_1V8','E5':'GND'}
    new('U6','Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm','S80KS5122GABHI020',hp,(34,25),'S80KS5122GABHI020')
    # Separate 500 mA memory/bank regulator avoids sharing noisy VCCAUX power.
    new('U7','Package_TO_SOT_SMD:SOT-23-5','TLV75518PDBVR',{1:'FPGA_3V3',2:'GND',3:'FPGA_3V3',4:None,5:'HR_1V8'},(34,15),'TLV75518PDBVR','power')
    # Keep SPI x1 boot used by D4; M[2:0]=001. Pull PUDC_B high explicitly.
    for ref,net,pos,val in [('R11','PUDC_B',(14,8),'10k'),('R12','MODE_M0',(14,10),'10k'),('R13','HR_CS_N',(32,22),'10k'),('R14','HR_RESET_N',(32,24),'10k')]:
        new(ref,'Resistor_SMD:R_0402_1005Metric',val,{1:'HR_1V8' if ref in ['R13','R14'] else 'FPGA_3V3',2:net},pos,'RC0402FR-0710KL','configuration')
    new('R15','Resistor_SMD:R_0402_1005Metric','10',{1:'FPGA_1V8',2:'ADC_1V8'},(3,12),'RC0402FR-0710RL','power')
    for ref,a,z,y in [('R16','HR_CK_P_SRC','HR_CK_P',28),('R17','HR_CK_N_SRC','HR_CK_N',30)]:
        new(ref,'Resistor_SMD:R_0402_1005Metric','22',{1:a,2:z},(21,y),'RC0402FR-0722RL')
    for i,(net,pos,val) in enumerate([('HR_1V8',(28,13),'10u'),('FPGA_3V3',(32,17),'10u'),('HR_1V8',(33,26),'100n'),('HR_1V8',(33,28),'100n'),('HR_1V8',(33,30),'100n'),('ADC_1V8',(3,14),'100n')],51):
        new('C'+str(i),'Capacitor_SMD:'+('C_0603_1608Metric' if val=='10u' else 'C_0402_1005Metric'),val,{1:net,2:'GND'},pos,'CL10A106KP8NNNC' if val=='10u' else 'CL05B104KO5NNNC','decoupling')
    # Additional bypass for larger die, outside through-via dogbone corridors.
    for i in range(24):
        net='FPGA_1V0' if i<14 else 'HR_1V8' if i<18 else 'FPGA_3V3'
        new('C'+str(60+i),'Capacitor_SMD:C_0402_1005Metric','100n',{1:net,2:'GND'},(-1+(i%6)*3,17+(i//6)*4),'CL05B104KO5NNNC','decoupling',side='B')
    # Flash is unchanged electrically; move it into the new side wing underneath.
    fs['U5'].SetPosition(v(34,5))
    for ref in ['U2','U4','L1','J2','J3']:
        x,y=xy(fs[ref]);fs[ref].SetPosition(v(x,y-9))
    # Preserve the connector's exact mating-edge/key geometry, without the old outline.
    edge=fs['J1'];endpoints=[]
    for g in list(edge.GraphicalItems()):
        if g.GetLayer()==p.Edge_Cuts and min(p.ToMM(g.GetStart().y),p.ToMM(g.GetEnd().y))<39.449:
            edge.Remove(g);removed.append(g)
    outline=[(0,39.45),(0,38),(-5,38),(-5,-9),(41,-9),(41,38),(22,38),(22,39.45)]
    for a,z in zip(outline,outline[1:]):
        s=p.PCB_SHAPE(b);s.SetShape(p.SHAPE_T_SEGMENT);s.SetStart(v(*a));s.SetEnd(v(*z));s.SetLayer(p.Edge_Cuts);s.SetWidth(mm(.05));b.Add(s)
    # Move inherited decouplers to underside, with enough room for BGA escapes.
    inherited=[f for ref,f in fs.items() if ref.startswith('C') and int(ref[1:])<51]
    for i,f in enumerate(inherited):
        if not f.IsFlipped():f.Flip(f.GetPosition(),False)
        f.SetPosition(v(-13+(i%8)*3,-5+(i//8)*3))
    # Keep power caps near converters; remaining ones are placed below by proximity.
    for ref,pos in {'C1':(11,-3),'C2':(3,-3),'C6':(4,-6),'C10':(7,6),'C20':(8,1)}.items():
        f=fs[ref]
        if f.IsFlipped():f.Flip(f.GetPosition(),False)
        f.SetPosition(v(*pos))
    # Original Enterprise artwork, enlarged side wing gives it its own clear area.
    fs['LOGO1'].SetPosition(v(34,34));fs['LOGO1'].SetOrientationDegrees(0)
    # Compact support-placement grid checks both sides independently.
    def bbox(f):
        q=f.GetBoundingBox(False,False);return [p.ToMM(q.GetLeft()),p.ToMM(q.GetTop()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())]
    def clash(a,z):return a[0]<z[2]+.22 and a[2]>z[0]-.22 and a[1]<z[3]+.22 and a[3]>z[1]-.22
    fixed={'U1','U2','U4','U5','U6','U7','J1','J2','J3','L1','LOGO1'}
    occ={False:[],True:[]}
    for ref in fixed:
        if ref not in ['J1','LOGO1']:
            occ[fs[ref].IsFlipped()].append(bbox(fs[ref]))
            if ref in ['J2','J3']:occ[True].append(bbox(fs[ref]))
    for f in [fs[c['ref']] for c in parts if c['ref'] not in fixed]:
        ox,oy=xy(f);side=f.IsFlipped()
        for dx,dy in sorted([(i*.5,j*.5) for i in range(-30,31) for j in range(-30,31)],key=lambda a:a[0]**2+a[1]**2):
            f.SetPosition(v(ox+dx,oy+dy));q=bbox(f)
            if q[0]<-4.5 or q[2]>40.5 or q[1]<-8.5 or q[3]>37.5:continue
            if not any(clash(q,z) for z in occ[side]):occ[side].append(q);break
        else:raise RuntimeError('Placement failed '+f.GetReference())
    # Freeze exact footprints locally so rebuilds do not depend on changed libraries.
    for f in fs.values():
        fn=f.GetReference()+'_D1';f.SetFPID(p.LIB_ID('Card',fn));p.PCB_IO_MGR.FindPlugin(p.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(lib),f)
    (root/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "Card") (type "KiCad") (uri "${KIPRJMOD}/library/Card.pretty") (options "") (descr "Frozen D1 footprints")))\n')
    for c in parts:
        f=fs[c['ref']];c.update(footprint=f.GetFPIDAsString(),xy=xy(f),side='B' if f.IsFlipped() else 'F',angle=f.GetOrientationDegrees())
    (root/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n')
    (root/'source/io_plan.json').write_text(json.dumps({'fpga_part':'xc7a200tfbg484-1','assignments':io,'dedicated_pin_nets':{k:z for k,z in pm.items() if z and k not in io},'banks':{'13':'HR_1V8','0,14,15,16,34,35':'FPGA_3V3'}},indent=2)+'\n')
    # No inherited DRC exclusions or relaxed global dimensions.
    pro=json.loads((BASE/'jmr_a100t_m2_plug.kicad_pro').read_text())
    pro['board']['design_settings']['drc_exclusions']=[]
    pro['board']['design_settings']['rules'].update(min_clearance=.1,min_track_width=.1,min_via_diameter=.4,min_via_annular_width=.1,min_through_hole_diameter=.2,min_copper_edge_clearance=.2)
    pro['net_settings']['classes']=[dict(pro['net_settings']['classes'][0],name='Default',clearance=.1,track_width=.15,via_diameter=.45,via_drill=.2)]
    pro['net_settings']['netclass_patterns']=[]
    (root/(NAME+'.kicad_pro')).write_text(json.dumps(pro,indent=2)+'\n')
    b.BuildConnectivity();p.SaveBoard(str(root/(NAME+'.kicad_pcb')),b)
    assert all(digest(REPO/f)==h for f,h in sources.items())
    print('Derived D4 candidate:',len(parts),'parts; 46 x 53 mm envelope; exact M.2 contacts retained')

if __name__=='__main__':build()
