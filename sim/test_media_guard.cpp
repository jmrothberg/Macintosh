#include "Vmac_media_guard.h"
#include <cstdio>
#include <cstdlib>
static void require(bool ok,const char* message){if(!ok){std::fprintf(stderr,"FAIL: %s\n",message);std::exit(1);}}
int main(){
 Vmac_media_guard d;
 d.enabled=1;d.command=2;d.target_drive=1;d.motor=1;d.inserted=1;d.ejecting=0;d.eval();
 const bool legacy=(d.motor==0)&&!(d.inserted&2)&&!(d.ejecting&2);
 require(!legacy,"fixture must reproduce old both-motor rejection");
 require(d.allowed,"empty stopped external drive must insert while boot motor runs");
 d.target_drive=0;d.motor=2;d.inserted=2;d.eval();
 require(d.allowed,"symmetric internal insertion while external motor runs");
 unsigned checks=0;
 for(unsigned enabled=0;enabled<2;++enabled)
 for(unsigned command=0;command<4;++command)
 for(unsigned drive=0;drive<2;++drive)
 for(unsigned motor=0;motor<4;++motor)
 for(unsigned inserted=0;inserted<4;++inserted)
 for(unsigned ejecting=0;ejecting<4;++ejecting){
  d.enabled=enabled;d.command=command;d.target_drive=drive;d.motor=motor;d.inserted=inserted;d.ejecting=ejecting;d.eval();
  const unsigned mask=command==1?3:1u<<drive;
  const bool expected=enabled&&((motor|inserted|ejecting)&mask)==0;
  require(bool(d.allowed)==expected,"exhaustive motor/insert/eject safety table");++checks;
 }
 d.enabled=1;d.command=2;d.target_drive=1;d.motor=1;d.inserted=1;d.ejecting=2;d.eval();
 require(!d.allowed,"target eject timer must finish before insertion");
 d.ejecting=0;d.eval();require(d.allowed,"target becomes eligible after timer clears");
 d.command=1;d.eval();require(!d.allowed,"rescan must reject mounted running boot disk");
 d.motor=0;d.inserted=0;d.ejecting=1;d.eval();require(!d.allowed,"rescan waits for either eject timer");
 d.ejecting=0;d.eval();require(d.allowed,"rescan accepts both empty stopped settled drives");
 std::printf("PASS media guard: old defect reproduced; %u exhaustive cases and timer/rescan transitions\n",checks);
}
