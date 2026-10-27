#!/usr/bin/env python3
"""Test shared serial-controller behavior; never accesses board or disk media."""
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/scc-test';OUT.mkdir(parents=True,exist_ok=True)
UP=ROOT/'source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl'
with (OUT/'build.log').open('w') as log:
 subprocess.run(['verilator','--cc','--exe','--build','-j','4','-Wno-fatal',
  '--top-module','scc','--Mdir',str(OUT/'obj'),str(ROOT/'rtl/scc.v'),str(ROOT/'rtl/scc_tx.sv'),
  str(UP/'uart/txuart.v'),str(UP/'uart/rxuart.v'),str(ROOT/'sim/test_scc.cpp')],stdout=log,stderr=subprocess.STDOUT,check=True)
subprocess.run([str(OUT/'obj/Vscc')],check=True)
subprocess.run([str(OUT/'obj/Vscc'),'--printer-regression'],check=True)

if '--compare-upstream' in sys.argv:
 # Adapt only the port list for the unchanged controller. Its absent B
 # handshake is deliberately not repaired; the same test must reject it.
 old=OUT/'old-scc.v'
 old.write_text((UP/'scc.v').read_text().replace('module scc', 'module old_scc', 1))
 wrapper=OUT/'old-wrapper.sv'
 wrapper.write_text("""module scc(input clk,cep,cen,reset_hw,cs,we,input [1:0] rs,
 input [7:0] wdata,output [7:0] rdata,output _irq,input rxd,cts,cts_b,
 output txd,txd_b,rts,input dcd_a,dcd_b,output wreq);
 assign txd_b=1'b1;
 old_scc original(.clk(clk),.cep(cep),.cen(cen),.reset_hw(reset_hw),.cs(cs),.we(we),
 .rs(rs),.wdata(wdata),.rdata(rdata),._irq(_irq),.rxd(rxd),.cts(cts),.txd(txd),
 .rts(rts),.dcd_a(dcd_a),.dcd_b(dcd_b),.wreq(wreq));endmodule
""")
 with (OUT/'upstream-build.log').open('w') as log:
  subprocess.run(['verilator','--cc','--exe','--build','-j','4','-Wno-fatal',
   '--top-module','scc','--Mdir',str(OUT/'old-obj'),str(wrapper),str(old),
   str(UP/'uart/txuart.v'),str(UP/'uart/rxuart.v'),str(ROOT/'sim/test_scc.cpp')],
   stdout=log,stderr=subprocess.STDOUT,check=True)
 result=subprocess.run([str(OUT/'old-obj/Vscc'),'--printer-regression'],capture_output=True,text=True)
 assert result.returncode!=0 and 'printer byte completion interrupt' in result.stderr,result
 print('CONFIRMED old controller fails original-ROM printer completion regression')
