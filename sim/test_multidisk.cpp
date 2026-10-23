// Shared track-cache acceptance against a real FAT32 fixture from make_sim_card.py.
#include "Vtrack_cache.h"
#include "verilated.h"
#include "sd_card.h"
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <algorithm>
static Vtrack_cache t;static SdCard sd;static unsigned long long cycles;
static void tick(){t.clk=0;t.eval();t.clk=1;t.eval();uint8_t b=1;sd.step(t.sd_cs_n,t.sd_sck,t.sd_mosi,&b);t.sd_miso=b;t.eval();cycles++;}
static void require(bool b,const char*s){if(!b)throw std::runtime_error(s);}
static std::vector<uint8_t> load(const char*p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
static void ready(){t.eval();auto start=cycles;while(!t.ready && cycles-start<100000000)tick();require(t.ready,"cache did not become ready");}
static void check(const std::vector<uint8_t>& expected){ready();for(unsigned i=0;i<6144;i++){t.addr=i;tick();tick();if(t.data!=expected[i]){std::cerr<<"drive="<<unsigned(t.drive)<<" offset="<<i<<" got="<<unsigned(t.data)<<" expected="<<unsigned(expected[i])<<" cycles="<<cycles<<"\n";throw std::runtime_error("drive cache data mismatch");}}}
static unsigned le16(size_t p){return sd.image[p]|unsigned(sd.image[p+1])<<8;}
static unsigned le32(size_t p){return le16(p)|le16(p+2)<<16;}
int main(int argc,char**argv){
 Verilated::commandArgs(argc,argv);require(argc==4,"usage: test card boot game");
 sd.image=load(argv[1]);auto boot=load(argv[2]),game=load(argv[3]);sd.present=true;
 t.reset=1;t.sd_miso=1;t.drive=0;t.wr_drive=0;t.media_cmd=0;t.catalog_index=0;t.wr_req=0;t.track=0;t.addr=0;
 for(int i=0;i<10;i++)tick();t.reset=0;check(boot);
 require(t.catalog_count==2,"wrong card catalog");
 // Empty external-drive probe must neither issue a bad read nor poison BOOT.
 t.drive=1;for(unsigned i=0;i<50000;i++)tick();require(!(t.status&4),"empty drive poisoned boot");require(!t.ready,"empty drive reported ready");
 t.drive=0;check(boot);
 // Mounting the empty external drive must preserve the live BOOT stream.
 while(!t.media_ready)tick();t.media_drive=1;t.media_index=1;t.media_cmd=2;tick();t.media_cmd=0;
 auto start=cycles;
 // A save starts AFTER mapping was accepted. It must preempt the long FAT
 // walk, commit within one sector interval, and then allow insertion to retry.
 unsigned part=le32(454),bp=part*512,cs=sd.image[bp+13];
 unsigned db=part+le16(bp+14)+sd.image[bp+16]*le32(bp+36);
 unsigned rt=db+(le32(bp+44)-2)*cs,bc=0;
 for(unsigned o=0;o<512;o+=32){size_t e=size_t(rt)*512+o;if(std::equal(sd.image.begin()+e,sd.image.begin()+e+11,"BOOT    DSK"))bc=le16(e+26)|(le16(e+20)<<16);}
 require(bc>=2,"boot fixture entry missing");
 size_t boot_physical=size_t(db+(bc-2)*cs+5)*512;
 auto saved=sd.image;
 unsigned attempt=0;unsigned long long max_ack=0;
 for(unsigned delay:{0u,5000u,40000u}){
 for(unsigned i=0;i<delay;i++){tick();require(t.ready,"unrelated mount interrupted boot cache");require(!t.media_done,"mount completed before retry fixture");}
 for(unsigned word=0;word<256;word++){
  unsigned value=(0xb000+attempt*0x100)|word;t.wr_addr=5*512+word*2;t.wr_data=value;t.wr_req=1;
  auto ws=cycles;do{tick();require(t.ready,"save during mount interrupted boot cache");}
  while(!t.wr_ack && cycles-ws<250000);
  require(t.wr_ack,"save stranded behind FAT mapping");
  max_ack=std::max(max_ack,cycles-ws);
  t.wr_req=0;tick();saved[boot_physical+word*2]=value>>8;saved[boot_physical+word*2+1]=value;
  boot[5*512+word*2]=value>>8;boot[5*512+word*2+1]=value;
 }
 require(sd.image==saved,"concurrent save altered another image or metadata");
 attempt++;
 }
 std::cout<<"PASS three writes preempt/retry insertion; maximum word ACK cycles="<<max_ack<<"\n";
 start=cycles;while(!t.media_done && cycles-start<100000000){tick();require(t.ready,"retried mount interrupted boot cache");}
 require(t.media_done&&!(t.status&4),"second disk mount/retry failed");tick();
 t.drive=1;check(game);t.drive=0;check(boot);t.drive=1;check(game);
 auto before=sd.image;
 unsigned partition=le32(454),b=partition*512,spc=sd.image[b+13];
 unsigned data=partition+le16(b+14)+sd.image[b+16]*le32(b+36);
 unsigned root=data+(le32(b+44)-2)*spc,first=0;
 for(unsigned o=0;o<512;o+=32){size_t e=size_t(root)*512+o;if(std::equal(sd.image.begin()+e,sd.image.begin()+e+11,"DISK0001DSK"))first=le16(e+26)|(le16(e+20)<<16);}
 require(first>=2,"game fixture entry missing");size_t physical=size_t(data+(first-2)*spc+5)*512;
 // A sector committer owns its drive even if the CPU selects the other disk.
 t.wr_drive=1;
 for(unsigned word=0;word<256;word++){
  if(word==128)t.drive=0;
  unsigned value=0xa000|word;t.wr_addr=5*512+word*2;t.wr_data=value;t.wr_req=1;
  start=cycles;do{tick();}while(!t.wr_ack && cycles-start<1000000);require(t.wr_ack,"sector word not acknowledged");
  t.wr_req=0;tick();before[physical+word*2]=value>>8;before[physical+word*2+1]=value;
  game[5*512+word*2]=value>>8;game[5*512+word*2+1]=value;
 }
 require(sd.image==before,"write changed another disk or FAT metadata");t.drive=1;check(game);t.drive=0;check(boot);
 // Eject/unmap and reinsert external disk while BOOT remains selected.
 for(unsigned command:{3u,2u}){
  while(!t.media_ready)tick();t.media_drive=1;t.media_index=1;t.media_cmd=command;tick();t.media_cmd=0;
  start=cycles;while(!t.media_done && cycles-start<100000000){tick();require(t.ready,"external exchange interrupted boot cache");}
  require(t.media_done&&!(t.status&4),"external exchange failed");tick();check(boot);
 }
 t.drive=1;check(game);
 std::cout<<"PASS two-drive track cache: concurrent save preempts mapping, live-cache-preserving unmap/reinsert, empty probe, mount, switching, sector save, cache readback and other-disk isolation; cycles="<<cycles<<"\n";
}
