// SPDX-License-Identifier: GPL-2.0-only
#include <Arduino.h>
#include <BoardConfig.h>
#include <EInkDisplay.h>
#include <InputManager.h>
#include <FrontlightManager.h>
#include <Preferences.h>
#include <Rtc.h>
#include <sys/time.h>
#include <PowerManager.h>
#include <driver/gpio.h>
#include <atomic>
#include <XteinkDetect.h>
#include "mac.h"
#include "bluetooth.h"
#include "library.h"

extern "C" const uint8_t mac_rom[];
static constexpr int width = 512, height = 342, stride = width / 8;
static constexpr int left = (800 - width) / 2, top = (480 - height) / 2;
static EInkDisplay display(-1, -1, -1, -1, -1, -1);
static InputManager input;
static FrontlightManager frontlight;
static SemaphoreHandle_t lock;
static TaskHandle_t renderer;
static std::atomic<bool> stopping{false}, storageClosed{false};
static uint8_t *latest, *guest;
static bool requestFast;
static bool supported;
static uint8_t *scaledSource;
static bool revision02;
static std::atomic<unsigned> cleanups{0};
static uint32_t phases[8];
static unsigned long refreshCount;
static int mouseX=256, mouseY=171;

static Preferences preferences;
static std::atomic<bool> wide{true};
// The 512-to-800 ratio repeats every 25 output bytes (16 input bytes).
struct ScaleByte { uint8_t source, first[256], second[256]; };
static ScaleByte scaleBytes[25];
static void initScaler() {
    for(int b=0;b<25;++b) {
        auto &m=scaleBytes[b];
        m.source=(8*b*16/25)/8;
        for(int bit=0;bit<8;++bit) {
            int x=(8*b+bit)*16/25;
            auto &table=x/8==m.source ? m.first : m.second;
            for(int v=0;v<256;++v)
                if(v & (128>>(x%8))) table[v]|=128>>bit;
        }
    }
}
bool frontlight_on() { return frontlight.brightness()!=0; }
void toggle_frontlight() {
    if (frontlight_on()) frontlight.off(); else frontlight.on();
}

bool full_screen() { return wide.load(); }
void set_full_screen(bool enabled) {
    if(wide.exchange(enabled)!=enabled) preferences.putBool("full",enabled);
}
static void panelPixels(uint8_t *panel,const uint8_t *frame,bool full,const uint8_t *previous=nullptr) {
    if(!full) {
        if(!previous) memset(panel,255,48000);
        for(int y=0;y<height;++y) {
            if(previous && !memcmp(frame+y*stride,previous+y*stride,stride)) continue;
            for(int x=0;x<stride;++x) panel[(y+top)*100+left/8+x]=~frame[y*stride+x];
        }
        return;
    }
    for(int y=0;y<480;++y) {
        const uint8_t *row=frame+(y*height/480)*stride;
        if(previous && !memcmp(row,previous+(row-frame),stride)) continue;
        uint8_t *out=panel+y*100;
        if(y && y*height/480==(y-1)*height/480) {
            memcpy(out,out-100,100);
            continue;
        }
        for(int group=0;group<4;++group,row+=16) {
            for(const auto &m:scaleBytes) {
                uint8_t ink=m.first[row[m.source]];
                if(m.source<15) ink|=m.second[row[m.source+1]];
                *out++=~ink;
            }
        }
    }
}
static bool panelPoint(int x,int y,int &gx,int &gy) {
    if(full_screen()) { gx=x*width/800; gy=y*height/480; }
    else { gx=x-left; gy=y-top; }
    return gx>=0 && gx<width && gy>=0 && gy<height;
}
void *board_alloc(unsigned bytes) { return heap_caps_calloc(1, bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT); }
void refresh_overlay() {
    xSemaphoreTake(lock, portMAX_DELAY);
    memcpy(latest, guest, stride * height);
    menu_draw(latest);
    xSemaphoreGive(lock);
    xTaskNotifyGive(renderer);
}

void refresh_arrow() {
    xSemaphoreTake(lock,portMAX_DELAY);
    menu_move_arrow(latest);
    xSemaphoreGive(lock);
    xTaskNotifyGive(renderer);
}

void board_frame(const uint8_t *frame) {
    memcpy(guest,frame,stride*height);
    refresh_overlay();
}
static void pointer(int x,int y,bool down) {
    mouseX=x;
    mouseY=y;
    if (!menu_pointer(x,y,down)) mac_mouse(x,y,down);
}

void bluetooth_pointer(int dx,int dy,bool down) {
    mouseX=constrain(mouseX+dx,0,width-1);
    mouseY=constrain(mouseY+dy,0,height-1);
    pointer(mouseX,mouseY,down);
}

static void recordCompletion() {
    xSemaphoreTake(lock,portMAX_DELAY);
    ++refreshCount;
    display.lastRefreshTimings(phases);
    xSemaphoreGive(lock);
}

static void render(void *) {
    bool fast = false;
    int64_t nextCleanUs = 0;
    for (;;) {
        ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
        if (stopping.load()) {
            display.endPulseDrive();
            bool shown=false, lastReady=false;
            for (;;) {
                bool ready=storageClosed.load();
                if (!shown || ready!=lastReady) {
                    power_screen(latest,ready);
                    panelPixels(display.getFrameBuffer(),latest,true);
                    display.displayBuffer(EInkDisplay::FULL_REFRESH);
                    shown=true;
                    lastReady=ready;
                }
                if (ready) break;
                delay(200);
            }
            frontlight.prepareForDeepSleep();
            display.deepSleep();
            for (int pin:{BoardConfig::ACTIVE.power.latch0,BoardConfig::ACTIVE.power.latch1}) {
                if (pin<0 || BoardConfig::latchConflictsWithBus(pin)) continue;
                gpio_set_level(static_cast<gpio_num_t>(pin),1);
                gpio_hold_en(static_cast<gpio_num_t>(pin));
            }
            freeink::PowerManager::powerDownRailsForSleep();
            freeink::PowerManager::deepSleepUntilPowerButton();
        }
        xSemaphoreTake(lock, portMAX_DELAY);
        bool nextFast = requestFast && supported;
        uint8_t *panel = display.getFrameBuffer();
        const bool full=full_screen();
        static bool lastSize=full;
        bool resized=lastSize!=full;
        lastSize=full;
        panelPixels(panel,latest,full,refreshCount && !resized ? scaledSource : nullptr);
        if(scaledSource) memcpy(scaledSource,latest,stride*height);
        xSemaphoreGive(lock);
        bool clean = !refreshCount || fast!=nextFast || (resized && !revision02);
        if(fast!=nextFast) {
            fast=nextFast;
            display.setFastRefreshDiffWindow(fast);
            display.setFastRefreshDuScale(fast ? 40 : 0);
            display.setDisplaySpiHz(fast ? 20000000 : 0);
            display.setFastRefreshTuning(0,fast ? 0x0F : 0);
        }
        bool periodicClean=fast && !revision02 && esp_timer_get_time()>=nextCleanUs;
        display.displayBuffer(clean ? EInkDisplay::FULL_REFRESH :
                              periodicClean ? EInkDisplay::HALF_REFRESH : EInkDisplay::FAST_REFRESH);
        if (clean || periodicClean) nextCleanUs = esp_timer_get_time() + 60000000;
        if (clean) ++cleanups;
        recordCompletion();
        delay(1);
    }
}

static void sleepReader() {
    bool closed=disk_shutdown();
    storageClosed.store(closed);
    stopping.store(true);
    xTaskNotifyGive(renderer);
    while (!closed) {
        Serial.println("microSD shutdown failed, retrying");
        delay(1000);
        closed=disk_shutdown();
        storageClosed.store(closed);
    }
    for (;;) delay(1000);
}

static Rtc rtc;
static constexpr char eastern[] = "EST5EDT,M3.2.0/2,M11.1.0/2";
static void setSystemClock(time_t epoch) {
    timeval value={epoch,0};
    settimeofday(&value,nullptr);
}
static void startClock() {
    // The battery-backed chip stores UTC. Decode it before selecting local time.
    setenv("TZ","UTC0",1);
    tzset();
    Rtc::DateTime dt;
    if (rtc.begin() && rtc.now(dt)) {
        tm fields={};
        fields.tm_year=dt.year-1900;
        fields.tm_mon=dt.month-1;
        fields.tm_mday=dt.day;
        fields.tm_hour=dt.hour;
        fields.tm_min=dt.minute;
        fields.tm_sec=dt.second;
        setSystemClock(mktime(&fields));
    }
    setenv("TZ",eastern,1);
    tzset();
}
uint32_t board_mac_time() {
    time_t epoch=time(nullptr);
    static time_t previous=-1;
    static uint32_t macTime;
    if (epoch!=previous) {
        tm local;
        localtime_r(&epoch,&local);
        macTime=uint32_t(epoch+2082844800LL-(local.tm_isdst>0?4:5)*3600);
        previous=epoch;
    }
    return macTime;
}
static void syncClock(const char *number) {
    char *end;
    time_t epoch=strtoll(number,&end,10);
    if (*end || epoch<946684800 || epoch>2212127999LL) {
        Serial.println("Invalid clock value");
        return;
    }
    tm utc;
    gmtime_r(&epoch,&utc);
    Rtc::DateTime dt={uint16_t(utc.tm_year+1900),uint8_t(utc.tm_mon+1),
        uint8_t(utc.tm_mday),uint8_t(utc.tm_hour),uint8_t(utc.tm_min),
        uint8_t(utc.tm_sec),uint8_t(utc.tm_wday)};
    if (!rtc.set(dt)) {
        Serial.println("RTC write failed");
        return;
    }
    setSystemClock(epoch);
    Serial.printf("RTC set to %lld UTC epoch seconds\n",(long long)epoch);
}

static void command(const char *line) {
    int x, y, down;
    unsigned key;
    if (sscanf(line, "mouse %d %d %d", &x, &y, &down) == 3 &&
        x >= 0 && x < width && y >= 0 && y < height) {
        pointer(x, y, down);
    } else if (sscanf(line,"touch %d %d %d",&x,&y,&down)==3 &&
               x>=0 && x<800 && y>=0 && y<480) {
        int gx,gy;
        bool inside=panelPoint(x,y,gx,gy);
        // A size change on press can move release into the new screen margin.
        if(inside || !down) pointer(constrain(gx,0,width-1),constrain(gy,0,height-1),down);
    } else if (!strcmp(line,"bt")) {
        bluetooth_toggle();
    } else if (!strcmp(line,"bt-next") && pairing_view().visible) {
        bluetooth_next();
    } else if (!strcmp(line,"bt-select") && pairing_view().visible) {
        bluetooth_select();
    } else if (!strcmp(line,"bt-status")) {
        auto v=pairing_view();
        bluetooth_counts();
        Serial.printf("bt visible=%d %s %s\n",v.visible,v.status,v.selected);
    } else if (!strcmp(line,"panel")) {
        uint8_t *snapshot=(uint8_t *)board_alloc(48000);
        if(snapshot) {
            xSemaphoreTake(lock,portMAX_DELAY);
            panelPixels(snapshot,latest,full_screen());
            xSemaphoreGive(lock);
            for(int i=0;i<48000;++i) snapshot[i]=~snapshot[i];
            Serial.print("P4\n800 480\n");
            Serial.write(snapshot,48000);
            free(snapshot);
        }
    } else if (sscanf(line, "key %x %d", &key, &down) == 2 && key < 128) {
        mac_key(key, down);
    } else if (!strcmp(line, "fast") || !strcmp(line, "window") || !strcmp(line, "stock")) {
        xSemaphoreTake(lock, portMAX_DELAY);
        requestFast = supported && strcmp(line, "stock");
        Serial.println(requestFast ? "fast-window selected" : "stock selected");
        xSemaphoreGive(lock);
        xTaskNotifyGive(renderer);
    } else if (!strcmp(line, "frame")) {
        xSemaphoreTake(lock, portMAX_DELAY);
        Serial.print("P4\n512 342\n");
        Serial.write(latest, stride * height);
        xSemaphoreGive(lock);
    } else if (!strncmp(line,"clock-set ",10)) {
        syncClock(line+10);
    } else if (!strcmp(line,"clock")) {
        time_t now=time(nullptr);
        tm local;
        localtime_r(&now,&local);
        char stamp[32];
        strftime(stamp,sizeof(stamp),"%Y-%m-%d %H:%M:%S %Z",&local);
        Serial.println(stamp);
    } else if (!strncmp(line,"disk-put ",9)) {
        usb_disk_put(line+9);
    } else if (!strcmp(line,"disk-usb")) {
        Serial.println("X4USB 2");
    } else if (!strcmp(line,"disk-list")) {
        shared_disk_list();
    } else if (!strcmp(line,"sd-status")) {
        disk_status();
    } else if (!strcmp(line, "status")) {
        xSemaphoreTake(lock, portMAX_DELAY);
        const char *controller = display.getControllerName();
        if (!controller && BoardConfig::ACTIVE.displayController == BoardConfig::DisplayController::UC8279)
            controller = "UC8279";
        Serial.printf("panel=%s variant=%02x fast_supported=%d requested_fast=%d cleans=%u fullscreen=%d refreshes=%lu ms=%lu completed=%lu bytes=%lu setup_us=%lu wave_us=%lu transfer_us=%lu waveform=%s\n",
                      controller ? controller : "unknown", BoardConfig::ACTIVE.displayControllerVariant,
                      supported, requestFast, cleanups.load(), full_screen(), refreshCount, millis(),
                      (unsigned long)phases[6],(unsigned long)phases[5],(unsigned long)phases[2],(unsigned long)phases[3],
                      (unsigned long)(phases[1]+phases[4]), requestFast ? "fixed-du" : "factory");
        xSemaphoreGive(lock);
        const auto &pins=BoardConfig::ACTIVE.frontlight;
        Serial.printf("Frontlight %u%% cool_pwm=%lu warm_pwm=%lu\n",frontlight.brightness(),
                      (unsigned long)ledcRead(pins.gpio),(unsigned long)ledcRead(pins.gpioWarm));
    }
}

void board_tick() {
    static int64_t next;
    static bool touching;
    static char line[192];
    static size_t used;
    while (Serial.available()) {
        int ch = Serial.read();
        if (ch == '\n') {
            line[used] = 0;
            command(line);
            used = 0;
        } else if (ch != '\r' && used < sizeof(line) - 1) line[used++] = ch;
    }
    input.update();
    static bool powerArmed=false;
    static uint32_t powerSince=0;
    if (!input.isPowerButtonPhysicallyPressed()) {
        powerArmed=true;
        powerSince=0;
    } else if (powerArmed) {
        if (!powerSince) powerSince=millis();
        if (millis()-powerSince>=1500) sleepReader();
    }
    bluetooth_tick();
    static uint32_t rightSince;
    static bool heldRight, longRight;
    if (input.isPressed(InputManager::BTN_RIGHT)) {
        if (!heldRight) { heldRight=true; longRight=false; rightSince=millis(); }
        if (!longRight && millis()-rightSince>=1200) { longRight=true; bluetooth_toggle(); }
    } else if (heldRight) {
        heldRight=false;
        if (!longRight) {
            if (pairing_view().visible) bluetooth_next(); else menu_page(1);
        }
    }
    static uint32_t leftSince;
    static bool heldLeft, handledLeft;
    if (input.isPressed(InputManager::BTN_LEFT)) {
        if (!heldLeft) {
            heldLeft=true;
            leftSince=millis();
            handledLeft=pairing_view().visible;
            if (handledLeft) bluetooth_select();
        }
        if (!handledLeft && millis()-leftSince>=1500) {
            handledLeft=true;
            menu_return_to_finder();
        }
    } else if (heldLeft) {
        heldLeft=false;
        if (!handledLeft) menu_page(-1);
    }
    float nx, ny;
    if (input.isTouchHeldAt(nx, ny)) {
        int px,py;
        bool inside=panelPoint(int(nx*799),int(ny*479),px,py);
        if (touching || inside) {
            mouseX = constrain(px, 0, width - 1);
            mouseY = constrain(py, 0, height - 1);
            pointer(mouseX, mouseY, 1);
            touching = true;
        }
    } else if (touching) {
        pointer(mouseX, mouseY, 0);
        touching = false;
    }
    int64_t now = esp_timer_get_time();
    next = std::max(next + 16626, now);
    delay(std::max<int64_t>(1, (next - now) / 1000));
}

void setup() {
    BoardConfig::holdPowerRails();
    Serial.setRxBufferSize(4608);  // One complete USB upload block plus its command.
    Serial.begin(115200);
    freeink::applyXteinkDisplayController();
    const bool uc8279=BoardConfig::ACTIVE.displayController == BoardConfig::DisplayController::UC8279;
    // Ink-boy validates its shortened DU waveform only on this panel revision.
    supported=uc8279 && BoardConfig::ACTIVE.displayControllerVariant == 0x68;
    revision02=uc8279 && BoardConfig::ACTIVE.displayControllerVariant==0x02;
    supported=supported || revision02;
    requestFast=supported;
    preferences.begin("mac-display",false);
    wide.store(preferences.getBool("full",true));
    scaledSource=static_cast<uint8_t *>(board_alloc(stride*height));
    initScaler();
    display.begin();
    input.begin();
    frontlight.begin();
    startClock();
    guest = static_cast<uint8_t *>(board_alloc(stride * height));
    latest = static_cast<uint8_t *>(board_alloc(stride * height));
    lock = xSemaphoreCreateMutex();
    if (!latest || !guest || !library_begin() || !lock || !display.getFrameBuffer()) {
        Serial.println("Mac initialization failed: allocation");
        return;
    }
    display.clearScreen();
    if (xTaskCreatePinnedToCore(render, "epaper", 8192, nullptr, 1, &renderer, 0) != pdPASS) {
        Serial.println("Display task allocation failed");
        return;
    }
    bluetooth_begin();
    mac_run(mac_rom);
    sleepReader();
}
void loop() { delay(1000); }
