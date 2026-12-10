// SPDX-License-Identifier: GPL-2.0-only
#include <Arduino.h>
#include <NimBLEDevice.h>
#include <atomic>
#include "bluetooth.h"
#include "hid_input_report.h"
#include "library.h"
#include "mac.h"

namespace {
SemaphoreHandle_t mutex;
QueueHandle_t commands, reports;
PairingView view{};
enum Action { Scan, Connect };
struct Request { Action action; NimBLEAddress address; };
struct Peer { NimBLEAddress address; char name[40]; };
Peer peers[12];
int count, selected;
std::atomic<bool> redraw{false};
struct Report { bool keyboard; uint8_t data[8]; int dx,dy; };
bool keys[128]{};
bool mousePressed;
unsigned pointerMoves, pointerClicks;
std::atomic<unsigned> pointerPackets{0}, shortPackets{0};
std::atomic<bool> releaseKeys{false}, releaseMouse{false};
NimBLEClient *clients[2]{};
std::atomic<NimBLEClient*> keyboards{nullptr}, mice{nullptr};

void message(const char *s) {
    xSemaphoreTake(mutex,portMAX_DELAY);
    snprintf(view.status,sizeof(view.status),"%s",s);
    xSemaphoreGive(mutex);
    Serial.printf("Bluetooth: %s\n",s);
    redraw=true;
}

class Callbacks : public NimBLEClientCallbacks {
    uint32_t onPassKeyDisplay(NimBLEConnInfo&) override {
        uint32_t pin=esp_random()%1000000;
        char msg[60];
        snprintf(msg,sizeof(msg),"Type %06lu on the keyboard, then Return.",(unsigned long)pin);
        message(msg);
        return pin;
    }
    void onDisconnect(NimBLEClient *client,int reason) override {
        Serial.printf("BLE disconnect peer=%s reason=%d\n",client->getPeerAddress().toString().c_str(),reason);
        auto *expected=client;
        if (keyboards.compare_exchange_strong(expected,nullptr)) releaseKeys=true;
        expected=client;
        if (mice.compare_exchange_strong(expected,nullptr)) releaseMouse=true;
        message("Disconnected");
    }
} callbacks;

void notify(NimBLERemoteCharacteristic *ch,uint8_t *data,size_t len,bool) {
    Report r{};
    r.keyboard=ch->getUUID()==NimBLEUUID((uint16_t)0x2a22);
    if (!r.keyboard) ++pointerPackets;
    if ((r.keyboard && len!=8) || (!r.keyboard && len<3)) return;
    memcpy(r.data,data,r.keyboard ? 8 : 3);
    if (!r.keyboard) { r.dx=int8_t(data[1]); r.dy=int8_t(data[2]); }
    if (!xQueueSend(reports,&r,0)) {
        if (r.keyboard) releaseKeys=true;
        else releaseMouse=true;
    }
}

// NimBLE can return success without enabling notifications when a CCCD is absent.
bool subscribeInput(NimBLERemoteCharacteristic *ch, NimBLERemoteCharacteristic::notify_callback callback) {
    return ch && ch->canNotify() && ch->getDescriptor(NimBLEUUID((uint16_t)0x2902)) &&
           ch->subscribe(true,callback);
}

void findPeers() {
    message("Searching for keyboards and mice...");
    auto scan=NimBLEDevice::getScan();
    auto results=scan->getResults(4000);
    xSemaphoreTake(mutex,portMAX_DELAY);
    count=selected=0;
    for (int i=0;i<results.getCount() && count<12;++i) {
        auto device=results.getDevice(i);
        if (!device->isConnectable() || (!device->isAdvertisingService(NimBLEUUID((uint16_t)0x1812)) &&
            (device->getAppearance()>>6)!=15)) continue;
        auto &peer=peers[count++];
        peer.address=device->getAddress();
        auto name=device->getName();
        snprintf(peer.name,sizeof(peer.name),"%s",name.empty()?peer.address.toString().c_str():name.c_str());
    }
    xSemaphoreGive(mutex);
    scan->clearResults();
    message(count?"Choose a device":"No HID devices found. Select to scan again.");
}

void connectPeer(const NimBLEAddress &addr,bool reconnect) {
    for (auto *c:clients) {
        if (c && c->isConnected() && (c->getPeerAddress()==addr || c->getConnInfo().getIdAddress()==addr)) return;
    }
    NimBLEClient *client=nullptr;
    for (auto &c:clients) {
        if (c && c->isConnected()) continue;
        if (!c) c=NimBLEDevice::createClient();
        client=c;
        break;
    }
    if (!client) { if (!reconnect) message("Two devices are already connected"); return; }
    client->setClientCallbacks(&callbacks,false);
    client->setConnectTimeout(2200);
    if (!reconnect) message("Connecting...");
    if (!client->connect(addr)) { if (!reconnect) message("Connection failed. Try pairing mode again."); return; }
    if (!client->secureConnection()) {
        client->disconnect();
        message("Pairing failed. Check the peripheral.");
        return;
    }
    auto hid=client->getService(NimBLEUUID((uint16_t)0x1812));
    // Refresh once before keeping characteristic pointers. Refreshing later
    // deletes those objects, including the protocol used by boot fallback.
    if (hid) hid->getCharacteristics(true);
    auto protocol=hid?hid->getCharacteristic(NimBLEUUID((uint16_t)0x2a4e)):nullptr;
    bool k=false,m=false;
    if (hid && (!keyboards || !mice)) {
        uint8_t reportMode=1;
        if (protocol) protocol->writeValue(&reportMode,1,protocol->canWrite());
        auto desc=hid->getCharacteristic(NimBLEUUID((uint16_t)0x2a4b));
        auto map=desc?desc->readValue():NimBLEAttValue{};
        Serial.printf("HID map %u bytes\n",unsigned(map.size()));
        Serial.print("HID descriptor ");
        for(size_t i=0;i<map.size();++i) Serial.printf("%02x",map[i]);
        Serial.println();
        for(auto *ch:hid->getCharacteristics(false)) {
            if (ch->getUUID()!=NimBLEUUID((uint16_t)0x2a4d) || !ch->canNotify()) continue;
            auto ref=ch->getDescriptor(NimBLEUUID((uint16_t)0x2908));
            if (!ref) continue;
            auto spec=ref->readValue();
            if (spec.size()!=2 || spec[1]!=1) continue;
            HidInputReport layout;
            if (!layout.parse(map.data(),map.size(),spec[0])) continue;
            if (!mice && layout.hasPointer()) {
                auto pointerInput=[layout](NimBLERemoteCharacteristic*,uint8_t *data,size_t len,bool) {
                    ++pointerPackets;
                    const unsigned needed=std::max({layout.x.bit+layout.x.width,layout.y.bit+layout.y.width,
                                                    layout.button.bit+layout.button.width});
                    if (len<(needed+7)/8) { ++shortPackets; return; }
                    Report r{};
                    r.dx=layout.x.read(data,true);
                    r.dy=layout.y.read(data,true);
                    r.data[0]=layout.button.read(data,false)!=0;
                    if (!xQueueSend(reports,&r,0)) releaseMouse=true;
                };
                if (subscribeInput(ch,pointerInput)) {
                    mice=client;
                    m=true;
                    Serial.printf("Subscribed to pointer report %u\n",spec[0]);
                }
            }
            if (keyboards || !layout.n) continue;
            auto receive=[layout](NimBLERemoteCharacteristic*,uint8_t *data,size_t len,bool) {
                Report r{};
                r.keyboard=true;
                if (layout.decode(data,len,r.data) && !xQueueSend(reports,&r,0)) releaseKeys=true;
            };
            if (subscribeInput(ch,receive)) {
                keyboards=client;
                k=true;
                Serial.printf("Subscribed to keyboard report %u\n",spec[0]);
            }
        }
    }
    if (!k && !m) {
        uint8_t boot=0;
        bool bootSet=protocol && protocol->writeValue(&boot,1,protocol->canWrite());
        if (bootSet) {
            auto kb=hid->getCharacteristic(NimBLEUUID((uint16_t)0x2a22));
            auto ms=hid->getCharacteristic(NimBLEUUID((uint16_t)0x2a33));
            if (kb && !keyboards && subscribeInput(kb,notify)) { keyboards=client; k=true; }
            if (ms && !mice && subscribeInput(ms,notify)) { mice=client; m=true; }
        }
    }
    if (!k && !m) {
        client->disconnect();
        message("No supported keyboard or mouse input");
    } else message(keyboards && mice?"Keyboard and mouse connected":k?"Keyboard connected":"Mouse connected");
}

void worker(void*) {
    if (!NimBLEDevice::init("Macintosh X4 Pro")) {
        message("Bluetooth initialization failed");
        vTaskDelete(nullptr);
        return;
    }
    NimBLEDevice::setSecurityAuth(true,false,true);
    NimBLEDevice::setSecurityIOCap(BLE_HS_IO_DISPLAY_ONLY);
    auto scan=NimBLEDevice::getScan();
    scan->setActiveScan(true);
    scan->setMaxResults(48);
    uint32_t lastRetry=millis()-20000;
    for (;;) {
        Request request;
        if (xQueueReceive(commands,&request,pdMS_TO_TICKS(250))) {
            if (request.action==Scan) findPeers();
            else connectPeer(request.address,false);
        } else if (millis()-lastRetry>=20000 && !pairing_view().visible && (!keyboards || !mice)) {
            lastRetry=millis();
            for (int i=0;i<NimBLEDevice::getNumBonds();++i)
                connectPeer(NimBLEDevice::getBondedAddress(i),true);
        }
    }
}

void request(Action action,NimBLEAddress address={}) {
    Request r{action,address};
    if (!xQueueSend(commands,&r,0)) message("Bluetooth is busy");
}

void updateKeys(const uint8_t *d) {
    // USB HID keyboard usages 04..38 in USB order, mapped to Macintosh key codes.
    static constexpr uint8_t codes[]={
        0x00,0x0b,0x08,0x02,0x0e,0x03,0x05,0x04,0x22,0x26,0x28,0x25,0x2e,
        0x2d,0x1f,0x23,0x0c,0x0f,0x01,0x11,0x20,0x09,0x0d,0x07,0x10,0x06,
        0x12,0x13,0x14,0x15,0x17,0x16,0x1a,0x1c,0x19,0x1d,0x24,0x35,0x33,
        0x30,0x31,0x1b,0x18,0x21,0x1e,0x2a,0x2a,0x29,0x27,0x32,0x2b,0x2f,0x2c,0x39
    };
    bool next[128]{};
    for (int i=2;i<8;++i) {
        uint8_t u=d[i];
        if (u>=1 && u<=3) return; // Boot rollover report.
        if (u>=4 && u<4+sizeof(codes)) next[codes[u-4]]=true;
        if (u>=79 && u<=82) { const uint8_t arrows[]={0x7c,0x7b,0x7d,0x7e}; next[arrows[u-79]]=true; }
    }
    const uint8_t mods[]={0x3b,0x38,0x3a,0x37};
    for (int i=0;i<4;++i) next[mods[i]]=(d[0] & (0x11<<i))!=0;
    // Apply modifiers before ordinary key downs.
    for (auto key:mods) if (keys[key]!=next[key]) { mac_key(key,next[key]); keys[key]=next[key]; }
    for (int i=0;i<128;++i) if (keys[i]!=next[i]) { mac_key(i,next[i]); keys[i]=next[i]; }
}
} // namespace

void bluetooth_begin() {
    mutex=xSemaphoreCreateMutex();
    reports=xQueueCreate(64,sizeof(Report));
    commands=xQueueCreate(2,sizeof(Request));
    if (mutex && reports && commands)
        xTaskCreate(worker,"ble-input",8192,nullptr,1,nullptr);
}
PairingView pairing_view() {
    if (!mutex) return {};
    xSemaphoreTake(mutex,portMAX_DELAY);
    PairingView v=view;
    if (count) snprintf(v.selected,sizeof(v.selected),"%d/%d %.34s",selected+1,count,peers[selected].name);
    xSemaphoreGive(mutex);
    return v;
}
void bluetooth_toggle() {
    if (!mutex || !commands) return;
    xSemaphoreTake(mutex,portMAX_DELAY);
    bool opening=view.visible=!view.visible;
    xSemaphoreGive(mutex);
    if (opening) { menu_close_keyboard(); bluetooth_scan(); }
    refresh_overlay();
}
void bluetooth_scan() {
    xSemaphoreTake(mutex,portMAX_DELAY);
    count=selected=0;
    xSemaphoreGive(mutex);
    message("Searching for keyboards and mice...");
    request(Scan);
}
void bluetooth_next() {
    xSemaphoreTake(mutex,portMAX_DELAY);
    if (count) selected=(selected+1)%count;
    xSemaphoreGive(mutex);
    refresh_overlay();
}
void bluetooth_select() {
    xSemaphoreTake(mutex,portMAX_DELAY);
    bool found=count>0;
    NimBLEAddress addr=found?peers[selected].address:NimBLEAddress{};
    xSemaphoreGive(mutex);
    request(found?Connect:Scan,addr);
}
void bluetooth_tick() {
    if (!reports) return;
    Report r;
    for (int i=0;i<64 && xQueueReceive(reports,&r,0);++i) {
        if (r.keyboard) updateKeys(r.data);
        else {
            if (r.dx || r.dy) ++pointerMoves;
            if (!mousePressed && (r.data[0]&1)) ++pointerClicks;
            mousePressed=(r.data[0]&1)!=0;
            bluetooth_pointer(r.dx,r.dy,mousePressed);
        }
    }
    if (releaseKeys.exchange(false)) { uint8_t empty[8]{}; updateKeys(empty); }
    if (releaseMouse.exchange(false) && mousePressed) { mousePressed=false; bluetooth_pointer(0,0,false); }
    if (redraw.exchange(false) && pairing_view().visible) refresh_overlay();
}

void bluetooth_counts() { Serial.printf("moves=%u clicks=%u packets=%u short=%u keyboard=%d mouse=%d\n",pointerMoves,pointerClicks,pointerPackets.load(),shortPackets.load(),keyboards.load()!=nullptr,mice.load()!=nullptr); }
