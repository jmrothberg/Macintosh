#include "Viwm.h"
#include "verilated.h"
#include <stdexcept>
#include <iostream>
static Viwm t;
static void tick(){t.clk=0;t.eval();t.clk=1;t.eval();}
static void check(bool b,const char*msg){if(!b)throw std::runtime_error(msg);}
static void reg(unsigned n){t.selectIWM=1;t.cpuAddrRegHi=n;for(int i=0;i<4;i++)tick();t.selectIWM=0;for(int i=0;i<4;i++)tick();}
static void control(unsigned address,bool value){
 t.SEL=address&1;reg(address&2?1:0);reg(address&4?3:2);reg(value?5:4);reg(7);reg(6);
}
int main(int argc,char**argv){
 Verilated::commandArgs(argc,argv);t.cep=t.cen=t.cen16=1;t._cpuRW=1;t._cpuLDS=0;t.driveSel=1;
 t.insertDisk=3;t._reset=0;for(int i=0;i<10;i++)tick();t._reset=1;for(int i=0;i<10;i++)tick();
 // Apple SWIM reference, IWM mode: one MotorOn latch, routed by DriveSel.
 // Enable once; selecting external MUST NOT require another register9 access.
 reg(10);reg(9);
 control(4,false);check(t.diskMotor==1,"internal motor command changed external drive");
 control(2,false);check(t.cache_track==1 && t.cache_track_ext==0,"internal step changed external track");
 reg(11);control(4,false);check(t.diskMotor==3,"external motor did not start");
 control(2,false);check(t.cache_track==1 && t.cache_track_ext==1,"external step changed internal track");
 control(4,true);check(t.diskMotor==1,"external stop changed internal motor");
 control(6,true);check(t.diskEject==2,"external eject changed internal disk");
 // Status bit5 represents common MotorOn, regardless of selected drive.
 reg(13);reg(14);check(t.dataOut&0x20,"enabled status bit5 absent");
 reg(10);check(t.dataOut&0x20,"selecting internal lost MotorOn status");
 reg(8);check(!(t.dataOut&0x20),"MotorOff did not clear status bit5");
 reg(11);check(!(t.dataOut&0x20),"disabled latch incorrectly retained external enable");
 control(2,false);check(t.cache_track_ext==1,"disabled external accepted step");
 reg(10);control(2,false);check(t.cache_track==1,"disabled internal accepted step");
 // Common enable is not the Sony drive's independent physical motor register.
 check(t.diskMotor==1,"MotorOff incorrectly stopped physical Sony motor");
 reg(9);control(2,false);check(t.cache_track==2,"reenabling common latch failed");
 reg(8);reg(12);reg(14);check((t.dataOut&255)==255,"disabled data register must read all ones");
 std::cout<<"PASS IWM common MotorOn/DriveSel, status bit5, motor/step/eject isolation\n";
}
