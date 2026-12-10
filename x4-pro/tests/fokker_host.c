// SPDX-License-Identifier: GPL-2.0-only
// Exercise the reader's actual Mac glue on a host, with two disposable RAM disks.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mac.h"

static uint8_t disks[2][409600], rom[65536], frame[512 * 342 / 8];
static unsigned tick;

void *board_alloc(unsigned bytes) { return calloc(1, bytes); }
uint32_t board_mac_time(void) { return 3879619200u; }
int disk_mount(int disk) { return disk >= 0 && disk < 2; }
int disk_close(int disk) { return disk_mount(disk); }
int disk_writable(void) { return 1; }
unsigned disk_size(int disk) { return sizeof(disks[disk]); }
int disk_transfer(int disk, int write, uint8_t *buf, unsigned offset, unsigned size) {
    if (!disk_mount(disk) || offset > disk_size(disk) || size > disk_size(disk) - offset) return 0;
    if (write) memcpy(disks[disk] + offset, buf, size);
    else memcpy(buf, disks[disk] + offset, size);
    return 1;
}
void board_frame(const uint8_t *pixels) { memcpy(frame, pixels, sizeof(frame)); }
void board_tick(void) {
    ++tick;
    if (tick == 900) mac_boot(1, -1);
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
    if (argc != 4) return 2;
    load(argv[1], rom, sizeof(rom));
    load(argv[2], disks[0], sizeof(disks[0]));
    load(argv[3], disks[1], sizeof(disks[1]));
    mac_insert(0, 0);
    mac_run(rom);
    return 1;
}
