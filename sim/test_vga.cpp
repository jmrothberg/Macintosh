#include "Vmac_vga.h"
#include "verilated.h"
#include <iostream>
#include <stdexcept>
static Vmac_vga t;
static void core(){t.core_clk=0;t.eval();t.core_clk=1;t.eval();}
static void pixel(){t.pixel_clk=0;t.eval();t.pixel_clk=1;t.eval();}
static bool pattern(unsigned x,unsigned y){return ((x/17)^(y/11))&1;}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);t.core_reset=t.pixel_reset=1;core();pixel();t.core_reset=t.pixel_reset=0;
 // Synthetic source has the same four-cycle horizontal lead and double-line
 // cadence consumed by the actual GUI, with distinct rows and columns.
 t.mac_vactive=1;t.mac_hactive=0;core();
 for(unsigned y=0;y<684;y++){
  t.mac_hactive=1;
  for(unsigned x=0;x<520;x++){t.mac_pixel=x>=4&&x<516?pattern(x-4,y/2):0;core();}
  t.mac_hactive=0;core();core();
 }
 t.mac_vactive=0;core();core();
 // Synchronizer settles before the first picture row; exhaustively check a
 // complete 800x525 scan, including sync widths and blanking.
 unsigned bright=0;
 for(unsigned y=0;y<525;y++)for(unsigned x=0;x<800;x++){
  pixel();bool on=x>=64&&x<576&&y>=69&&y<411&&pattern(x-64,y-69);
  if(t.hsync!=!(x>=656&&x<752)||t.vsync!=!(y>=490&&y<492)||t.de!=(x<640&&y<480)||t.gray!=(on?15:0)){
   std::cerr<<"pixel mismatch "<<x<<","<<y<<" gray="<<unsigned(t.gray)<<" expected="<<on<<"\n";return 1;
  }bright+=on;
 }
 t.pixel_reset=1;pixel();if(t.gray)throw std::runtime_error("reset not blank");
 std::cout<<"PASS VGA: 420000 positions, 175104 source pixels, sync/blanking/reset, lit="<<bright<<"\n";
}
