// Persistent RTL server derived from JMR's stdin/stdout simulation-server pattern.
#include <iostream>
#include <fstream>
#include <sstream>
#include <algorithm>
#include <memory>
#include <filesystem>
#include "Vmac128_top.h"
#include "Vmac128_top___024root.h"
#include "verilated.h"
#include "sd_card.h"
#include "Vmac128_top_floppy.h"
static std::unique_ptr<Vmac128_top> t;
static bool writable=false;static std::string disk_path;static unsigned long flushed_writes=0;
static SdCard sd; static uint64_t cycles=0,frames=0;
static FILE *scc_trace=nullptr; static unsigned scc_trace_count=0;
static FILE *trace=nullptr; static bool prev_as=true; static unsigned trace_count=0;
static unsigned char fb[512*342];static bool ph=false,pv=false;static int x=0,y=0;
void tick(){
 t->clk_sys=0;t->eval();t->clk_sys=1;t->eval();uint8_t b=1;sd.step(t->sd_cs_n,t->sd_sck,t->sd_mosi,&b);t->sd_miso=b;
 if(t->_vblank&&!pv){y=0;frames++;} if(t->_hblank&&!ph)x=0;
 if(t->_vblank&&t->_hblank){if(x>=4&&x<516&&y>=0&&y<684)fb[(y/2)*512+x-4]=t->pixelOut?255:0;x++;}
 if(!t->_hblank&&ph&&t->_vblank)y++;
 if(trace && t->debug_as && !prev_as && t->cpuAddr>=0xd00000 && t->cpuAddr<0xe00000 && t->debug_rw && trace_count<20000 && cycles>120000000){fprintf(trace,"%llu %06x %04x pc=%04x%04x\n",(unsigned long long)cycles,t->cpuAddr,t->debug_din,t->rootp->mac128_top__DOT__fx68k__DOT__excUnit__DOT__PcH,t->rootp->mac128_top__DOT__fx68k__DOT__excUnit__DOT__PcL);trace_count++;}
 if(scc_trace && t->debug_as && !prev_as && t->cpuAddr>=0x800000 && t->cpuAddr<0xc00000 && scc_trace_count<1000000){
  fprintf(scc_trace,"%llu %c %06x in=%04x out=%04x pc=%04x%04x reg=%u rr0a=%02x rr0b=%02x wr1a=%02x wr1b=%02x\n",(unsigned long long)cycles,t->debug_rw?'R':'W',t->cpuAddr,t->debug_din,t->cpuDataOut,
   t->rootp->mac128_top__DOT__fx68k__DOT__excUnit__DOT__PcH,t->rootp->mac128_top__DOT__fx68k__DOT__excUnit__DOT__PcL,
   unsigned(t->rootp->mac128_top__DOT__dc0__DOT__s__DOT__rindex),
   unsigned(t->rootp->mac128_top__DOT__dc0__DOT__s__DOT__rr0_a),unsigned(t->rootp->mac128_top__DOT__dc0__DOT__s__DOT__rr0_b),
   unsigned(t->rootp->mac128_top__DOT__dc0__DOT__s__DOT__wr1_a),unsigned(t->rootp->mac128_top__DOT__dc0__DOT__s__DOT__wr1_b));scc_trace_count++;
 }
 prev_as=t->debug_as;ph=t->_hblank;pv=t->_vblank;cycles++;
}
void run(uint64_t n){for(uint64_t i=0;i<n;i++)tick();}
void reset(){t.reset(new Vmac128_top);t->media_cmd=0;t->media_drive=0;t->media_index=0;t->catalog_index=0;t->write_protect=!writable;t->sd_miso=1;t->reset=1;run(1024);t->reset=0;}
void save(const std::string&p){std::ofstream f(p,std::ios::binary);f<<"P5\n512 342\n255\n";f.write((char*)fb,sizeof(fb));}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);if(argc<2){std::cerr<<"usage: mac_sim disk.dsk\n";return 2;}
 disk_path=argv[1];writable=argc>2 && std::string(argv[2])=="--writable";
 std::ifstream f(argv[1],std::ios::binary);sd.image.assign(std::istreambuf_iterator<char>(f),{});
#ifdef MAC_FAT32_CARD
 if(sd.image.size()<1024*1024 || sd.image.size()%512 || sd.image[510]!=0x55 || sd.image[511]!=0xaa){std::cerr<<"Expected MBR FAT32 card image\n";return 2;}
#else
 if(sd.image.size()!=409600){std::cerr<<"Expected raw 400KiB floppy\n";return 2;}
#endif
 if(std::getenv("MAC_TRACE_SCC")){scc_trace=fopen(std::getenv("MAC_TRACE_SCC"),"w");if(!scc_trace)return 4;setvbuf(scc_trace,nullptr,_IOLBF,0);}
 sd.present=true;if(std::getenv("MAC_TRACE")){trace=fopen(std::getenv("MAC_TRACE"),"w");setvbuf(trace,nullptr,_IOLBF,0);}reset();
 std::string line;while(std::getline(std::cin,line)){std::istringstream in(line);std::string cmd;in>>cmd;
 if(cmd=="RUN"){uint64_t n;in>>n;run(n);
 if(writable && sd.writes!=flushed_writes && sd.rx_mode==0){
  std::string tmp=disk_path+".pending";std::ofstream out(tmp,std::ios::binary|std::ios::trunc);
  out.write((char*)sd.image.data(),sd.image.size());out.close();
  if(!out){std::cerr<<"Working image write failed\n";return 3;}
  std::filesystem::rename(tmp,disk_path);flushed_writes=sd.writes;
 }
 std::cout<<"OK\n";}
 else if(cmd=="STATUS"){
 if(trace){FILE*f=fopen("debug-ram.bin","wb");for(unsigned i=0;i<65536;i++){unsigned w=t->rootp->mac128_top__DOT__ram128__DOT__ram[i];fputc(w>>8,f);fputc(w&255,f);}fclose(f);}
std::cout<<"STATUS cycles="<<cycles<<" frames="<<frames<<" addr="<<std::hex<<t->cpuAddr<<std::dec<<" pc="<<std::hex<<t->rootp->mac128_top__DOT__fx68k__DOT__excUnit__DOT__PcH<<":"<<t->rootp->mac128_top__DOT__fx68k__DOT__excUnit__DOT__PcL<<std::dec<<" halted_n="<<unsigned(t->cpu_halted)<<" track="<<unsigned(t->cache_track)<<" ready="<<unsigned(t->cache_ready)<<" sd="<<unsigned(t->storage_status)<<" reads="<<sd.reads<<" writes="<<sd.writes<<" fills="<<t->cache_fills<<" core_menu="<<unsigned(t->core_menu)<<" motor="<<unsigned(t->diskMotor);
#ifdef MAC_FAT32_CARD
std::cout<<" drive0="<<(t->media_inserted&1 ? unsigned(t->rootp->mac128_top__DOT__cache__DOT__fat_card__DOT__sd__DOT__drive_index[0]) : 255)
 <<" drive1="<<(t->media_inserted&2 ? unsigned(t->rootp->mac128_top__DOT__cache__DOT__fat_card__DOT__sd__DOT__drive_index[1]) : 255)
 <<" cursor_x="<<unsigned(t->rootp->mac128_top__DOT__cursor_x)<<" cursor_y="<<unsigned(t->rootp->mac128_top__DOT__cursor_y);
#endif
std::cout<<"\n";}
 else if(cmd=="PEEK"){unsigned a,n;in>>std::hex>>a>>n;std::cout<<"DATA ";for(unsigned i=0;i<n;i++){unsigned addr=(a+i)&131071;unsigned w=t->rootp->mac128_top__DOT__ram128__DOT__ram[addr>>1];std::cout<<std::hex<<((w>>((addr&1)?0:8))&255)<<" ";}std::cout<<std::dec<<"\n";}
 else if(cmd=="FRAME"){std::string p;in>>p;save(p);std::cout<<"OK\n";}
 else if(cmd=="MOUSE"){int dx,dy,b;in>>dx>>dy>>b;dy=-dy;unsigned flags=8|(b?1:0)|(dx<0?16:0)|(dy<0?32:0);t->ps2_mouse=((t->ps2_mouse^(1<<24))&(1<<24))|flags|((dx&255)<<8)|((dy&255)<<16);std::cout<<"OK\n";}
 else if(cmd=="KEY"){unsigned code,down;in>>code>>down;t->ps2_key=((t->ps2_key^(1<<10))&(1<<10))|((down&1)<<9)|(code&511);std::cout<<"OK\n";}
 else if(cmd=="CATALOG"){
  std::cout<<"DISKS "<<unsigned(t->catalog_count)<<" "<<unsigned(t->catalog_overflow)<<" "<<unsigned(t->media_inserted);
  for(unsigned i=0;i<t->catalog_count;i++){
   t->catalog_index=i;t->eval();std::cout<<" ";
   static const char hex[]="0123456789abcdef";
   for(int j=10;j>=0;j--){unsigned b=(t->catalog_name[j/4]>>((j%4)*8))&255;std::cout<<hex[b>>4]<<hex[b&15];}
  }
  t->catalog_index=0;t->eval();std::cout<<"\n";
 }
 else if(cmd=="INSERT" || cmd=="RESCAN"){
#ifdef MAC_FAT32_CARD
  unsigned index=0,drive=0;
  if(cmd=="INSERT")in>>index>>drive;
  if((cmd=="INSERT" && !in) || index>=t->catalog_count || drive>1)std::cout<<"ERROR invalid disk selection\n";
  else {
   t->media_drive=drive;t->media_index=index;t->media_cmd=cmd=="RESCAN"?1:2;t->eval();
   if(!t->media_ready)std::cout<<"BUSY eject target disk and wait for motor/write completion\n";
   else {tick();std::cout<<"OK\n";}
   t->media_cmd=0;t->eval();
  }
#else
  std::cout<<"ERROR disk selection requires FAT32 simulator\n";
#endif
 }
 else if(cmd=="RESET"){reset();std::cout<<"OK\n";}
 else if(cmd=="QUIT")break;else std::cout<<"ERROR unknown command\n";std::cout.flush();
 }
}
