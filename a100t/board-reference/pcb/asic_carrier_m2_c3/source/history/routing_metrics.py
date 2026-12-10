from pathlib import Path
import pcbnew as p,json,collections
r=Path(__file__).resolve().parents[1];b=p.LoadBoard(str(r/'jmr_carrier_c2.kicad_pcb'));layers=collections.Counter();vias=collections.Counter();nets=collections.defaultdict(lambda:collections.defaultdict(float))
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA):vias[(p.ToMM(t.GetWidth(p.F_Cu)),p.ToMM(t.GetDrillValue()))]+=1
 else:layers[b.GetLayerName(t.GetLayer())]+=1;nets[t.GetNetname()][p.ToMM(t.GetWidth())]+=p.ToMM(t.GetLength())
report={'outer_layer_segments':dict(layers),'via_sizes_mm':[{'diameter':k[0],'drill':k[1],'count':v} for k,v in vias.items()],'net_lengths_by_width_mm':{n:dict(v) for n,v in nets.items()},'copper_resistivity_ohm_mm':1.724e-5,'outer_copper_thickness_mm':.035,'conservative_sum_trace_resistance_ohm':{n:sum(1.724e-5*length/(width*.035) for width,length in nets[n].items()) for n in ['V5','KB_5V','VDD_CORE','ISO_5V']}}
(r/'review/routing-metrics.json').write_text(json.dumps(report,indent=2)+'\n');print(dict(layers),dict(vias),report['conservative_sum_trace_resistance_ohm'])
