"""Export native expectations for independent copper, drill and profile parsing."""
from pathlib import Path
import pcbnew as p,json,hashlib
R=Path(__file__).resolve().parents[1];mm=lambda q:round(p.ToMM(q),6)
for kind,path in [('card',R/'jmr_a200t_hyperram_d1.kicad_pcb'),('panel',R/'manufacturing/panel/M2_A200T_64MB_D1_panel.kicad_pcb')]:
 b=p.LoadBoard(str(path));folder=R/'manufacturing'/kind/'gerbers';tr=json.loads((folder/'plot-transform.json').read_text());ax,ay=tr['aux_origin_mm'];pos=lambda q:[round(mm(q.x)-ax,6),round(ay-mm(q.y),6)];cu=list(b.GetEnabledLayers().CuStack());tracks=[];vias=[];holes=[];edges=[]
 for t in b.GetTracks():
  if isinstance(t,p.PCB_VIA):
   layers={b.GetStandardLayerName(l):mm(t.GetWidth(l)) for l in cu if t.FlashLayer(l)};vias.append(dict(position_mm=pos(t.GetPosition()),diameters_mm=layers,net=t.GetNetname()));holes.append(dict(position_mm=pos(t.GetPosition()),diameter_mm=mm(t.GetDrill()),plated=True))
  else:tracks.append(dict(layer=b.GetStandardLayerName(t.GetLayer()),a=pos(t.GetStart()),b=pos(t.GetEnd()),width_mm=mm(t.GetWidth()),net=t.GetNetname()))
 for f in b.GetFootprints():
  for a in f.Pads():
   if a.GetDrillSize().x:
    assert a.GetDrillSize().x==a.GetDrillSize().y,'Unexpected slotted hole';holes.append(dict(position_mm=pos(a.GetPosition()),diameter_mm=mm(a.GetDrillSize().x),plated=a.GetAttribute()!=p.PAD_ATTRIB_NPTH))
 for shape in list(b.GetDrawings())+[g for f in b.GetFootprints() for g in f.GraphicalItems()]:
  if shape.GetLayer()!=p.Edge_Cuts:continue
  assert isinstance(shape,p.PCB_SHAPE)
  rec=dict(kind='arc' if shape.GetShape()==p.SHAPE_T_ARC else 'line',a=pos(shape.GetStart()),b=pos(shape.GetEnd()),width_mm=mm(shape.GetWidth()))
  if rec['kind']=='arc':rec['mid']=pos(shape.GetArcMid())
  else:assert shape.GetShape()==p.SHAPE_T_SEGMENT
  edges.append(rec)
 area={b.GetStandardLayerName(l):sum(z.GetFilledPolysList(l).Area()/1e12 for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(l)) for l in cu}
 out=dict(board=str(path.resolve()),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),units='mm',tracks=tracks,vias=vias,holes=holes,edge_profile=edges,filled_zone_area_mm2=area)
 (folder/'native-geometry.json').write_text(json.dumps(out,indent=2)+'\n');print(kind,'expected',len(tracks),'tracks,',len(vias),'vias,',len(holes),'holes',flush=True)
import os;os._exit(0)
