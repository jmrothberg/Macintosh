#include "Vmac_disk_menu.h"
#include <verilated.h>
#include <cassert>
#include <fstream>
#include <vector>
#include <string>
#include <cstdio>
Vmac_disk_menu d;std::vector<unsigned char> guest(512*342,255),screen(512*342);
bool boot_names=false;
int name_mode=0;
void label(){
 int index=d.catalog_index;
 d.catalog_mounted=index==0?1:0;
 d.catalog_boot=name_mode==3 ? index==3 : name_mode ? (index==3||index==7||index==9||index==10) : (boot_names && index==3);
 std::string text;
 if(!name_mode) text=index==0?"Write & Paint":"Game "+std::to_string(index);
 else if(name_mode==3 && index==12) text="Save Games";
 else if(index==3) text=name_mode==2?"Shadowgate":"Shadowgate 1";
 else if(index==5) text="Shadowgate 2";
 else if(index==7) text="Dark Castle";
 else if(index==8) text="Dark Castle 2";
 else if(index==9) text="Fokker Triplane";
 else if(index==10) text="Save Games";
 else text="Game "+std::to_string(index);
 for(int w=0;w<7;w++)d.catalog_label[w]=0;
 for(unsigned i=0;i<text.size();i++){unsigned bit=208-i*8;d.catalog_label[bit/32]|=unsigned((unsigned char)text[i])<<(bit%32);}
 d.catalog_label_length=text.size();
}
void tick(int n=1){while(n--){label();d.clk=0;d.eval();d.clk=1;d.eval();}}
void wait_cmd(){for(int i=0;i<90 && !d.media_cmd;i++) tick(); assert(d.media_cmd);}
void ack(){d.media_ready=1;tick();assert(!d.media_cmd);d.media_ready=0;d.media_done=1;tick();d.media_done=0;}
void frame(bool real=true){d.vactive=1;for(int y=0;y<684;y++){d.hactive=1;for(int x=0;x<520;x++){d.raw_pixel=real && x>=4&&x<516 ? guest[(y/2)*512+x-4]>127 : 0;d.clk=0;d.eval();if(x>=4&&x<516)screen[(y/2)*512+x-4]=d.pixel?255:0;tick();}d.hactive=0;tick(4);}d.vactive=0;tick(4);}
void mouse(int x,int y,bool down,int dx=0,int dy=0){d.cursor_x=x;d.cursor_y=y;d.mouse_in=((d.mouse_in^(1<<24))&(1<<24))|((dy&255)<<16)|((dx&255)<<8)|8|(down?1:0);tick(3);}
void click(int x,int y){mouse(x,y,true);assert(!(d.filtered_mouse&1));mouse(x,y,false);}
void save(const char*path){std::ofstream f(path,std::ios::binary);f<<"P5\n512 342\n255\n";f.write((char*)screen.data(),screen.size());}
int main(int argc,char**argv){assert(argc>=2);std::ifstream f(argv[1],std::ios::binary);f.read((char*)guest.data(),guest.size());assert(f.gcount()==(int)guest.size());d.reset=1;tick(5);d.reset=0;d.catalog_count=14;d.media_inserted=1;tick(20);frame();frame();assert(d.menu_present);click(410,9);assert(d.screen_open&&!d.menu_open);click(400,50);assert(d.screen_wide&&!d.screen_open);click(410,9);click(400,30);assert(!d.screen_wide&&!d.screen_open);click(470,9);assert(d.menu_open);mouse(300,30,false,7,2);assert(((d.filtered_mouse>>8)&65535)==0x0207);tick(700000);frame();save("/tmp/mac-native-disk-menu.pgm");
 for(int y=0;y<342;y++)for(int x=0;x<512;x++)if(!(x>=388&&x<506&&y<19)&&!(x>=268&&x<508&&y>=20&&y<324))assert(screen[y*512+x]==guest[y*512+x]);
 click(300,30);assert(!d.media_cmd);click(300,50);assert(d.media_cmd==2 && d.media_index==1 && d.media_drive==1 && !d.media_boot);tick(20);assert(d.media_cmd==2);d.media_ready=1;tick();assert(!d.media_cmd);d.media_ready=0;d.media_done=1;tick();d.media_done=0;assert(!d.menu_open);
 // The file after a boot disk is mounted on drive 1, then the boot disk restarts drive 0.
 boot_names=true;click(470,9);tick(30);click(300,90);wait_cmd();assert(d.media_cmd==2 && d.media_index==4 && d.media_drive==1 && !d.media_boot);ack();wait_cmd();assert(d.media_cmd==2 && d.media_index==3 && d.media_drive==0 && d.media_boot);ack();boot_names=false;
 // The next startup disk is not a partner, so this boot leaves drive 1 alone.
 name_mode=1;click(470,9);tick(40);click(300,210);wait_cmd();assert(d.media_cmd==2 && d.media_index==9 && d.media_drive==0 && d.media_boot);ack();
 name_mode=0;
 click(470,9);d.media_inserted=3;click(300,30);assert(!d.media_cmd && d.menu_open);d.media_inserted=1;click(450,272);tick(20);click(300,30);assert(d.media_cmd==2 && d.media_index==12);d.media_ready=1;tick();d.media_ready=0;d.media_done=1;tick();d.media_done=0;
 click(470,9);click(300,290);assert(!d.menu_open);tick(700000);frame();save("/tmp/mac-native-menu-help.pgm");
 std::vector<std::vector<unsigned char>> pages;
 mouse(200,330,false);frame();pages.push_back(screen);
 for(int i=1;i<5;i++){click(435,290);tick(1000000);mouse(200,330,false);frame();assert(screen!=pages.back());pages.push_back(screen);save(("/tmp/mac-native-menu-help-page"+std::to_string(i+1)+".pgm").c_str());}
 click(435,290);tick(1000000);mouse(200,330,false);frame();assert(screen==pages[4]);
 for(int i=3;i>=0;i--){click(80,290);tick(1000000);mouse(200,330,false);frame();assert(screen==pages[i]);}
 click(80,290);tick(1000000);mouse(200,330,false);frame();assert(screen==pages[0]);
 click(46,55);
 // A one-page catalog has no misleading Previous/Next row.
 d.catalog_count=8;click(470,9);tick(700000);mouse(200,320,false);frame();
 for(int y=262;y<280;y++)for(int x=278;x<500;x++)assert(screen[y*512+x]==255);
 click(470,9);
 // The last row is Restart Write & Paint. It asks for a reset and issues no disk command.
 click(470,9);click(300,312);assert(d.restart && !d.media_cmd);d.reset=1;tick(2);d.reset=0;tick(20);assert(!d.restart);
 frame(false);frame(false);frame(false);assert(!d.menu_present);mouse(410,9,true);assert(d.filtered_mouse&1);mouse(410,9,false);mouse(470,9,true);assert(d.filtered_mouse&1);mouse(470,9,false);
 // Esc opens Disks with no menu bar. A pick goes in the empty drive and closes it.
 d.menu_key=1;tick();d.menu_key=0;tick();assert(d.menu_open);frame(false);assert(screen[318*512+300]==255);
 d.media_inserted=1;click(300,50);assert(d.media_cmd==2 && d.media_drive==1);ack();tick(2);frame(false);assert(!d.menu_open && screen[318*512+300]==0);
 d.menu_key=1;tick();d.menu_key=0;tick();assert(d.menu_open);d.menu_key=1;tick();d.menu_key=0;tick();assert(!d.menu_open);
 // Ink where Screen would sit is an application menu. Disks stays in the last
 // position. Screen is not drawn, and its click is left for the game.
 {std::vector<unsigned char> saved=guest;for(int y=7;y<=12;y++)for(int x=420;x<450;x++)guest[y*512+x]=0;frame();frame();frame();assert(d.menu_present);for(int y=7;y<=12;y++)for(int x=420;x<448;x++)assert(screen[y*512+x]==0);mouse(410,9,true);assert(d.filtered_mouse&1);assert(!d.screen_open);mouse(410,9,false);guest.swap(saved);frame();frame();assert(d.menu_present);}
 // Recognize both genuine text regions and render only the shared190x95 logo.
 std::ifstream af(argv[2],std::ios::binary);af.read((char*)guest.data(),guest.size());
 std::vector<unsigned char> logo(190*95);std::ifstream lf(argv[3],std::ios::binary);lf.read((char*)logo.data(),logo.size());
 mouse(10,250,false);frame();frame();frame();
 for(int y=0;y<342;y++)for(int x=0;x<512;x++){
  if(x>=161&&x<351&&y>=91&&y<186)assert(screen[y*512+x]==logo[(y-91)*190+x-161]);
  else if(!(x>=388&&x<506&&y<19))assert(screen[y*512+x]==guest[y*512+x]);
 }
 save("/tmp/mac-native-about.pgm");
 // Guest pointer remains visible above the decoration.
 mouse(200,120,false);frame();assert(screen[120*512+200]==0);assert(screen[119*512+199]==255);
 // More than the permitted signature mismatches removes the overlay.
 mouse(10,250,false);for(int x=171;x<191;x++)guest[70*512+x]^=255;
 frame();frame();for(int y=91;y<186;y++)for(int x=161;x<351;x++)assert(screen[y*512+x]==guest[y*512+x]);
 // Two-disk game: Eject on drive 2 brings Save Games, and Eject again brings disk 2 back.
 {name_mode=3;d.catalog_count=14;d.media_inserted=1;frame();frame();click(470,9);tick(40);click(300,90);
  wait_cmd();assert(d.media_index==4 && d.media_drive==1 && !d.media_boot);ack();
  wait_cmd();assert(d.media_index==3 && d.media_drive==0 && d.media_boot);ack();
  frame(false);frame(false);frame(false);
  d.media_inserted=3;tick(2);d.media_inserted=1;
  for(int i=0;i<17000000 && !d.media_cmd;i++)tick();
  assert(d.media_cmd==2 && d.media_index==12 && d.media_drive==1 && !d.media_boot);ack();
  d.media_inserted=3;tick(2);d.media_inserted=1;
  for(int i=0;i<17000000 && !d.media_cmd;i++)tick();
  assert(d.media_cmd==2 && d.media_index==4 && d.media_drive==1);ack();name_mode=0;}
 puts("PASS genuine raster detection, exact-font rendering, input isolation/motion, pagination, occupied refusal, ready/done handshake, help/restart, fullscreen hiding, Esc panel, drive 2 swap");}
