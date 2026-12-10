#pragma once
#include <stdint.h>
bool library_begin();
void menu_draw(uint8_t *frame);
bool menu_pointer(int x, int y, bool pressed);
void menu_toggle();
void menu_close_keyboard();
void menu_page(int delta);
void menu_return_to_finder();
void refresh_overlay();
void refresh_arrow();
void menu_move_arrow(uint8_t *frame);
bool frontlight_on();
void toggle_frontlight();
bool full_screen();
void set_full_screen(bool enabled);

bool disk_shutdown();
void disk_status();
void power_screen(uint8_t *frame,bool ready);

void usb_disk_put(const char *args);
void shared_disk_list();
