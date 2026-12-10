// SPDX-License-Identifier: GPL-2.0-only
// Exercise the reader's actual Mac glue on a host, with disposable RAM disks.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mac.h"

static uint8_t disks[3][409600], rom[65536], frame[512 * 342 / 8];
static unsigned tick, ejects[3];
static int paired, darkCastle;
extern uint8_t *RAM;

void *board_alloc(unsigned bytes) { return calloc(1, bytes); }
uint32_t board_mac_time(void) { return 3879619200u; }
int disk_mount(int disk) { return disk >= 0 && disk < 3; }
int disk_close(int disk) { ++ejects[disk]; return 1; }
void disk_mount_failed(int slot) { fprintf(stderr,"Failed to mount drive %d\n",slot); exit(1); }
int disk_writable(void) { return 1; }
unsigned disk_size(int disk) { return sizeof(disks[disk]); }
int disk_transfer(int disk, int write, uint8_t *buf, unsigned offset, unsigned size) {
    if (!disk_mount(disk) || offset > disk_size(disk) || size > disk_size(disk) - offset) return 0;
    if (write) memcpy(disks[disk] + offset, buf, size);
    else memcpy(buf, disks[disk] + offset, size);
    return 1;
}
void board_frame(const uint8_t *pixels) { memcpy(frame, pixels, sizeof(frame)); }
// 64 KiB ROM File Manager: VCBQHdr.qHead at $358, vcbVN at $2c.
// A host drive assignment alone does not prove the Mac recognized the volume.
static int volume_online(int disk, int drive) {
    const uint8_t *name = disks[disk] + 1060;
    const uint8_t *link = RAM + 0x358;
    for (int i = 0; i < 8; ++i) {
        uint32_t addr = ((uint32_t)link[0]<<24) | (link[1]<<16) | (link[2]<<8) | link[3];
        if (!addr || addr >= 512*1024-128) break;
        link = RAM + addr;
        if (name[0]<=27 && !memcmp(link+0x2c, name, 1+name[0]))
            return ((link[0x48]<<8) | link[0x49]) == drive; // vcbDrvNum is 0 when offline
    }
    return 0;
}
static void snapshot(void) {
    if (fwrite(frame,1,sizeof(frame),stdout)!=sizeof(frame)) exit(1);
}
static void verify_pair_online(void) {
    if (mac_drive(0)!=1 || mac_drive(1)!=2 || !volume_online(1,1) || !volume_online(2,2))
        exit(1);
}
static void dark_castle_tick(void) {
    if (tick==1700 || tick==1705) mac_mouse(250,180,tick==1700);
    if (tick==2200 || tick==2206) mac_mouse(58,312,tick==2200);
    if (tick==3200 || tick==3212) mac_key(0x12,tick==3200); // door 1
    if (tick==5100 || tick==5700) mac_key(0x00,tick==5100); // walk back to hall
    if (tick==6800 || tick==6812) mac_key(0x14,tick==6800); // door 3
    if (tick==8700 || tick==9300) mac_key(0x02,tick==8700); // walk into danger
    if (tick==30100 || tick==30106) mac_mouse(58,312,tick==30100); // play again
    if (tick==32000 || tick==32012) mac_key(0x12,tick==32000);
    if (tick==5000 || tick==6300 || tick==8100 || tick==29700 || tick==34200) {
        verify_pair_online();
        snapshot();
    }
}
static void eject_key(unsigned key, int down) {
    mac_key(0x37,down); // Command
    mac_key(0x38,down); // Shift
    mac_key(key,down);
}
static void paired_game_tick(void) {
    const unsigned returnTick = darkCastle ? 34500 : 7000;
    if (tick==900) mac_boot(1,2,1);
    if (darkCastle) {
        dark_castle_tick();
    } else {
        if (tick==5000) { verify_pair_online(); snapshot(); }
        if (tick==5100 || tick==5115) eject_key(0x12,tick==5100);
        if (tick==6300 || tick==6315) eject_key(0x13,tick==6300);
        if (tick==6000 || tick==6900) {
            if (ejects[tick==6000 ? 1 : 2]==0) exit(1);
            verify_pair_online();
        }
    }
    if (tick==returnTick) mac_boot(0,-1,0);
    if (tick==returnTick+1500) {
        if (mac_drive(0)!=0 || mac_drive(1)!=-1 || !volume_online(0,1) ||
            memcmp(RAM+0x910,"\006Finder",7)) exit(1);
        exit(0);
    }
}
void board_tick(void) {
    ++tick;
    if (paired) { paired_game_tick(); return; }
    if (tick == 900) mac_boot(1, -1, 0);
    if (tick == 2400 || tick == 2408) mac_mouse(114, 87, 1);
    if (tick == 2404 || tick == 2412) mac_mouse(114, 87, 0);
    if (tick == 7200) {
        if (mac_drive(0) != 1 || mac_drive(1) != -1) exit(1);
        exit(fwrite(frame, 1, sizeof(frame), stdout) == sizeof(frame) ? 0 : 1);
    }
}
static void load(const char *path, void *dst, size_t n) {
    FILE *file = fopen(path, "rb");
    if (!file || fread(dst, 1, n, file) != n) exit(2);
    fclose(file);
}
int main(int argc, char **argv) {
    if (argc != 4 && argc != 5) return 2;
    load(argv[1], rom, sizeof(rom));
    load(argv[2], disks[0], sizeof(disks[0]));
    load(argv[3], disks[1], sizeof(disks[1]));
    paired = argc == 5;
    if (paired) {
        load(argv[4], disks[2], sizeof(disks[2]));
        darkCastle = !memcmp(disks[2]+1060,"\015Dark Castle 2",14);
    }
    mac_insert(0, 0);
    mac_run(rom);
    return 1;
}
