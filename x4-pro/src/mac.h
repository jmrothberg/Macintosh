#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
void mac_run(const uint8_t *rom);
int mac_insert(int slot, int disk);
void mac_boot(int disk, int second, int paired);
int mac_pair_slot(int disk);
int mac_offer_disk(int slot, int disk);
int mac_drive(int slot);
int disk_mount(int disk);
void disk_mount_failed(int slot);
int disk_writable(void);
int disk_close(int disk);
unsigned disk_size(int disk);
int disk_transfer(int disk, int write, uint8_t *buf, unsigned start, unsigned count);
void mac_mouse(unsigned x, unsigned y, int pressed);
void mac_touch_key(unsigned key, int pressed);
void mac_key(unsigned key, int pressed);
void *board_alloc(unsigned bytes);
uint32_t board_mac_time(void);
void board_tick(void);
void board_frame(const uint8_t *frame);
#ifdef __cplusplus
}
#endif
