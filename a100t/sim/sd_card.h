// Adapted from preserved JMR sim/sim_main.cpp; pin-level SD model.
#pragma once
#include <vector>
#include <string>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
static const unsigned SD_SECTOR = 512;
static const unsigned SD_WRITE_BUSY_BYTES = 8; // NEW: busy 0x00 × N then 0xFF

struct SdCard {
    std::vector<uint8_t> image;
    std::vector<uint8_t> tx;      // queued MISO bytes (FIFO)
    size_t tx_head = 0;
    bool   present = false;
    // bit/byte engine
    bool     prev_sck = false;
    bool     prev_cs_n = true;
    unsigned bit_i = 0;
    uint8_t  tx_byte = 0xFF;
    uint8_t  rx_byte = 0;
    // NEW: hold last MISO between SCK edges — required once spi_div>0 (multi-cycle
    // half-period). tick() resets a local miso=1 each call; without hold the master
    // always samples 0xFF on the falling half and init/R1 times out.
    uint8_t  miso_hold = 1;
    // frame / data phases: 0=cmd 1=write_token 2=write_data 3=write_crc
    int      rx_mode = 0;
    uint8_t  cmd_buf[6];
    unsigned cmd_len = 0;
    uint32_t write_lba = 0;
    std::vector<uint8_t> write_buf;
    unsigned write_crc_left = 0;
    // card state (mirrors SdSpiCard)
    bool app_cmd = false;
    bool idle = true;
    bool initialised = false;
    unsigned acmd41_count = 0; // NEW: require ≥2 ACMD41 before leaving idle
    // NEW: SCK edges seen with CS high. A real card needs ≥74 of them after
    // power-up before it answers anything, so CMD0 is ignored until then.
    unsigned wake_clocks = 0;
    // NEW Phase6: lean activity counters for the "SD?" progress readout
    unsigned long reads = 0, writes = 0;
    // Test-only pin-level fault: accept the first CMD17, withhold its token.
    // Subsequent reads work so regression can also verify recovery without reset.
    bool drop_next_read_token = std::getenv("JMR_SD_DROP_FIRST_READ_TOKEN") &&
        std::string(std::getenv("JMR_SD_DROP_FIRST_READ_TOKEN")) == "1";
    uint32_t last_lba = 0;
    // Optional sector trace (JMR_SD_LOG=<path>) — one "R/W <lba>" line each
    FILE *log = nullptr;

    void push(uint8_t b) { tx.push_back(b); }

    uint8_t pop() {
        if (tx_head < tx.size()) {
            uint8_t b = tx[tx_head++];
            if (tx_head == tx.size()) { tx.clear(); tx_head = 0; }
            return b;
        }
        return 0xFF;
    }

    void clear_tx() { tx.clear(); tx_head = 0; }

    uint8_t r1_for(unsigned index) {
        if (index == 55) { app_cmd = true; return idle ? 0x01 : 0x00; }
        if (app_cmd) {
            app_cmd = false;
            // NEW: first ACMD41 stays idle (0x01); second clears idle
            if (index == 41) {
                acmd41_count++;
                if (acmd41_count >= 2) {
                    initialised = true;
                    idle = false;
                    return 0x00;
                }
                return 0x01;
            }
        }
        if (index == 0) return 0x01;
        if (index == 8) return 0x01;
        if (index == 58) return 0x00;
        if (index == 17 || index == 24) return initialised ? 0x00 : 0x01;
        if (index == 13) return 0x00;
        return 0x04;
    }

    void handle_command() {
        unsigned index = cmd_buf[0] & 0x3F;
        uint32_t arg = ((uint32_t)cmd_buf[1] << 24) | ((uint32_t)cmd_buf[2] << 16) |
                       ((uint32_t)cmd_buf[3] << 8) | (uint32_t)cmd_buf[4];
        uint8_t crc = cmd_buf[5];
        // NEW: reject CMD0 without CRC7 0x95; reject zero CRC on any CMD
        // NEW: no answer at all until the card has been clocked awake, which is
        // exactly how hardware behaves and what the old master never did.
        if (index == 0 && wake_clocks < 74) return;
        if (index == 0 && crc != 0x95) { push(0x09); return; }
        if (crc == 0x00) { push(0x09); return; }
        uint8_t r1 = r1_for(index);
        push(r1);
        if (index == 8) {
            push(0x00); push(0x00); push(0x01); push(std::getenv("JMR_SD_BAD_R7") ? 0xAB : 0xAA);   // R7 echo
        } else if (index == 58) {
            push(std::getenv("JMR_SD_BAD_OCR") ? 0x80 : 0xC0); push(0xFF); push(0x80); push(0x00);
        } else if (index == 17 && r1 == 0x00) {
            size_t off = (size_t)arg * SD_SECTOR;
            reads++;
            last_lba = arg;
            if (log) std::fprintf(log, "R %u\n", arg);
            if (drop_next_read_token) {
                drop_next_read_token = false;
                return;
            }
            push(0xFE);
            for (unsigned i = 0; i < SD_SECTOR; i++)
                push(off + i < image.size() ? image[off + i] : 0x00);
            push(0xFF); push(0xFF);                           // CRC16 (unchecked)
        } else if (index == 24 && r1 == 0x00) {
            write_lba = arg;
            writes++;
            last_lba = arg;
            if (log) std::fprintf(log, "W %u\n", arg);
            rx_mode   = 1;                                    // wait for 0xFE
        }
        if (index == 0) { idle = true; initialised = false; acmd41_count = 0; }
    }

    void byte_done() {
        if (rx_mode == 0) {
            // Skip 0xFF pad clocks that precede a command start bit.
            if (cmd_len == 0 && rx_byte == 0xFF) return;
            cmd_buf[cmd_len++] = rx_byte;
            if (cmd_len >= 6) { handle_command(); cmd_len = 0; }
        } else if (rx_mode == 1) {
            if (rx_byte == 0xFE) { rx_mode = 2; write_buf.clear(); }
        } else if (rx_mode == 2) {
            write_buf.push_back(rx_byte);
            if (write_buf.size() >= SD_SECTOR) { rx_mode = 3; write_crc_left = 2; }
        } else {
            if (--write_crc_left == 0) {
                size_t off = (size_t)write_lba * SD_SECTOR;
                if (!std::getenv("MAC_SD_REJECT_WRITE") && off + SD_SECTOR <= image.size())
                    std::memcpy(&image[off], write_buf.data(), SD_SECTOR);
                // NEW: data-response + multi-byte busy (old master that skips
                // busy poll leaves the bus mid-busy / fails a strict card).
                push(std::getenv("MAC_SD_REJECT_WRITE") ? 0x0D : 0x05);
                for (unsigned i = 0; i < SD_WRITE_BUSY_BYTES; i++)
                    push(0x00);
                push(0xFF);
                rx_mode = 0;
            }
        }
    }

    // Called once per simulated clock with the settled pin values.
    void step(bool cs_n, bool sck, bool mosi, uint8_t *miso_out) {
        if (!present) { *miso_out = 1; return; }
        if (cs_n) {
            if (!prev_cs_n) { rx_mode = 0; cmd_len = 0; clear_tx(); }
            // NEW: count the power-up clocks the spec demands with CS de-asserted
            // (see wake_clocks). The master sent only 16, and with CS already low,
            // which this model used to accept and a real card did not -- LOAD
            // failed on the board while every simulation passed.
            if (sck && !prev_sck && wake_clocks < 1000) wake_clocks++;
            bit_i = 0;
            miso_hold = 1;
            *miso_out = 1;
        } else if (sck && !prev_sck) {
            if (bit_i == 0) tx_byte = pop();
            rx_byte = (uint8_t)((rx_byte << 1) | (mosi ? 1 : 0));
            miso_hold = (uint8_t)((tx_byte >> (7 - bit_i)) & 1);
            *miso_out = miso_hold;
            if (++bit_i == 8) { bit_i = 0; byte_done(); }
        } else {
            *miso_out = miso_hold; // NEW: keep bit stable across slow SPI half-periods
        }
        prev_sck  = sck;
        prev_cs_n = cs_n;
    }
};
