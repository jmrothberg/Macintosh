#include "Vpaired_return_test.h"
#include "sd_card.h"
#include <fstream>
#include <iostream>
#include <stdexcept>

static Vpaired_return_test board;
static SdCard card;
static void tick() {
    board.clk=0; board.eval();
    board.clk=1; board.eval();
    uint8_t miso=1;
    card.step(board.cs_n,board.sck,board.mosi,&miso);
    board.miso=miso;
    if (board.error) throw std::runtime_error("SD error");
}
template<class Predicate>
static void wait_for(Predicate predicate,const char* failure) {
    for (unsigned i=0;i<100000000;++i) {
        tick();
        if (predicate()) return;
    }
    std::cerr<<"inserted="<<unsigned(board.inserted)<<" mapped="<<unsigned(board.mapped)
             <<" indices="<<unsigned(board.index0)<<","<<unsigned(board.index1)
             <<" SD reads="<<card.reads<<" menu="<<unsigned(board.menu_open)<<std::endl;
    throw std::runtime_error(failure);
}
static void click(int x,int y) {
    board.x=x; board.y=y; tick(); tick();
    for (int down : {1,0}) {
        board.button=down;
        board.toggle^=1;
        tick(); tick();
    }
}
static void pick(int y) {
    click(470,9);
    if (!board.menu_open) throw std::runtime_error("Disks did not open");
    click(300,y);
    wait_for([]{return !board.menu_open && !board.boot_hold;},"menu mount/restart timed out");
}
static void exchange(unsigned mask,unsigned first) {
    board.eject=mask; board.committing=mask;
    for (int i=0;i<200;++i) tick();
    if (board.inserted!=(3^mask) || board.mapped!=3)
        throw std::runtime_error("eject failed to preserve mappings during write drain");
    board.committing=0;
    wait_for([=]{return board.mapped==(3^mask);},"eject did not unmap");
    board.motor=mask; board.eject=0;
    for (int i=0;i<200;++i) tick();
    if (board.inserted!=(3^mask)) throw std::runtime_error("returned before motor stopped");
    board.motor=0;
    wait_for([]{return board.inserted==3 && board.mapped==3;},"game disk did not return");
    if (board.index0!=first || board.index1!=first+1)
        throw std::runtime_error("wrong FAT image after return");
}
// Compare the Mac volume header, including its name, with the source image.
static void check_volume(unsigned drive,const char* image_path) {
    std::ifstream image(image_path,std::ios::binary);
    image.seekg(1024);
    board.read_drive=drive; tick(); tick();
    wait_for([]{return board.cache_ready;},"mounted track did not load");
    for (unsigned addr=1024;addr<1088;++addr) {
        board.read_addr=addr; tick(); tick();
        if (image.get()!=board.disk_byte) throw std::runtime_error("wrong volume header");
    }
}
int main(int argc,char** argv) {
    if (argc<5 || (argc-3)%2!=0) return 2;
    std::ifstream file(argv[1],std::ios::binary);
    card.image.assign(std::istreambuf_iterator<char>(file),{});
    card.present=true; board.miso=1; board.reset=1;
    for (int i=0;i<16;++i) tick();
    board.reset=0; tick(); tick();
    click(470,9);
    if (!board.menu_open) throw std::runtime_error("menu fixture did not open");
    click(470,9);
    wait_for([]{return board.cache_ready && board.inserted==1;},"startup disk unavailable");
    const unsigned pairs=(argc-3)/2;
    for (unsigned first=1;first<=2*pairs;first+=2) {
        pick(30+20*first);
        if (board.inserted!=3 || board.index0!=first || board.index1!=first+1)
            throw std::runtime_error("menu boot mounted the wrong pair");
        std::cout<<"Testing pair at catalogue index "<<first<<std::endl;
        for (unsigned ejected : {2,1,2,3}) {
            exchange(ejected,first);
            check_volume(0,argv[1+first]); check_volume(1,argv[2+first]);
        }
    }
    // Select a different startup disk while a previous return is still
    // traversing the FAT. Its completion must not release the new boot reset.
    board.eject=1;
    wait_for([]{return !(board.mapped&1);},"last pair eject failed");
    board.eject=0;
    wait_for([]{return board.returning;},"automatic return did not start");
    pick(30+20*(2*pairs+1)); // Fokker has no companion.
    if (board.index0!=2*pairs+1 || !(board.inserted&1))
        throw std::runtime_error("switch during pending return lost the new boot disk");
    board.eject=1; tick(); tick(); board.eject=0;
    wait_for([]{return !(board.mapped&1);},"single disk eject failed");
    for (int i=0;i<200000;++i) {
        tick();
        if (board.returning) throw std::runtime_error("single-disk return started");
    }
    if (board.inserted&1 || board.mapped&1) throw std::runtime_error("single disk came back");
    pick(312); // Restart with Write & Paint
    if (!(board.inserted&1) || board.index0!=0) throw std::runtime_error("Finder boot disk missing");
    std::cout<<"PASS "<<pairs<<" real FAT32 pairs, repeated returns in both drives, simultaneous eject, write drain, single-disk eject and Finder boot selection\n";
}
