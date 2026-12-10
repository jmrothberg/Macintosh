// SPDX-License-Identifier: GPL-2.0-only
#include <Arduino.h>
#include <SDCardManager.h>
#include <mbedtls/sha256.h>
#include "lzma/LzmaDec.h"
#include "mac.h"
#include "bluetooth.h"
#include "library.h"
#include "touch_keyboard.h"

struct Disk { const char *name; unsigned start, size; bool boot; int companion; const char *filename; const char *source; };
struct Glyph { uint8_t advance; uint16_t rows[16]; };
#include "catalog.h"
extern "C" const uint8_t packed_chunks[];
extern "C" const uint16_t sector_map[];
static constexpr int count = sizeof(disks)/sizeof(disks[0]);
static constexpr unsigned chunkSize = 131072;
constexpr int maxImports=64;
struct ImportedDisk { String name; unsigned size; String path; };
static ImportedDisk imported[maxImports];
static int importCount;
static FsFile images[count+maxImports];
static uint8_t *mountedData[count+maxImports];
static constexpr char importDir[]="/MacDisks";
static String importPath(const String &name) { return String(importDir)+"/"+name; }
static bool floppySize(unsigned long long n) { return n==409600 || n==819200; }
static bool diskName(const String &name) {
    if (name.length()<5 || name.length()>64 || name[0]=='.' || name[0]==' ' ||
        !name.substring(name.length()-4).equalsIgnoreCase(".dsk")) return false;
    for (char c:name) {
        if (c<32 || c>126 || strchr("/\\:*?\"<>|",c)) return false;
    }
    return true;
}
static int rootCount;
static int catalogDisk(const String &name) {
    for(int i=0;i<count;++i) if(name.equalsIgnoreCase(disks[i].filename)) return i;
    return -1;
}
static String volumeLabel(FsFile &file,const String &fallback) {
    char label[28]={};
    uint8_t length;
    if (file.seekSet(1060) && file.read(&length,1)==1 && length && length<=27 &&
        file.read(label,length)==length) return String(label);
    return fallback;
}

// A100T auto-inserts the next non-Z disk after a startup disk. Keep newly
// added ordinary disks ahead of the trailing run of standalone startup disks.
static constexpr char orderDir[]="/MacDisks/order";
static bool restoreOrderFile(const String &name) {
    String dest=String("/")+name, source=String(orderDir)+"/"+name;
    return !SdMan.exists(dest.c_str()) && SdMan.rename(source.c_str(),dest.c_str()) &&
        SdMan.syncFilesystem();
}
static bool recoverOrder() {
    if (!SdMan.exists(orderDir)) return true;
    auto dir=SdMan.open(orderDir);
    if (!dir) return false;
    auto file=dir.openNextFile();
    if (!file) return true;
    char name[13];
    bool valid=file.isFile() && file.fileSize()==409600 && file.getName(name,sizeof(name)) &&
        name[0]=='Z' && diskName(name);
    file.close();
    dir.close();
    return valid && restoreOrderFile(name);
}
static bool publishDisk(const String &tmp,const String &name) {
    String move;
    if (name[0]!='Z' && name[0]!='Y') {
        auto dir=SdMan.open("/");
        if (!dir) return false;
        for (auto f=dir.openNextFile();f;f=dir.openNextFile()) {
            char n[65];
            if (f.isFile() && f.fileSize()==409600 && f.getName(n,sizeof(n)) && diskName(n)) {
                if (n[0]!='Z') move="";
                else if (!move.length()) move=n;
            }
            f.close();
        }
    }
    String dest=String("/")+name;
    if (!move.length()) return SdMan.rename(tmp.c_str(),dest.c_str());
    String source=String("/")+move, saved=String(orderDir)+"/"+move;
    for (int i=0;i<2;++i) {
        int d=mac_drive(i);
        if (d>=0 && (d<count?String("/")+disks[d].filename:imported[d-count].path).equalsIgnoreCase(source))
            return false;
    }
    if (!SdMan.ensureDirectoryExists(orderDir) || SdMan.exists(saved.c_str()) ||
        !SdMan.rename(source.c_str(),saved.c_str()) || !SdMan.syncFilesystem()) return false;
    bool published=SdMan.rename(tmp.c_str(),dest.c_str());
    bool restored=restoreOrderFile(move);
    return published && restored;
}
static void loadImports(const char *folder,bool legacy) {
    auto dir=SdMan.open(folder);
    if (!dir) return;
    for (auto f=dir.openNextFile(); f; f=dir.openNextFile()) {
        char name[65];
        if (f.isFile() && floppySize(f.fileSize()) && f.getName(name,sizeof(name)) && diskName(name)) {
            String path=legacy?importPath(name):String("/")+name;
            if (!legacy && f.fileSize()==409600) ++rootCount;
            if ((legacy || catalogDisk(name)<0) && importCount<maxImports) {
                imported[importCount++]={legacy?String(name):volumeLabel(f,name),(unsigned)f.fileSize(),path};
            }
        }
        f.close();
    }
}
static bool sdReady;
static unsigned sdWrites;
static uint8_t *cache;
static void *decoderAlloc(ISzAllocPtr, size_t bytes) { return board_alloc(bytes); }
static void decoderFree(ISzAllocPtr, void *ptr) { free(ptr); }
static const ISzAlloc decoderMemory={decoderAlloc,decoderFree};
static int cached[4] = {-1,-1,-1,-1};
static unsigned nextCache;
static int page;
static bool opened, screenMenu, captured, guestPress, forceBoot, finderBar;
static const char *notice;

bool library_begin() {
    sdReady=SdMan.begin();
    Serial.printf("Mac SD storage %s\n",sdReady?"ready":"unavailable: disks are read only");
    if (sdReady && !recoverOrder()) return false;
    if (sdReady) {
        // Move a legacy catalog import intact. When both copies exist, preserve both.
        for (const auto &d:disks) {
            String old=importPath(d.source), dest=String("/")+d.filename;
            if (!SdMan.exists(old.c_str()) || SdMan.exists(dest.c_str())) continue;
            auto f=SdMan.open(old.c_str());
            bool compatible=f && f.fileSize()==d.size;
            f.close();
            if (compatible && SdMan.rename(old.c_str(),dest.c_str())) SdMan.syncFilesystem();
        }
        loadImports("/",false);
        if (SdMan.exists(importDir)) loadImports(importDir,true);
    }
    cache = (uint8_t *)board_alloc(chunkSize * 4);
    return cache && mac_insert(0,homeDisk);
}
unsigned disk_size(int disk) { return disk<count?disks[disk].size:imported[disk-count].size; }
static const uint8_t *original(unsigned sector) {
    unsigned key = sector_map[sector], group = key / 256;
    unsigned slot = 0;
    while (slot < 4 && cached[slot] != (int)group) ++slot;
    if (slot == 4) {
        slot = nextCache++ % 4;
        cached[slot] = -1;
        size_t src = offsets[group+1]-offsets[group], dst = chunkSize;
        uint8_t *out = cache + slot * chunkSize;
        const uint8_t *chunk=packed_chunks+offsets[group];
        ELzmaStatus status;
        src-=13; // LZMA-alone header contains five properties and an eight-byte size.
        if (LzmaDecode(out,&dst,chunk+13,&src,chunk,5,LZMA_FINISH_END,&status,&decoderMemory)!=SZ_OK ||
            status!=LZMA_STATUS_FINISHED_WITH_MARK) return nullptr;
        cached[slot] = group;
    }
    return cache + slot * chunkSize + (key % 256) * 512;
}
// Publish a complete raw floppy image before allowing the Mac to modify it.
int disk_mount(int disk) {
    if (!sdReady) return 1;
    String path=disk<count?String("/")+disks[disk].filename:imported[disk-count].path;
    if (!SdMan.exists(path.c_str())) {
        if (disk>=count || rootCount>=64) return 0;
        String temp=path+".init";
        auto staging=SdMan.open(temp.c_str(),O_WRONLY|O_CREAT|O_TRUNC);
        if (!staging) return 0;
        for (unsigned pos=0;pos<disk_size(disk);pos+=512) {
            const uint8_t *data=original(disks[disk].start+pos/512);
            if (!data || staging.write(data,512)!=512) return 0;
        }
        if (!staging.sync() || !staging.close() ||
            !SdMan.rename(temp.c_str(),path.c_str()) || !SdMan.syncFilesystem()) return 0;
        ++rootCount;
    }
    auto &image=images[disk];
    image=SdMan.open(path.c_str(),O_RDWR);
    if (!image || image.fileSize()!=disk_size(disk)) {
        image.close();
        return 0;
    }
    // Both 400 KiB floppies fit in external RAM. Reads never touch the card
    // after mount when this cache is available.
    auto *data=static_cast<uint8_t *>(board_alloc(disk_size(disk)));
    if (data && image.read(data,disk_size(disk))!=(int)disk_size(disk)) {
        free(data);
        image.close();
        return 0;
    }
    mountedData[disk]=data;
    return 1;
}
int disk_writable() { return sdReady; }
int disk_close(int disk) {
    if (images[disk] && !images[disk].close()) return 0;
    free(mountedData[disk]);
    mountedData[disk]=nullptr;
    return 1;
}

bool disk_shutdown() {
    for (auto &image:images) if (image && !image.sync()) return false;
    for (auto &image:images) if (image && !image.close()) return false;
    return SdMan.shutdown();
}
void disk_status() {
    Serial.printf("sd=%s writes=%u\n",sdReady?"ready":"read-only",sdWrites);
}
int disk_transfer(int disk, int write, uint8_t *buf, unsigned pos, unsigned length) {
    if (sdReady) {
        auto &image=images[disk];
        auto *data=mountedData[disk];
        if (!image) return 0;
        if (!write && data) {
            memcpy(buf,data+pos,length);
            return 1;
        }
        if (!image.seekSet(pos)) return 0;
        if (!write) return image.read(buf,length)==(int)length;
        if (image.write(buf,length)!=length || !image.sync()) {
            free(data);
            mountedData[disk]=nullptr;
            return 0;
        }
        if (data) memcpy(data+pos,buf,length);
        ++sdWrites;
        return 1;
    }
    if (write) return 0;
    while (length) {
        unsigned offset=pos%512,n=std::min(length,512-offset);
        const uint8_t *data=original(disks[disk].start+pos/512);
        if (!data) return 0;
        memcpy(buf,data+offset,n);
        pos+=n; length-=n; buf+=n;
    }
    return 1;
}

static void pixel(uint8_t *frame,int x,int y,bool ink) {
    const uint8_t bit = 128 >> (x % 8);
    auto &b = frame[y*64+x/8];
    if (ink) b |= bit; else b &= ~bit;
}
static void rect(uint8_t *frame,int x,int y,int w,int h,bool ink) {
    for (int r=y;r<y+h;++r) for(int c=x;c<x+w;++c) pixel(frame,c,r,ink);
}
static void text(uint8_t *frame,int x,int y,const char *s,bool ink=true) {
    for (;*s;++s) {
        const Glyph &g=font[(uint8_t)*s];
        if (x+g.advance>512) break;
        for(int row=0;row<16;++row)
            for(int col=0;col<16;++col)
                if((g.rows[row] & (0x8000>>col)) && x+col<512) pixel(frame,x+col,y+row,ink);
        x+=g.advance;
    }
}
void power_screen(uint8_t *frame,bool ready) {
    memset(frame,0,512*342/8);
    text(frame,175,149,ready?"Macintosh is asleep":"microSD flush failed");
    text(frame,124,178,ready?"Press Power to return to Finder":"Keep the card inserted. Retrying...");
}
static void button(uint8_t *frame,int x,int y,int w,int h,const char *label,bool selected=false) {
    rect(frame,x,y,w,h,true);
    if (!selected) rect(frame,x+1,y+1,w-2,h-2,false);
    int width=0;
    for (const char *p=label;*p;++p) width+=font[(uint8_t)*p].advance;
    text(frame,x+(w-width)/2,y+(h-16)/2,label,!selected);
}

static bool keyboardOpen, numbers, shiftKey, cmdKey, optKey;
static int heldKey=-1;
static void releaseTypingKey() {
    if (heldKey<0) return;
    mac_touch_key(heldKey,false);
    if (shiftKey) mac_touch_key(touch_keyboard::shift,false);
    if (cmdKey) mac_touch_key(touch_keyboard::command,false);
    if (optKey) mac_touch_key(touch_keyboard::option,false);
    heldKey=-1;
    shiftKey=cmdKey=optKey=false;
}
void menu_close_keyboard() {
    releaseTypingKey();
    keyboardOpen=numbers=shiftKey=cmdKey=optKey=false;
}
static void drawKeyboard(uint8_t *frame) {
    using namespace touch_keyboard;
    for (int r=0;r<rows;++r) {
        auto line=row(r,numbers);
        for (int i=0;i<line.count;++i) {
            const auto &key=line.keys[i];
            int left=i*512/line.count, right=(i+1)*512/line.count;
            const char *label=key.code==modeKey && numbers ? "ABC" :
                              shiftKey && key.shifted ? key.shifted : key.normal;
            bool selected=(key.code==shift && shiftKey) || (key.code==command && cmdKey) ||
                          (key.code==option && optKey);
            button(frame,left,top+r*rowHeight,right-left,rowHeight,label,selected);
        }
    }
}
static void pressTypingKey(int x,int y) {
    using namespace touch_keyboard;
    auto line=row((y-top)/rowHeight,numbers);
    // Match the integer-rounded rectangle boundaries used for drawing.
    const auto code=line.keys[((x+1)*line.count-1)/512].code;
    switch(code) {
        case doneKey: menu_close_keyboard(); break;
        case modeKey: numbers=!numbers; break;
        case shift: shiftKey=!shiftKey; break;
        case command: cmdKey=!cmdKey; break;
        case option: optKey=!optKey; break;
        default:
            if (shiftKey) mac_touch_key(shift,true);
            if (cmdKey) mac_touch_key(command,true);
            if (optKey) mac_touch_key(option,true);
            mac_touch_key(code,true);
            heldKey=code;
            return;
    }
    refresh_overlay();
}
static constexpr int bluetoothLeft=346, bluetoothWidth=81, lightLeft=429, toolsRight=508;
static constexpr int pageSize=9;
static int pages() { return (count+importCount+pageSize-1)/pageSize; }
static int menuDisk(int i) { return i<importCount?count+i:menuOrder[i-importCount]; }
static bool inkAt(const uint8_t *frame,int x,int y) {
    return frame[y*64+x/8] & (128>>(x%8));
}
static bool aboutText(const uint8_t *frame,int x,int y,const uint8_t *bits) {
    unsigned missed=0;
    for(int i=0;i<2160;++i) {
        bool expected=bits[i/8] & (128>>(i%8));
        if(inkAt(frame,x+i%180,y+i/180)!=expected && ++missed>=6) return false;
    }
    return true;
}
static bool hasFinderBar(const uint8_t *frame) {
    // Sample the Special menu just as mac_disk_menu.sv does.
    const uint64_t special[]={0x70000003003ULL,0xc8000000003ULL,0xc1f0f0e31e3ULL,
        0xe1999993233ULL,0x719999831f3ULL,0x3999f983333ULL,0x19998183333ULL,
        0x99998993333ULL,0x71f0f0e31f3ULL};
    int missed=0;
    for(int y=0;y<9;++y) for(int x=0;x<44;++x) {
        bool expected=(special[y]>>(43-x))&1;
        if(inkAt(frame,162+x,5+y)!=expected && ++missed>=8) return false;
    }
    return true;
}
static bool aboutLogoVisible;
static void drawContents(uint8_t *frame) {
    aboutLogoVisible=false;
    auto pairing=pairing_view();
    if (pairing.visible) {
        rect(frame,20,88,472,152,true);
        rect(frame,22,90,468,148,false);
        text(frame,32,97,"Bluetooth keyboard and mouse");
        text(frame,32,123,pairing.status);
        text(frame,32,148,pairing.selected);
        button(frame,32,186,108,39,"Next device");
        button(frame,142,186,108,39,"Pair");
        button(frame,252,186,108,39,"Scan again");
        button(frame,362,186,118,39,"Close");
        return;
    }
    finderBar=hasFinderBar(frame);
    if(finderBar) {
        bool selected=inkAt(frame,14,2);
        rect(frame,10,2,27,14,selected);
        for(int y=0;y<12;++y) for(int x=0;x<26;++x)
            if(shipIcon[y] & (1u<<(25-x))) pixel(frame,10+x,3+y,!selected);
        if(aboutText(frame,171,70,sig0) && aboutText(frame,166,196,sig1)) {
            aboutLogoVisible=true;
            for(int y=0;y<95;++y) for(int x=0;x<190;++x)
                pixel(frame,161+x,91+y,aboutLogo[y*24+x/8] & (128>>(x%8)));
        }
        rect(frame,388,0,60,18,screenMenu);
        text(frame,391,1,"Screen",!screenMenu);
    }
    if(screenMenu) {
        rect(frame,296,18,152,51,true);
        rect(frame,298,20,148,47,false);
        text(frame,303,22,full_screen()?"  512 x 342":"* 512 x 342");
        text(frame,303,45,full_screen()?"* Full screen":"  Full screen");
    }
    rect(frame,448,0,64,18,opened);
    text(frame,456,1,"Disks",!opened);
    if(keyboardOpen) drawKeyboard(frame);
    if(!opened) return;
    rect(frame,182,18,330,300,true);
    rect(frame,184,20,326,296,false);
    for(int i=0;i<pageSize && page*pageSize+i<count+importCount;++i) {
        int disk=menuDisk(page*pageSize+i), y=23+i*23;
        if(mac_drive(0)==disk || mac_drive(1)==disk) text(frame,190,y,"*");
        text(frame,210,y,disk<count?disks[disk].name:imported[disk-count].name.c_str());
    }
    button(frame,186,231,157,23,"Keyboard");
    button(frame,bluetoothLeft,231,bluetoothWidth,23,"Bluetooth");
    const bool lit=frontlight_on();
    button(frame,lightLeft,231,toolsRight-lightLeft,23,lit?"Light: On":"Light: Off",lit);
    char position[24];
    snprintf(position,sizeof(position),"%d / %d",page+1,pages());
    text(frame,191,258,"< Prev"); text(frame,320,258,position); text(frame,446,258,"Next >");
    text(frame,191,281,"Finder"); text(frame,305,281,forceBoot?"Boot: Force":"Boot: Auto"); text(frame,454,281,"Close");
    if(notice) text(frame,190,300,notice);
    else if(!sdReady) text(frame,190,300,"MicroSD unavailable - read only");
    else text(frame,190,300,forceBoot?"Restart from the next disk you tap.":"Insert a disk, or start a - Boot game.");
}
static int pointerX=256, pointerY=171;
// Query either a single pixel or the complete arrow footprint against the
// areas painted over the guest framebuffer.
static bool overlapsDecoration(int x,int y,int w,int h) {
    if(y<18 && y+h>0 && x+w>(finderBar ? 388 : 448) && x<512) return true;
    if(finderBar && x<37 && x+w>10 && y<16 && y+h>2) return true;
    return aboutLogoVisible && x<351 && x+w>161 && y<186 && y+h>91;
}
static bool arrowTouchesDecoration(int x,int y) {
    return overlapsDecoration(x-arrowHotX,y-arrowHotY,16,16);
}

// A 16-pixel arrow touches at most three packed bytes on each row.
static uint8_t underArrow[16][3];
static int savedX,savedY,savedBytes,savedRows;
static void drawPointer(uint8_t *frame) {
    const bool menuActive=opened || screenMenu || pairing_view().visible ||
                          (keyboardOpen && pointerY+16>=touch_keyboard::top);
    if(!menuActive && !arrowTouchesDecoration(pointerX,pointerY)) return;
    savedX=std::max(0,pointerX-arrowHotX)/8;
    savedY=std::max(0,pointerY-arrowHotY);
    savedBytes=std::min(63,(pointerX-arrowHotX+15)/8)-savedX+1;
    savedRows=std::min(342,pointerY-arrowHotY+16)-savedY;
    for(int row=0;row<savedRows;++row)
        memcpy(underArrow[row],frame+(savedY+row)*64+savedX,savedBytes);
    for(int row=0;row<16;++row) {
        int y=pointerY+row-arrowHotY;
        if(y<0 || y>=342) continue;
        for(int col=0;col<16;++col) {
            int x=pointerX+col-arrowHotX;
            if(x<0 || x>=512 || (!menuActive && !overlapsDecoration(x,y,1,1))) continue;
            uint16_t bit=0x8000u>>col;
            if(arrow_mask[row]&bit) pixel(frame,x,y,arrow_data[row]&bit);
        }
    }
}
void menu_draw(uint8_t *frame) {
    savedRows=0;
    drawContents(frame);
    drawPointer(frame);
}
void menu_move_arrow(uint8_t *frame) {
    for(int row=0;row<savedRows;++row)
        memcpy(frame+(savedY+row)*64+savedX,underArrow[row],savedBytes);
    savedRows=0;
    drawPointer(frame);
}
void menu_toggle() {
    menu_close_keyboard();
    screenMenu=false;
    opened=!opened;
    notice=nullptr;
    forceBoot=false;
    refresh_overlay();
}
void menu_page(int delta) {
    if(!opened) { menu_toggle(); return; }
    page=(page+pages()+delta)%pages();
    notice=nullptr;
    refresh_overlay();
}
void disk_mount_failed(int slot) {
    menu_close_keyboard();
    screenMenu=false;
    opened=true;
    notice=slot==0 ? "Cannot open startup disk. Check card." : "Cannot open disk 2. Check card.";
    refresh_overlay();
}
void menu_return_to_finder() {
    menu_close_keyboard();
    opened=screenMenu=captured=guestPress=forceBoot=false;
    notice=nullptr;
    mac_boot(homeDisk,-1,0);
    refresh_overlay();
}
static void choose(int disk) {
    if (disk==homeDisk) {
        menu_return_to_finder();
        return;
    }
    // Either member of the current pair can be requested during gameplay,
    // including the disk whose catalog entry is marked "- Boot".
    int pairSlot=mac_pair_slot(disk);
    if (pairSlot>=0 && !forceBoot) {
        if (!mac_offer_disk(pairSlot,disk)) {
            disk_mount_failed(pairSlot);
            return;
        }
        menu_toggle();
        return;
    }
    bool importedBoot=disk>=count && imported[disk-count].path.startsWith("/Z");
    if((disk<count && disks[disk].boot) || importedBoot || forceBoot) {
        int partner=disk<count ? disks[disk].companion : -1;
        if (importedBoot) {
            String path=imported[disk-count].path;
            path.setCharAt(1,'Y');
            partner=catalogDisk(path.substring(1));
            if (partner<0) for(int i=0;i<importCount;++i) {
                if(imported[i].path.equalsIgnoreCase(path)) {partner=count+i;break;}
            }
        }
        mac_boot(disk,partner,partner>=0 && partner!=saveDisk);
    } else {
        int slot=1;
        if (mac_drive(0)==disk || (mac_drive(1)>=0 && mac_drive(1)!=disk)) slot=0;
        if(!mac_offer_disk(slot,disk)) {
            notice="Eject a disk in Finder first.";
            refresh_overlay();
            return;
        }
    }
    menu_toggle();
}
bool menu_pointer(int x,int y,bool pressed) {
    const bool pairing=pairing_view().visible;
    const bool moved=x!=pointerX || y!=pointerY;
    const bool redraw=opened || screenMenu || pairing || keyboardOpen || arrowTouchesDecoration(pointerX,pointerY) || arrowTouchesDecoration(x,y);
    pointerX=x;
    pointerY=y;
    if(moved && redraw) refresh_arrow();
    if(!pressed) {
        bool consumed=captured || ((opened || screenMenu || pairing) && !guestPress);
        if (heldKey>=0) {
            bool relabel=shiftKey || cmdKey || optKey;
            releaseTypingKey();
            if (relabel) refresh_overlay();
        }
        captured=false;
        guestPress=false;
        return consumed;
    }
    if(captured) return true;
    if(guestPress) return false;
    if(pairing) {
        captured=true;
        if(y>=186 && y<225) {
            if(x>=32 && x<140) bluetooth_next();
            else if(x>=142 && x<250) bluetooth_select();
            else if(x>=252 && x<360) bluetooth_scan();
            else if(x>=362 && x<480) bluetooth_toggle();
        }
        return true;
    }
    if(keyboardOpen && y>=touch_keyboard::top) {
        captured=true;
        pressTypingKey(x,y);
        return true;
    }
    if(!opened && finderBar && x>=388 && x<448 && y<18) {
        captured=true; screenMenu=!screenMenu; refresh_overlay(); return true;
    }
    if(screenMenu) {
        captured=true; screenMenu=false;
        if(x>=296 && x<448 && y>=20 && y<68) set_full_screen(y>=43);
        refresh_overlay(); return true;
    }
    if(!opened && !(x>=448 && y<18)) { guestPress=true; return false; }
    captured=true;
    if(y<18 || x<182 || y>=318) menu_toggle();
    else if(y>=23 && y<23+pageSize*23) {
        int i=page*pageSize+(y-23)/23;
        if(i<count+importCount) choose(menuDisk(i));
    } else if(y>=231 && y<254 && x>=186 && x<toolsRight) {
        if (x<343) {
            opened=forceBoot=false;
            keyboardOpen=true;
            refresh_overlay();
        } else if (x>=bluetoothLeft && x<bluetoothLeft+bluetoothWidth) {
            opened=forceBoot=false;
            bluetooth_toggle();
        } else if (x>=lightLeft) {
            toggle_frontlight();
            refresh_overlay();
        }
    } else if(y>=254 && y<280) menu_page(x<300?-1:1);
    else if(y>=280 && y<299) {
        if(x<280) choose(homeDisk);
        else if(x<420) { forceBoot=!forceBoot; refresh_overlay(); }
        else menu_toggle();
    }
    return true;
}

// Verify bytes read back from the card before publishing the new disk.
static bool matchesDigest(const String &path,unsigned size,const char *expected) {
    auto f=SdMan.open(path.c_str());
    if (!f || f.fileSize()!=size) return false;
    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    bool ok=mbedtls_sha256_starts(&ctx,0)==0;
    uint8_t buf[1024], digest[32];
    for (unsigned pos=0;ok && pos<size;pos+=sizeof(buf))
        ok=f.read(buf,sizeof(buf))==sizeof(buf) && !mbedtls_sha256_update(&ctx,buf,sizeof(buf));
    ok=ok && !mbedtls_sha256_finish(&ctx,digest);
    mbedtls_sha256_free(&ctx);
    if (!ok) return false;
    char hex[65];
    for (unsigned i=0;i<sizeof(digest);++i) snprintf(hex+2*i,3,"%02x",digest[i]);
    return strcmp(hex,expected)==0;
}
void usb_disk_put(const char *args) {
    unsigned size;
    char sha[65]={};
    int offset=0;
    if (sscanf(args,"%u %64[0-9a-f] %n",&size,sha,&offset)!=2 || strlen(sha)!=64 ||
        size!=409600 || !diskName(args+offset)) {
        Serial.println("X4USB ERROR invalid disk name, size or checksum");
        return;
    }
    String name=args+offset;
    String dest=String("/")+name;
    int dot=name.indexOf('.');
    if (dot<1 || dot>8 || name.substring(dot)!=".DSK") {
        Serial.println("X4USB ERROR expected root 8.3 DSK name"); return;
    }
    for (int i=0;i<dot;++i) if (!isAlphaNumeric(name[i]) && name[i]!='_' && name[i]!='-') {
        Serial.println("X4USB ERROR invalid short filename"); return;
    }
    if (!sdReady || !SdMan.ensureDirectoryExists(importDir)) {
        Serial.println("X4USB ERROR microSD unavailable"); return;
    }
    if (SdMan.exists(dest.c_str())) {
        Serial.println(matchesDigest(dest,size,sha)?"X4USB EXISTS":"X4USB ERROR name in use; rename the incoming disk");
        return;
    }
    if (rootCount>=64 || (catalogDisk(name)<0 && importCount>=maxImports)) { Serial.println("X4USB ERROR imported disk menu is full"); return; }
    String tmp=importPath(".usb-part");
    auto file=SdMan.open(tmp.c_str(),O_CREAT|O_TRUNC|O_WRONLY);
    if (!file) { Serial.println("X4USB ERROR cannot create staging file"); return; }
    static uint8_t buf[4096];
    bool ok=true;
    for (unsigned pos=0;pos<size && ok;pos+=sizeof(buf)) {
        Serial.printf("X4USB SEND %u\n",pos);
        unsigned used=0;
        unsigned long last=millis();
        while (used<sizeof(buf) && millis()-last<5000) {
            size_t n=Serial.read(buf+used,sizeof(buf)-used);
            if (n) { used+=n; last=millis(); }
            else delay(1);
        }
        ok=used==sizeof(buf) && file.write(buf,sizeof(buf))==sizeof(buf);
    }
    ok=ok && file.sync();
    bool closed=file.close();
    if (!ok || !closed || !matchesDigest(tmp,size,sha) ||
        !publishDisk(tmp,name)) {
        SdMan.remove(tmp.c_str());
        Serial.println("X4USB ERROR incomplete transfer or verification failure");
        return;
    }
    ++rootCount;
    if(catalogDisk(name)<0) {
        auto f=SdMan.open(dest.c_str());
        imported[importCount++]={volumeLabel(f,name),size,dest};
    }
    page=0;
    if(opened) refresh_overlay();
    Serial.println(SdMan.syncFilesystem()?"X4USB SAVED":"X4USB ERROR directory sync failed");
}

void shared_disk_list() {
    if (!sdReady) { Serial.println("X4USB ERROR microSD unavailable"); return; }
    uint8_t sector[512];
    auto dev=SdMan.rawBlockDevice();
    bool mbr=dev && dev->readSector(0,sector) && sector[510]==0x55 && sector[511]==0xaa &&
        (sector[450]==0x0b || sector[450]==0x0c);
    uint32_t start=0;
    if(mbr) memcpy(&start,sector+454,4);
    bool fat=mbr && start && dev->readSector(start,sector) && sector[11]==0 && sector[12]==2 &&
        sector[17]==0 && sector[18]==0 && sector[22]==0 && sector[23]==0 &&
        !memcmp(sector+82,"FAT32",5);
    Serial.printf("X4USB FORMAT %s\n",fat?"MBR-FAT32":"check-partition");
    auto root=SdMan.open("/");
    for(auto f=root.openNextFile();f;f=root.openNextFile()) {
        char name[128];
        if(f.isFile() && f.fileSize()==409600 && f.getName(name,sizeof(name)) && diskName(name))
            Serial.printf("X4USB FILE %s\n",name);
        f.close();
    }
    for(int i=0;i<importCount;++i) if(imported[i].path.startsWith("/MacDisks/"))
        Serial.printf("X4USB LEGACY %s\n",imported[i].path.c_str()+10);
    Serial.println("X4USB END");
}
