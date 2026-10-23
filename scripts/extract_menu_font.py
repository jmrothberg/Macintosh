#!/usr/bin/env python3
"""Rebuild exact Chicago12 pixel outlines from local original System. Requires fonttools.
The generated font retains original Apple rights; it is not GPL-relicensed.
"""
from pathlib import Path
import struct,json,sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from software.build_games import MFS,u16,u32
volume=MFS((ROOT/'disks/MacWrite-1.0-MacPaint-1.0.dsk').read_bytes())
entry=next(e for e in volume.entries if volume.name(e)=='System')
r=volume.fork(entry,True);data,mapoff,_,_=struct.unpack_from('>IIII',r)
types=mapoff+u16(r,mapoff+24);b=None
for i in range(u16(r,types)+1):
 off=types+2+8*i
 if r[off:off+4]!=b'FONT':continue
 refs=types+u16(r,off+6)
 for j in range(u16(r,off+4)+1):
  p=refs+12*j
  if u16(r,p)==12:
   start=data+int.from_bytes(r[p+5:p+8],'big');b=r[start+4:start+4+u32(r,start)]
if b is None:raise ValueError('Chicago FONT12 not found')
ft,first,last,wide,kern,nd,fw,fh,ow,asc,desc,lead,rw=struct.unpack_from('>13h',b)
loc=26+fh*rw*2;owoff=ow*2+16
fb=FontBuilder(1200,isTTF=True);order=['.notdef'];glyphs={};metrics={};cmap={};bitmap={}
pen=TTGlyphPen(None);glyphs['.notdef']=pen.glyph();metrics['.notdef']=(800,0)
for c in range(max(first,32),last+1):
 char=bytes([c]).decode('mac_roman');name='u%04X'%ord(char);offset,advance=b[owoff+2*(c-first):owoff+2*(c-first)+2]
 if advance==255:continue
 left,right=struct.unpack_from('>HH',b,loc+2*(c-first));pen=TTGlyphPen(None);rows=[]
 for y in range(fh):
  bits=[bool(b[26+y*rw*2+x//8]&(128>>(x%8))) for x in range(left,right)];rows.append(''.join('1' if x else '0' for x in bits));x=0
  while x<len(bits):
   if not bits[x]:x+=1;continue
   start=x
   while x<len(bits) and bits[x]:x+=1
   x0=(offset+kern+start)*100;x1=(offset+kern+x)*100;y0=(asc-y-1)*100;y1=y0+100
   pen.moveTo((x0,y0));pen.lineTo((x0,y1));pen.lineTo((x1,y1));pen.lineTo((x1,y0));pen.closePath()
 order.append(name);cmap[ord(char)]=name;glyphs[name]=pen.glyph();metrics[name]=(advance*100,(offset+kern)*100);bitmap[char]={'offset':offset+kern,'advance':advance,'rows':rows}
fb.setupGlyphOrder(order);fb.setupCharacterMap(cmap);fb.setupGlyf(glyphs);fb.setupHorizontalMetrics(metrics);fb.setupHorizontalHeader(ascent=asc*100,descent=-desc*100,lineGap=0);fb.setupNameTable({'familyName':'Macintosh Chicago Bitmap','styleName':'Regular','uniqueFontIdentifier':'MacintoshChicago12Bitmap','fullName':'Macintosh Chicago Bitmap','psName':'MacintoshChicagoBitmap','version':'Version 1.0'});fb.setupOS2(sTypoAscender=asc*100,sTypoDescender=-desc*100,sTypoLineGap=0,usWinAscent=asc*100,usWinDescent=desc*100);fb.setupPost();fb.setupMaxp()
fb.font['head'].created=2082844800;fb.font['head'].modified=2082844800;fb.font.recalcTimestamp=False
out=ROOT/'web-emulator/assets';out.mkdir(exist_ok=True);fb.save(out/'chicago-12.ttf');(out/'chicago-12.json').write_text(json.dumps({'height':fh,'ascent':asc,'descent':desc,'glyphs':bitmap},separators=(',',':'))+'\n');print(out)
