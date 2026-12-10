#pragma once
#include <stdint.h>

struct PairingView {
    bool visible;
    char status[72], selected[48];
};
PairingView pairing_view();
void bluetooth_begin();
void bluetooth_tick();
void bluetooth_toggle();
void bluetooth_scan();
void bluetooth_next();
void bluetooth_select();
void bluetooth_pointer(int dx,int dy,bool down);

void bluetooth_counts();
