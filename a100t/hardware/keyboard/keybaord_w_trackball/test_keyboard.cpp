#include "Vmac_keyboard_trackball.h"
#include "verilated.h"
#include <vector>
#include <cstdio>
#include <cstdlib>
Vmac_keyboard_trackball t;std::vector<int> events;
void tick(int n=1){while(n--){t.clk=0;t.eval();bool take=t.key_valid&&t.key_ready;int e=t.key_event;t.clk=1;t.eval();if(take)events.push_back(e);}}
void byte(int v,bool stop=true){t.rx=0;tick(34);for(int i=0;i<8;i++){t.rx=(v>>i)&1;tick(34);}t.rx=stop;tick(34);t.rx=1;}
void report(int mods,std::vector<int> keys={}){byte(0x57);byte(0xab);byte(1);byte(mods);byte(0);for(int i=0;i<6;i++)byte(i<(int)keys.size()?keys[i]:0);}
void check(std::vector<int> wanted,const char* name){tick(5000);if(events!=wanted){fprintf(stderr,"FAIL %s:",name);for(int e:events)fprintf(stderr," %03x",e);fprintf(stderr,"\n");exit(1);}events.clear();}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);t.reset=1;t.rx=1;t.key_ready=1;tick(10);t.reset=0;
report(0,{4});check({0x21c},"A press");report(0,{4});check({},"hold no repeat");report(0);check({0x01c},"A release");
report(2,{4,5});check({0x212,0x21c,0x232},"shift before letters");report(0);check({0x01c,0x032,0x012},"letters released before modifier");
report(2);check({0x212},"left shift");report(0x22);check({},"both shifts aggregate");report(0x20);check({},"one shift remains held");report(0);check({0x012},"last shift released");
report(4,{20});check({0x211,0x215},"Command Q");report(0);check({0x15,0x11},"Command Q release");
t.key_ready=0;report(0,{4});report(0);tick(100);if(!events.empty()){puts("FAIL backpressure");return 1;}t.key_ready=1;check({0x21c,0x1c},"queued press/release");
report(0,{4});check({0x21c},"pre rollover");report(0,{1,1,1,1,1,1});check({},"rollover preserves state");if(!t.fault)return 2;report(0);check({0x1c},"recover rollover");
byte(0x57);byte(0xab);byte(1);byte(2);tick(81000);report(0,{5});check({0x232},"partial timeout resync");report(0);check({0x32},"release after timeout");
byte(0x57,false);tick(1000);report(0,{6});check({0x221},"framing recovery");report(0);check({0x21},"final release");
report(0,{4});check({0x21c},"before overflow");t.key_ready=0;
for(int i=0;i<70;i++)report(0);t.key_ready=1;check({0x1c},"overflow fail-safe release");
puts("PASS keyboard: UART reports, chords, duplicate reports, both shifts, backpressure, rollover, timeout, framing recovery");}
