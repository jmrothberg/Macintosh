// SPDX-License-Identifier: GPL-2.0-only
#include <stdlib.h>
#include <string.h>
#include "mac.h"
#include "SYSDEPNS.h"
#include "ENDIANAC.h"
#include "MYOSGLUE.h"
#include "PROGMAIN.h"
#include "EMCONFIG.h"
#include "GLOBGLUE.h"
#include "SONYEMDV.h"

#define WantInitSpeedValue 0
#define WantInitNotAutoSlow 0
#include "COMOSGLU.h"
#include "PBUFSTDC.h"

static int drives[2] = {-1, -1};
static int restart[2] = {-1, -1};
int mac_drive(int slot) { return drives[slot]; }
int mac_insert(int slot, int disk) {
    if (disk < 0 || drives[slot] >= 0 || drives[1-slot] == disk) return 0;
    if (!disk_mount(disk)) return 0;
    drives[slot] = disk;
    DiskInsertNotify(slot, !disk_writable());
    return 1;
}
// Only a matched game pair participates in automatic disk swaps.
static int gamePair[2] = {-1, -1};
static int offerSlot = -1;
// Some applications request an offline volume without ejecting the other drive.
enum { pairRetryTicks = 120 }; // two seconds of guest time
static unsigned ticksSinceOffer;
static int mountFailed[2];

int mac_pair_slot(int disk) {
    if (disk >= 0) {
        for (int slot = 0; slot < 2; ++slot)
            if (gamePair[slot] == disk) return slot;
    }
    return -1;
}
int mac_offer_disk(int slot, int disk) {
    if (disk < 0) return 0;
    if (drives[slot] == disk) {
        Sony_ReofferUnreadDisk(slot);
    } else if (!mac_insert(slot, disk)) {
        return 0;
    }
    mountFailed[slot] = 0;
    return 1;
}
static void offer_pair_member(int slot) {
    if (mountFailed[slot]) return;
    if (drives[slot] >= 0 && drives[slot] != gamePair[slot]) return;
    if (!mac_offer_disk(slot, gamePair[slot])) {
        mountFailed[slot] = 1;
        disk_mount_failed(slot);
    }
}
void mac_boot(int disk, int second, int paired) {
    mountFailed[0] = mountFailed[1] = 0;
    gamePair[0] = paired ? disk : -1;
    gamePair[1] = paired ? second : -1;
    offerSlot = -1;
    ticksSinceOffer = 0;
    restart[0] = disk;
    restart[1] = second;
    WantMacReset = trueblnr;
}
void MyMoveBytes(anyp src, anyp dst, si5b count) { memmove(dst, src, count); }
tMacErr HTCEimport(tPbuf *p) { *p = NotAPbuf; return mnvm_miscErr; }
tMacErr HTCEexport(tPbuf p) { PbufDispose(p); return mnvm_miscErr; }
tpSoundSamp MySound_BeginWrite(ui4r n, ui4r *actual) {
    static tbSoundSamp sink[512];
    *actual = n > 512 ? 512 : n;
    return sink;
}
void MySound_EndWrite(ui4r actual) { (void)actual; }

tMacErr vSonyTransfer(blnr write, ui3p buf, tDrive drive, ui5r start, ui5r count, ui5r *actual) {
    if (actual) *actual = 0;
    if (drive >= 2 || drives[drive] < 0) return mnvm_offLinErr;
    ui5r floppy_size = disk_size(drives[drive]);
    if (start > floppy_size || count > floppy_size - start) return mnvm_eofErr;
    if (!disk_transfer(drives[drive], write, buf, start, count)) return mnvm_miscErr;
    if (actual) *actual = count;
    return mnvm_noErr;
}
tMacErr vSonyGetSize(tDrive drive, ui5r *size) {
    if (drive >= 2 || drives[drive] < 0) return mnvm_offLinErr;
    *size = disk_size(drives[drive]);
    return mnvm_noErr;
}
tMacErr vSonyEject(tDrive drive) {
    if (drive >= 2 || drives[drive] < 0) return mnvm_offLinErr;
    if (!disk_close(drives[drive])) return mnvm_miscErr;
    // A guest disk-change dialog ejects the old volume before it waits
    // for a new insertion event. Finish that trap before offering its mate.
    if (restart[0] < 0 && drives[drive] == gamePair[drive]) {
        offerSlot = 1 - drive;
        ticksSinceOffer = 0;
    }
    drives[drive] = -1;
    DiskEjectedNotify(drive);
    return mnvm_noErr;
}
void mac_mouse(unsigned x, unsigned y, int pressed) {
    MyMousePositionSet(x, y);
    MyMouseButtonSet(pressed != 0);
}
// A touch key and an attached keyboard can hold the same modifier.
static uint8_t keySources[128];
static void update_key(unsigned key, int pressed, uint8_t source) {
    if (key >= 128) return;
    if (pressed) keySources[key] |= source;
    else keySources[key] &= ~source;
    Keyboard_UpdateKeyMap(key, keySources[key] != 0);
}
void mac_key(unsigned key, int pressed) { update_key(key, pressed, 1); }
void mac_touch_key(unsigned key, int pressed) { update_key(key, pressed, 2); }
void WaitForNextTick(void) {
    if (restart[0] >= 0 && !WantMacReset) {
        if (!mac_insert(0, restart[0])) {
            gamePair[0] = gamePair[1] = -1;
            disk_mount_failed(0);
        } else if (restart[1] >= 0 && !mac_insert(1, restart[1])) {
            mountFailed[1] = 1;
            disk_mount_failed(1);
        }
        restart[0] = -1;
    } else if (offerSlot >= 0) {
        int slot = offerSlot;
        offerSlot = -1;
        offer_pair_member(slot);
    } else if (gamePair[0] >= 0 && ++ticksSinceOffer >= pairRetryTicks) {
        ticksSinceOffer = 0;
        offer_pair_member(0);
        offer_pair_member(1);
    }
    board_tick();
    ++OnTrueTime;
    CurMacDateInSeconds=board_mac_time();
}
blnr ExtraTimeNotOver(void) { return falseblnr; }
void DoneWithDrawingForTick(void) {
    if (ScreenChangedBottom > ScreenChangedTop) {
        board_frame(screencomparebuff);
        ScreenClearChanges();
    }
}
static void reserve_machine(void) {
    ReserveAllocOneBlock(&ROM, kROM_Size, 5, falseblnr);
    ReserveAllocOneBlock(&screencomparebuff, vMacScreenNumBytes, 5, falseblnr);
    EmulationReserveAlloc();
}
void mac_run(const uint8_t *rom) {
    reserve_machine();
    ReserveAllocBigBlock = board_alloc(ReserveAllocOffset);
    if (!ReserveAllocBigBlock) return;
    memset(ReserveAllocBigBlock, 0, ReserveAllocOffset);
    ReserveAllocOffset = 0;
    reserve_machine();
    memcpy(ROM, rom, kROM_Size);
    ScreenChangedAll();
    CurMacDateInSeconds=board_mac_time();
    ProgramMain();
}
