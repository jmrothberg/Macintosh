"""Checked one-up 70 x 80 mm Standard-PCBA panel, with no finger-edge tabs.
The card is translated, never mirrored. Four routed gaps, four five-mm tabs.
"""
from pathlib import Path
import pcbnew as p,json,shutil,sys
R=Path(__file__).resolve().parents[1];source=Path(sys.argv[1]) if len(sys.argv)>1 else R/'jmr_a200t_hyperram_d1.kicad_pcb'
folder=R/'manufacturing/panel';folder.mkdir(parents=True,exist_ok=True);out=folder/'M2_A200T_64MB_D1_panel.kicad_pcb'
b=p.LoadBoard(str(source));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));removed=[]
for f in b.GetFootprints():
 models=list(f.Models());f.Models().clear()
 for model in models:
  model.m_Filename=model.m_Filename.replace('${KIPRJMOD}/library/','${KIPRJMOD}/../../library/');f.Add3DModel(model)
card=p.SHAPE_POLY_SET();assert b.GetBoardPolygonOutlines(card,False) and card.OutlineCount()==1
# Keep poured copper restricted to the card, including where tabs remove a live edge.
inset=p.SHAPE_POLY_SET(card);inset.Inflate(-mm(.2),p.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.002))
for z in b.Zones():
 if not z.GetIsRuleArea():z.Outline().BooleanIntersection(inset)
shift=v(17,20)
for f in b.GetFootprints():f.Move(shift)
for t in b.GetTracks():t.Move(shift)
for z in b.Zones():z.Move(shift)
for g in b.GetDrawings():g.Move(shift)
card.Move(shift)
def rect(x0,y0,x1,y1):
 s=p.SHAPE_POLY_SET();s.NewOutline()
 for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]:s.Append(mm(x),mm(y))
 return s
ring=p.SHAPE_POLY_SET(card);ring.Inflate(mm(2),p.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.005));ring.BooleanSubtract(card)
tabs=[dict(axis='x',center=[27,11]),dict(axis='x',center=[49,11]),dict(axis='y',center=[12,35]),dict(axis='y',center=[58,35])]
for tab in tabs:
 x,y=tab['center'];tabrect=rect(x-2.5,y-3,x+2.5,y+1) if tab['axis']=='x' else rect(x-3,y-2.5,x+3,y+2.5)
 ring.BooleanSubtract(tabrect)
material=rect(0,0,70,80);material.BooleanSubtract(ring);assert material.OutlineCount()==1 and material.HoleCount(0)==4
for g in list(b.GetDrawings()):
 if g.GetLayer()==p.Edge_Cuts:b.Remove(g);removed.append(g)
for f in b.GetFootprints():
 for g in list(f.GraphicalItems()):
  if g.GetLayer()==p.Edge_Cuts:f.Remove(g);removed.append(g)
def chain_edges(chain):
 for i in range(chain.PointCount()):
  a=chain.CPoint(i);c=chain.CPoint((i+1)%chain.PointCount())
  if a==c:continue
  s=p.PCB_SHAPE(b);s.SetShape(p.SHAPE_T_SEGMENT);s.SetStart(a);s.SetEnd(c);s.SetLayer(p.Edge_Cuts);s.SetWidth(mm(.05));b.Add(s)
chain_edges(material.COutline(0))
for i in range(material.HoleCount(0)):chain_edges(material.CHole(0,i))
def bare(ref,x,y,drill=None,side=0):
 f=p.FOOTPRINT(b);f.SetReference(ref);f.SetValue('Panel tooling' if drill else 'Panel fiducial');f.SetAttributes(p.FP_BOARD_ONLY|p.FP_EXCLUDE_FROM_BOM|p.FP_EXCLUDE_FROM_POS_FILES);f.SetPosition(v(x,y));f.Reference().SetVisible(False);f.Value().SetVisible(False)
 a=p.PAD(f);a.SetNumber('');a.SetPosition(f.GetPosition());a.SetShape(p.PAD_SHAPE_CIRCLE)
 if drill:
  a.SetAttribute(p.PAD_ATTRIB_NPTH);a.SetSize(v(drill,drill));a.SetDrillSize(v(drill,drill));ls=p.LSET(p.LSET.AllCuMask());ls.AddLayer(p.F_Mask);ls.AddLayer(p.B_Mask);a.SetLayerSet(ls);a.SetLocalSolderMaskMargin(mm(.1))
 else:
  a.SetAttribute(p.PAD_ATTRIB_SMD);a.SetSize(v(1,1));ls=p.LSET();ls.AddLayer(side);ls.AddLayer(p.F_Mask if side==0 else p.B_Mask);a.SetLayerSet(ls);a.SetLocalSolderMaskMargin(mm(1))
 f.Add(a);b.Add(f)
for i,(x,y) in enumerate([(3.85,3.85),(66.15,3.85),(3.85,76.15)],1):bare('TOOL'+str(i),x,y,2)
holes=[]
for i,tab in enumerate(tabs,1):
 for j,delta in enumerate([-2,-1.2,-.4,.4,1.2,2],1):
  x,y=tab['center'];x+=delta if tab['axis']=='x' else 0;y+=delta if tab['axis']=='y' else 0;bare('MB'+str(i)+'_'+str(j),x,y,.5);holes.append([x,y])
for side in [0,2]:
 for i,(x,y) in enumerate([(8,5),(62,5),(62,75)],1):bare(('FIDT' if side==0 else 'FIDB')+str(i),x,y,side=side)
def text(s,x,y,size=1.2,layer=p.F_SilkS):
 t=p.PCB_TEXT(b);t.SetText(s);t.SetPosition(v(x,y));t.SetTextSize(v(size,size));t.SetTextThickness(mm(.15));t.SetLayer(layer);b.Add(t)
text('M2_A200T_64MB D1 / 1-UP',35,4,1.1);text('TOP / TAPE MOUNT / NO ASIC POST',35,73,1)
text('REMOVE ALL FOUR TABS WITH SUPPORTED CUTTING; DO NOT BEND BGA CARD',35,77,.75,p.Dwgs_User)
# The panel copy of J1 omits its embedded card edge; the routed profile above
# supplies that geometry. Freeze this mechanical variant in its own library.
panel_lib=folder/'CardPanel.pretty';panel_lib.mkdir(exist_ok=True);shutil.copy2(R/'library/Card.pretty/J1_D1.kicad_mod',panel_lib/'J1_D1.kicad_mod');j=b.FindFootprintByReference('J1');j.SetFPID(p.LIB_ID('CardPanel','J1_D1'));p.FootprintSave(str(panel_lib),j)
(folder/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "Card") (type "KiCad") (uri "${KIPRJMOD}/../../library/Card.pretty") (options "") (descr "Qualified card footprints")) (lib (name "CardPanel") (type "KiCad") (uri "${KIPRJMOD}/CardPanel.pretty") (options "") (descr "Panel outline variant; same contact lands")))\n')
b.GetDesignSettings().SetAuxOrigin(v(0,80));b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(source.with_suffix('.kicad_pro'),out.with_suffix('.kicad_pro'))
(folder/'panel-transform.json').write_text(json.dumps(dict(source=str(source.resolve()),panel=str(out.resolve()),translation_mm=[17,20],rotation_degrees=0,mirrored=False,outer_mm=[70,80],router_gap_mm=2,profile_polygon_approximation_mm=.005,tab_width_mm=5,tabs=tabs,mousebite_drill_mm=.5,mousebite_centers_mm=holes,tooling_drill_mm=2,fiducial_copper_mm=1,fiducial_mask_mm=3,gerber_aux_origin_mm=[0,80],assembly_component_count=137),indent=2)+'\n')
print(out,flush=True)
import os;os._exit(0)
