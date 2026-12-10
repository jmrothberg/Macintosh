"""Add plain-language labels to native KiCad copper plots, in physical layer order."""
from pathlib import Path
import subprocess,io,textwrap
from pypdf import PdfReader,PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
pdfmetrics.registerFont(TTFont("JMRLabel", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("JMRLabelBold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
R=Path(__file__).resolve().parents[1];v=R/'review/final-views';stage=R/'review/layer-pdf-stage';stage.mkdir(exist_ok=True);writer=PdfWriter()
rows=[('F.Cu','1 - TOP / COMPONENT SIDE','Component pads and most signal traces. Black is copper. White gaps separate electrical nets. Small round rings are plated vias linking copper layers.'),('In1.Cu','2 - GROUND','Large copper regions provide return paths. The isolated GPIO ground island on the right is deliberately separate from main ground. USB uses the main ground plane beneath it.'),('In2.Cu','3 - POWER','Main 3.3 V and isolated 3.3 V regions distribute power. Two short local FTDI routes also use this layer. Clearances around other-net vias and traces are intentional.'),('B.Cu','4 - BOTTOM','Additional signal routing on the underside. This view looks through the board from the top; it is not mirrored. Follow the labeled connectors in the assembly drawing.')]
for layer,title,note in rows:
 file=stage/(layer+'.pdf');subprocess.run(['kicad-cli','pcb','export','pdf','--layers',layer+',Edge.Cuts','--mode-single','--black-and-white','--include-border-title','-o',str(file),str(R/'jmr_carrier_c3.kicad_pcb')],check=True,stdout=subprocess.DEVNULL)
 page=PdfReader(file).pages[0];buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=(float(page.mediabox.width),float(page.mediabox.height)));c.setFillColorRGB(.05,.16,.28);c.setFont('JMRLabelBold',11);c.drawString(190*mm,185*mm,title);c.setFont('JMRLabel',9)
 y=177*mm
 for line in textwrap.wrap(note,43):c.drawString(190*mm,y,line);y-=4.8*mm
 c.setFont('JMRLabel',8);c.drawString(190*mm,125*mm,'JMR C3 / ASIC ONLY');c.drawString(190*mm,120*mm,'166 x 114 mm / nominal 1.6 mm');c.drawString(190*mm,115*mm,'Native KiCad copper plot; notes added.');c.save();buf.seek(0);page.merge_page(PdfReader(buf).pages[0]);writer.add_page(page)
writer.add_metadata({'/Title':'JMR C3 - Four copper layers explained','/Author':'JMR hardware project'});writer.write(v/'copper-layers.pdf')
