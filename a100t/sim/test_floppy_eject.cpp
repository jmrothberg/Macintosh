#include "Vfloppy_eject_test.h"
#include <stdexcept>
#include <iostream>
static Vfloppy_eject_test t;
static unsigned cycles,words,done_count;
static bool saw_eject;
static unsigned byte(unsigned a){return ((a*37)+(a>>8)*13)&255;}
static void require(bool b,const char*s){if(!b)throw std::runtime_error(s);}
static void tick(){t.clk=0;t.source_data=byte(t.source_addr);t.eval();t.clk=1;t.eval();++cycles;done_count+=t.commit_done;saw_eject|=t.ejected;}
static void run(unsigned eject_word){
 t.reset=1;t.source_next=t.write_req=t.eject_strobe=t.write_ack=0;t.insert_disk=1;
 cycles=words=done_count=0;saw_eject=false;for(int i=0;i<16;i++)tick();t.reset=0;for(int i=0;i<32;i++)tick();
 // Send genuine encoder bytes through the floppy's paced write input.
 for(unsigned n=0;n<10000&&!t.commit_busy;n++){
  t.write_req=1;tick();t.write_req=0;
  require(t.write_busy,"write byte not accepted");
  t.source_next=1;tick();t.source_next=0;
  while(t.write_busy)tick();
  for(int i=0;i<8;i++)tick();
 }
 require(t.commit_busy,"encoded sector did not validate");
 while(words<256&&cycles<10000000){
  while(!t.write_request&&cycles<10000000)tick();
  require(t.write_request,"committer stalled before all words");
  unsigned a=t.write_addr;
  require((a&511)==words*2,"committer word sequence changed");
  require(t.write_data==((byte(a)<<8)|byte(a+1)),"decoder payload changed across eject/reset");
  if(words==eject_word){
   t.eject_strobe=1;for(int i=0;i<12;i++)tick();t.eject_strobe=0;
   for(int i=0;i<12;i++)tick();
   require(saw_eject,"real drive eject strobe did not eject");
   t.insert_disk=0; // Top-level sticky insertion flag follows actual eject.
   for(int i=0;i<1000;i++){tick();require(t.commit_busy&&t.write_request,"eject reset validated sector drain");}
  }
  t.write_ack=1;tick();t.write_ack=0;++words;tick();
 }
 for(int i=0;i<16;i++)tick();
 require(words==256&&done_count==1&&!t.commit_busy,"validated sector did not finish exactly once");
 require(saw_eject,"ejection evidence missing");
 std::cout<<"PASS real floppy eject during word "<<eject_word<<": all256 payload words preserved, durable ACK drained, busy cleared\n";
}
int main(){run(128);run(255);}
