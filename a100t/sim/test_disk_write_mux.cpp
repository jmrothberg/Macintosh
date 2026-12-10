#include "Vmac_disk_write_mux.h"
#include <cstdio>
#include <cstdlib>
static Vmac_disk_write_mux d;
static unsigned checks=0;
static void require(bool b,const char*s){++checks;if(!b){std::fprintf(stderr,"FAIL: %s\n",s);std::exit(1);}}
static void tick(){d.clk=0;d.eval();d.clk=1;d.eval();}
static void reset(){d.reset=1;d.req0=d.req1=d.cache_ack=0;tick();require(!d.cache_req&&!d.ack0&&!d.ack1,"reset suppresses requests/acks");d.reset=0;tick();}
static void request(unsigned owner,unsigned word,unsigned sector){
 if(owner){d.req1=1;d.addr1=sector*512+word*2;d.data1=0x8000+word;}
 else {d.req0=1;d.addr0=sector*512+word*2;d.data0=0x4000+word;}d.eval();
}
static void drop(unsigned owner){if(owner)d.req1=0;else d.req0=0;d.eval();}
static void sector(unsigned owner,unsigned number,bool rival){
 for(unsigned word=0;word<256;++word){
  request(owner,word,number);
  for(unsigned wait=0;!d.cache_req&&wait<5;++wait)tick();
  require(d.cache_req&&d.cache_drive==owner,"sector retains owner");
  require(d.cache_addr==number*512+word*2,"address belongs to owner");
  require(d.cache_data==(owner?0x8000:0x4000)+word,"data belongs to owner");
  if(rival&&word==17)request(!owner,0,number+1);
  for(unsigned delay=0;delay<(word==255?1000u:3u);++delay){
   d.read_drive=delay&1;d.eval();
   require(d.cache_drive==owner&&d.cache_req,"read switch cannot steal pending write");
   require(!d.ack0&&!d.ack1,"no premature ack");tick();
  }
  d.cache_ack=1;d.eval();
  require(bool(d.ack0)==!owner&&bool(d.ack1)==bool(owner),"ack routed exclusively to original owner");
  tick();d.cache_ack=0;d.eval();
  // Hold the producer request high after ACK, including final word: never repeat.
  for(unsigned delay=0;delay<4;++delay){require(!d.cache_req&&!d.ack0&&!d.ack1,"acked word suppressed until producer drop");tick();}
  drop(owner);tick();
 }
}
int main(){
 reset();d.read_drive=0;sector(0,3,true); // Drive1 pending since word17.
 sector(1,4,true); // Drive0 pending while drive1 owns the entire sector.
 sector(0,5,false);tick();require(!d.cache_req,"completed sector releases bus");
 // Consecutive sectors from the same drive and reverse initial ownership.
 sector(1,6,false);sector(1,7,false);
 reset();d.read_drive=1;request(0,0,8);request(1,0,9);tick();
 require(d.cache_drive==1&&d.cache_req,"simultaneous requests use read drive only at arbitration");
 d.read_drive=0;tick();require(d.cache_drive==1,"winner stays locked");
 d.reset=1;d.eval();require(!d.cache_req&&!d.ack0&&!d.ack1,"reset cancels in-flight pending request");tick();
 d.req0=d.req1=0;d.reset=0;tick();sector(0,10,false);
 std::printf("PASS write mux: %u checks; partial/final read switches, delayed ACK, pending rival, consecutive sectors, reset\n",checks);
}
