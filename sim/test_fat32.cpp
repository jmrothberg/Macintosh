#include <iostream>
#include <stdexcept>
#include <algorithm>
#include "Vfat32_image.h"
#include "verilated.h"
#include "sd_card.h"
static Vfat32_image t; static SdCard sd; static uint64_t cycles;
static std::vector<uint8_t> readback(512),payload(512);
static void tick(){t.clk=0;t.eval();t.buf_rdata=payload[t.buf_addr];t.eval();t.clk=1;t.eval();uint8_t b=1;sd.step(t.spi_cs_n,t.spi_sck,t.spi_mosi,&b);t.spi_miso=b;t.eval();if(t.buf_we)readback[t.buf_addr]=t.buf_wdata;cycles++;}
static void require(bool b,const char*s){if(!b)throw std::runtime_error(s);}
static void put16(size_t p,unsigned v){sd.image[p]=v;sd.image[p+1]=v>>8;}
static void put32(size_t p,unsigned v){put16(p,v);put16(p+2,v>>16);}
static unsigned partition=2048,fats=512,reserved=32,data_base,spc;
static void fat(unsigned c,unsigned n){put32(size_t(partition+reserved)*512+c*4,n);put32(size_t(partition+reserved+fats)*512+c*4,n);}
static unsigned filecluster(unsigned n){return 10+n*3;}
static unsigned mapped(unsigned s){return data_base+(filecluster(s/spc)-2)*spc+s%spc;}
static unsigned root_lba(unsigned c){return data_base+(c-2)*spc;}
static void fixture(unsigned cluster_size){
 sd=SdCard();sd.present=true;spc=cluster_size;data_base=partition+reserved+2*fats;
 unsigned total=reserved+2*fats+65525*spc;
 // Sparse physical model extent: BPB describes a valid volume; fixture only
 // allocates the prefix that contains our deliberately fragmented file.
 sd.image.resize(size_t(data_base+(filecluster((799/spc))+2)*spc)*512);
 put16(510,0xaa55);sd.image[450]=0x0c;put32(454,partition);put32(458,total);
 size_t b=size_t(partition)*512;put16(b+11,512);sd.image[b+13]=spc;put16(b+14,reserved);sd.image[b+16]=2;
 put32(b+32,total);put32(b+36,fats);put32(b+44,2);put16(b+510,0xaa55);
 fat(0,0x0ffffff8);fat(1,0x0fffffff);fat(2,5);fat(5,0x0fffffff);
 // Force a chained root search; entries in first cluster are deleted.
 for(unsigned i=0;i<spc*512;i+=32)sd.image[size_t(root_lba(2))*512+i]=0xe5;
 b=size_t(root_lba(5))*512;std::copy_n("BOOT    DSK",11,sd.image.begin()+b);sd.image[b+11]=0x20;
 put16(b+26,filecluster(0));put32(b+28,409600);
 for(unsigned n=0;n<(800+spc-1)/spc;n++)fat(filecluster(n),n+1<(800+spc-1)/spc?filecluster(n+1):0x0fffffff);
 for(unsigned s=0;s<800;s++)for(unsigned j=0;j<512;j++)sd.image[size_t(mapped(s))*512+j]=uint8_t(s*13+j*37+(j>>8));
 t.abort_map=0;t.rst_n=0;t.cmd=0;t.spi_miso=1;for(int i=0;i<10;i++)tick();t.rst_n=1;tick();
}
static bool command(unsigned cmd,unsigned lba=0){t.cmd=cmd;t.lba=lba;tick();t.cmd=0;uint64_t start=cycles;while(!t.ack_done && cycles-start<150000000)tick();require(t.ack_done,"command timeout");bool ok=!(t.status&4);tick();return ok;}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);
 for(unsigned size:{1u,8u,128u}){
 fixture(size);require(command(1),"mount failed");require(t.status&8,"not mounted");
 auto original=sd.image;
 for(unsigned s:{0u,1u,7u,8u,127u,128u,399u,799u}){
  require(command(2,s),"read failed");require(std::equal(readback.begin(),readback.end(),sd.image.begin()+size_t(mapped(s))*512),"mapped read mismatch");
 }
 for(unsigned s:{0u,400u,799u}){
  for(unsigned j=0;j<512;j++)payload[j]=uint8_t(s+j*71);
  require(command(3,s),"write failed");std::copy(payload.begin(),payload.end(),original.begin()+size_t(mapped(s))*512);
  require(sd.image==original,"write corrupted metadata or neighbour");
  require(command(2,s),"readback failed");require(readback==payload,"write/readback mismatch");
 }
 require(command(1),"remount failed");require(command(2,799)&&readback==payload,"remount persistence failed");
 auto count=sd.writes;require(!command(3,800),"out-of-range write accepted");require(sd.writes==count,"bad write reached SD");
 std::cout<<"PASS fragmented FAT32 spc="<<size<<" reads/writes/remount, metadata unchanged\n";
 }
 // SD rejection must reach the caller without changing stored bytes. Recovery
 // requires a new mount after the controller invalidates the failed mapping.
 fixture(8);require(command(1),"write-fault fixture mount failed");
 {
  auto original=sd.image;
  std::fill(payload.begin(),payload.end(),0x63);
  setenv("MAC_SD_REJECT_WRITE","1",1);
  require(!command(3,400),"SD write rejection reported success");
  unsetenv("MAC_SD_REJECT_WRITE");
  require(sd.image==original,"rejected SD write changed media");
  require(!(t.status&8),"failed write retained a usable mapping");
  require(command(1)&&command(2,400),"remount after rejected write failed");
  require(std::equal(readback.begin(),readback.end(),original.begin()+size_t(mapped(400))*512),"rejected write survived remount");
  // Abort midway through SPI payload, before card commit. This establishes
  // reset recovery for an incomplete transfer, not physical power-loss safety.
  t.cmd=3;t.lba=400;tick();t.cmd=0;
  uint64_t start=cycles;
  while(!(sd.rx_mode==2 && sd.write_buf.size()>=128) && cycles-start<10000000)tick();
  require(sd.rx_mode==2 && sd.write_buf.size()<512,"reset fixture missed partial write");
  t.rst_n=0;for(int i=0;i<10;i++)tick();t.rst_n=1;tick();
  require(sd.image==original,"partial pre-commit transfer changed media");
  require(command(1)&&command(2,400),"mount after interrupted transfer failed");
  require(std::equal(readback.begin(),readback.end(),original.begin()+size_t(mapped(400))*512),"interrupted transfer changed sector");
  std::cout<<"PASS rejected write and pre-commit reset/remount, media unchanged\n";
 }
 // Physical-card geometry regression: two independent fragmented images,
 // 32 KiB clusters, and all 800 sectors, including the partial last cluster.
 fixture(64);
 {
  constexpr unsigned clusters=13;
  auto external_cluster=[](unsigned n){return 1000+((n*5)%clusters)*3;};
  auto external_lba=[&](unsigned s){return data_base+(external_cluster(s/spc)-2)*spc+s%spc;};
  sd.image.resize(size_t(data_base+1040*spc)*512,0xcc);
  size_t entry=size_t(root_lba(5))*512+32;
  std::copy_n("FRAGMENTDSK",11,sd.image.begin()+entry);sd.image[entry+11]=0x20;
  put16(entry+26,external_cluster(0));put32(entry+28,409600);
  for(unsigned n=0;n<clusters;n++)fat(external_cluster(n),n+1<clusters?external_cluster(n+1):0x0fffffff);
  for(unsigned s=0;s<800;s++)for(unsigned j=0;j<512;j++)
   sd.image[size_t(external_lba(s))*512+j]=uint8_t(0xa9^(s&255)^((s>>8)*53)^(j*29)^(j>>8));
  auto expected=sd.image;
  require(command(1),"SPC64 boot mount failed");
  require(command(4,1025)&&t.image_mounted==3,"SPC64 external fragmented mount failed");
  auto verify_both=[&](){
   for(unsigned s=0;s<800;s++){
    require(command(2,1024+s),"SPC64 external sector read failed");
    require(std::equal(readback.begin(),readback.end(),expected.begin()+size_t(external_lba(s))*512),"SPC64 external sector bytes differ");
    require(command(2,s),"SPC64 retained BOOT sector read failed");
    require(std::equal(readback.begin(),readback.end(),expected.begin()+size_t(mapped(s))*512),"SPC64 retained BOOT map/bytes differ");
   }
  };
  verify_both();
  require(sd.writes==0&&sd.image==expected,"SPC64 read sweep changed card");
  for(unsigned s:{0u,63u,64u,767u,768u,799u}){
   for(unsigned j=0;j<512;j++)payload[j]=uint8_t(s*7+j*19+(s>>8));
   require(command(3,1024+s),"SPC64 external boundary write failed");
   std::copy(payload.begin(),payload.end(),expected.begin()+size_t(external_lba(s))*512);
   require(sd.image==expected,"SPC64 external write changed BOOT, FAT or neighbour");
  }
  require(command(5,1024)&&t.image_mounted==1,"SPC64 external unmount lost BOOT");
  require(command(4,1025)&&t.image_mounted==3,"SPC64 external remount failed");
  verify_both();
  require(sd.image==expected,"SPC64 remount/read changed card");
  std::cout<<"PASS fragmented external SPC64 all800 sectors, interleaved BOOT all800, boundary writes/remount and full-card isolation\n";
 }
 // Discover a second real directory entry and change the active image.
 fixture(8);
 {
  unsigned start=4000;
  size_t b=size_t(root_lba(5))*512+32;
  std::copy_n("GAME    DSK",11,sd.image.begin()+b);sd.image[b+11]=0x20;
  put16(b+26,start);put32(b+28,409600);
  sd.image.resize(size_t(data_base+(start-2)*spc+800)*512,0x5a);
  for(unsigned n=0;n<100;n++)fat(start+n,n==99?0x0fffffff:start+n+1);
  size_t header=size_t(data_base+(start-2)*spc+2)*512;
  sd.image[header]=0xd2;sd.image[header+1]=0xd7;sd.image[header+36]=6;
  std::copy_n("A Game",6,sd.image.begin()+header+37);
  require(command(1),"catalog mount failed");
  require(t.catalog_count==2,"catalog did not discover two images");
  t.catalog_index=1;t.catalog_label_index=1;t.eval();require(t.catalog_label_length==6,"MFS volume label not discovered");
  require(((t.catalog_label[6]>>16)&255)=='A',"incorrect MFS label bytes");
  require(command(4,1025),"select second image failed");
  require(command(2,1024),"second image read failed");
  require(std::all_of(readback.begin(),readback.end(),[](uint8_t b){return b==0x5a;}),"wrong selected image");
  auto original=sd.image;
  std::fill(payload.begin(),payload.end(),0xa7);
  require(command(3,1029),"selected image write failed");
  std::copy(payload.begin(),payload.end(),original.begin()+size_t(data_base+(start-2)*spc+5)*512);
  require(sd.image==original,"selected image write changed another image or metadata");
  // Both mappings coexist; reading the boot disk needs no remount.
  require(command(2,0),"boot image reread failed");
  require(readback[1]==37,"boot image changed");
  // A corrupt candidate cannot discard the already-running BOOT mapping.
  require(command(5,1024),"external unmount failed");
  fat(start+1,start); // cycle after the first cluster
  require(!command(4,1025),"corrupt candidate accepted");
  require(t.image_mounted==1,"candidate failure discarded boot map");
  require(command(2,0) && readback[1]==37,"candidate failure changed boot read");
  fat(start+1,start+2);
  require(command(4,1025),"candidate recovery failed");
  std::cout<<"PASS corrupt insertion preserves BOOT mapping and recovers\n";
  // A rescan sees directory changes, not a compile-time manifest.
  sd.image[b]=0xe5;
  require(command(1)&&t.catalog_count==1,"rescan retained removed image");
  require(!command(4,1),"out of range catalog selection accepted");
  require(command(2,0),"rejected selection destroyed boot mapping");
  require(!command(4,1024),"same writable image mounted in both drives");
  require(command(2,0),"duplicate mount rejection destroyed boot mapping");
  require(command(5,0),"ejected mapping unmount failed");
  require(command(4,1024),"ejected image could not move to other drive");
  require(command(2,1024),"moved image read failed");
  std::cout<<"PASS actual FAT32 catalog discovery, selection, write isolation and rescan\n";
 }
 for(std::string fault:{"mbr","sector-size","spc","small-fat","short-file","cycle","short-chain","root-overlap","missing","overflow","catalog-boot-overflow","readonly"}){
 fixture(8);size_t b=size_t(partition)*512,r=size_t(root_lba(5))*512;
 if(fault=="mbr")put16(510,0);
 if(fault=="sector-size")put16(b+11,1024);
 if(fault=="spc")sd.image[b+13]=3;
 if(fault=="small-fat")put32(b+36,1);
 if(fault=="short-file")put32(r+28,409599);
 if(fault=="cycle")fat(filecluster(1),filecluster(0));
 if(fault=="short-chain")fat(filecluster(1),0x0fffffff);
 if(fault=="root-overlap")fat(filecluster(1),2);
 if(fault=="missing")sd.image[r]='X';
 if(fault=="overflow")put32(458,0xffffffff);
 if(fault=="catalog-boot-overflow"){
  for(unsigned i=0;i<64;i++){
   size_t e=size_t(root_lba(2))*512+i*32;
   std::copy_n("GAME0000DSK",11,sd.image.begin()+e);
   sd.image[e+6]="0123456789ABCDEF"[i>>4];sd.image[e+7]="0123456789ABCDEF"[i&15];
   sd.image[e+11]=0x20;put16(e+26,filecluster(0));put32(e+28,409600);
  }
 }
 if(fault=="readonly")sd.image[r+11]|=1;
 auto original=sd.image;bool ok=command(1);
 if(fault=="readonly"){require(ok && t.image_readonly==1,"readonly attribute not exposed to guest");require(!command(3,0),"readonly write accepted");}
 else require(!ok && !(t.status&8),"malformed card accepted");
 require(sd.writes==0 && sd.image==original,"mount/failure wrote card");
 std::cout<<"PASS reject "<<fault<<"\n";
 }
 std::cout<<"PASS FAT32 SPI suite cycles="<<cycles<<"\n";
}
