// Persistent Verilator server for jmr_core — stdin/stdout line protocol.
// Commands:
//   RESET
//   KEY <hexbyte>
//   CLS
//   CHAR <hexbyte>
//   PRINT_FLUSH          — flush queued CHAR buffer (no NL; ACC must not steal)
//   NL                   — host_print_nl (video newline)
//   MEM_WR <addr_hex> <data_hex>
//   MEM_RD <addr_hex>    → DATA <hex>
//   BULK <addr_hex> <hexbytes>  — contiguous hex string; OK n=<count> (max ~4K)
//   SEQ_RUN <entry_hex>
//   SEQ_STOP
//   RUN_PROGRAM          — pulse host_run_program; run until halt/wait/timeout
//   STATUS?              → STATUS running=… halted=… waiting=… upc=… line_addr=… tptr=… acc_kind=… acc=…
//   INPUT_LINE <text>    — NEW Phase2: write 0xB800 buffer + ready (no KEY needed)
//   RUNCLK <n>
//   SCREEN?              → SCREEN:<64*16 chars with \n rows, spaces for blank>
//   COLOR?               → COLOR:<6144 hex digits> packed color plane (3072 B)
//   INK?                 → INK fg=<0..15> bg=<0..15>  (COLOR regs for text glass)
//   TRACE?               → TRACE lines then TRACE_END
//   FLIGHT?              → on-chip dashcam (last 64 µops) then FLIGHT_END
//   CURSOR?              → CURSOR <hex>
//   SD?                  → NEW Phase6: OK present=… reads=… writes=… last_lba=…
//   SD_RELOAD            → NEW: re-read card.img from disk into the SPI model
//   SD_FLUSH             → NEW: write SPI model image back to card.img on disk
//   PING                 → PONG
//   QUIT

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "Vtop.h"
// NEW: tick-free SCREEN?/MEM_RD via verilator public_flat_rd.
// FPGA-SIM: u_mem.ram[]. ASIC-SIM (CF/OpenRAM wrapper): u_mem.u_ram.peek_ram[].
#include "Vtop___024root.h"
#include "verilated.h"

static Vtop *top;
static uint64_t sim_time;

// NEW: host peek into model RAM — zero clocks (must not advance the core).
static inline unsigned jmr_mem_peek(unsigned addr) {
    addr &= 0xFFFFu;
#ifdef JMR_T25_SIM
    // T25: four 16 KB banks (not one public ram[]).
    unsigned oa = addr & 0x3FFFu;
    auto *r = top->rootp;
    switch ((addr >> 14) & 3u) {
        case 0:  return (unsigned)r->jmr_core__DOT__u_mem__DOT__bank0[oa] & 0xFFu;
        case 1:  return (unsigned)r->jmr_core__DOT__u_mem__DOT__bank1[oa] & 0xFFu;
        case 2:  return (unsigned)r->jmr_core__DOT__u_mem__DOT__bank2[oa] & 0xFFu;
        default: return (unsigned)r->jmr_core__DOT__u_mem__DOT__bank3[oa] & 0xFFu;
    }
#elif defined(JMR_ASIC_SIM)
    return (unsigned)top->rootp
               ->jmr_core__DOT__u_mem__DOT__u_ram__DOT__peek_ram[addr] &
           0xFFu;
#else
    return (unsigned)top->rootp->jmr_core__DOT__u_mem__DOT__ram[addr] & 0xFFu;
#endif
}

// NEW Rev C: on the ASIC the colour plane is three OpenRAM 1rw1r macros, not an
// inferred BRAM array (rtl/asic/jmr_color_plane_cf.sv). Storage layout there is
// ONE NIBBLE PER BYTE — chosen so a pixel write is a single byte write via
// wmask0 and SET/RESET stay single-cycle:
//
//   pixel p -> word = p >> 2, lane = p & 3, bank = word >> 9, off = word & 511
//
// These helpers hide that so the COLOR? / COLOR_WR commands are identical on
// both builds. Zero clocks either way.
#ifdef JMR_T25_SIM
// NEW: T25 has no color_plane — COLOR is ?SN; peeks/pokes are no-ops.
static inline unsigned jmr_cp_nib_get(unsigned p) {
    (void)p;
    return 0;
}
static inline void jmr_cp_nib_set(unsigned p, unsigned v) {
    (void)p;
    (void)v;
}
#elif defined(JMR_ASIC_SIM)
static inline unsigned jmr_cp_nib_get(unsigned p) {
    if (p >= 6144u) return 0;
    unsigned word = p >> 2, lane = p & 3u, off = word & 511u;
    auto *r = top->rootp;
    uint32_t w;
    switch (word >> 9) {
        case 0:  w = r->jmr_core__DOT__u_color__DOT__u_cp_ram__DOT__u_cp0__DOT__mem[off]; break;
        case 1:  w = r->jmr_core__DOT__u_color__DOT__u_cp_ram__DOT__u_cp1__DOT__mem[off]; break;
        default: w = r->jmr_core__DOT__u_color__DOT__u_cp_ram__DOT__u_cp2__DOT__mem[off]; break;
    }
    return (w >> (8u * lane)) & 0xFu;
}
static inline void jmr_cp_nib_set(unsigned p, unsigned v) {
    if (p >= 6144u) return;
    unsigned word = p >> 2, lane = p & 3u, off = word & 511u;
    auto *r = top->rootp;
    uint32_t mask = 0xFFu << (8u * lane);
    uint32_t val  = (v & 0xFu) << (8u * lane);
    switch (word >> 9) {
        case 0: { auto &m = r->jmr_core__DOT__u_color__DOT__u_cp_ram__DOT__u_cp0__DOT__mem[off];
                  m = (m & ~mask) | val; break; }
        case 1: { auto &m = r->jmr_core__DOT__u_color__DOT__u_cp_ram__DOT__u_cp1__DOT__mem[off];
                  m = (m & ~mask) | val; break; }
        default:{ auto &m = r->jmr_core__DOT__u_color__DOT__u_cp_ram__DOT__u_cp2__DOT__mem[off];
                  m = (m & ~mask) | val; break; }
    }
}
#else
static inline unsigned jmr_cp_nib_get(unsigned p) {
    return (unsigned)top->rootp->jmr_core__DOT__u_color__DOT__ram[p] & 0xFu;
}
static inline void jmr_cp_nib_set(unsigned p, unsigned v) {
    top->rootp->jmr_core__DOT__u_color__DOT__ram[p] = v & 0xFu;
}
#endif

// NEW: color plane peek — pack two 4-bit cells → one host byte (FM parity)
static inline unsigned jmr_color_peek(unsigned idx) {
    if (idx >= 3072u)
        return 0;
    // even x = low nibble, odd x = high (matches FM video_engine packing)
    unsigned lo = jmr_cp_nib_get(idx * 2u);
    unsigned hi = jmr_cp_nib_get(idx * 2u + 1u);
    return (hi << 4) | lo;
}

// NEW: host poke one packed color byte (for interim host LINE / SET parity)
static inline void jmr_color_poke(unsigned idx, unsigned byte) {
    if (idx >= 3072u)
        return;
    jmr_cp_nib_set(idx * 2u, byte & 0xFu);
    jmr_cp_nib_set(idx * 2u + 1u, (byte >> 4) & 0xFu);
}

// ---------------------------------------------------------------------------
// NEW Phase6: SPI-slave microSD card model backed by card.img.
//
// Bit-level port of hardware_model/sd_spi.py (CMD0 / CMD8 / CMD55 / ACMD41 /
// CMD58 / CMD17 / CMD24 — what rtl/phys/sd_spi_master.sv issues).  The
// master is SPI mode 0; MISO is sampled while SCK is high.  The model samples
// MOSI and presents the next MISO bit on the observed SCK rising edge.
//
// NEW: tightened vs a permissive master — ACMD41 stays idle until the 2nd try,
// CMD24 asserts multi-byte busy before 0xFF, CMD0 requires CRC 0x95.
//
// Writes stay in this in-memory image until SD_FLUSH (host SAVE uses
// SD_RELOAD after rewriting card.img on disk so both views stay one disk).
// Without SD_FLUSH, repeated parity runs always start from the same volume.
// ---------------------------------------------------------------------------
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
                if (off + SD_SECTOR <= image.size())
                    std::memcpy(&image[off], write_buf.data(), SD_SECTOR);
                // NEW: data-response + multi-byte busy (old master that skips
                // busy poll leaves the bus mid-busy / fails a strict card).
                push(0x05);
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

static SdCard sd;
// NEW: path of the image currently loaded — SD_RELOAD / SD_FLUSH need it.
static std::string sd_path;

static void sd_load_image() {
    const char *logp = std::getenv("JMR_SD_LOG");
    if (logp && !sd.log) {
        sd.log = std::fopen(logp, "w");
        if (sd.log) std::setvbuf(sd.log, nullptr, _IOLBF, 0);
    }
    const char *env = std::getenv("JMR_CARD_IMG");
    const char *paths[] = {env, "../card.img", "card.img", "../../card.img"};
    for (const char *p : paths) {
        if (!p) continue;
        FILE *f = std::fopen(p, "rb");
        if (!f) continue;
        std::fseek(f, 0, SEEK_END);
        long n = std::ftell(f);
        std::fseek(f, 0, SEEK_SET);
        if (n > 0) {
            sd.image.resize((size_t)n);
            size_t got = std::fread(sd.image.data(), 1, (size_t)n, f);
            sd.image.resize(got);
            sd.present = got >= SD_SECTOR;
        }
        std::fclose(f);
        if (sd.present) {
            // NEW: remember path so host SAVE → SD_RELOAD / adventure → SD_FLUSH
            // share one durable card.img with PYTHON and the real µSD.
            sd_path = p;
            return;
        }
    }
}

static bool sd_flush_image() {
    if (sd_path.empty() || sd.image.empty()) return false;
    FILE *f = std::fopen(sd_path.c_str(), "wb");
    if (!f) return false;
    size_t got = std::fwrite(sd.image.data(), 1, sd.image.size(), f);
    std::fclose(f);
    return got == sd.image.size();
}

// NEW: JMR_STANDALONE=1 asserts jmr_core.standalone_mode so console_engine owns
// the screen / keyboard / LOAD, exactly like the board running on VGA + USB
// keyboard with no tether. Default 0 leaves every host-driven test unchanged.
// Re-driven every tick on purpose: standalone_mode is declared with a default
// port value (`= 1'b0`), which Verilator emits as an initial assignment that
// would otherwise clobber a one-shot write from reset_dut().
static bool g_standalone = false;

// NEW: standalone-console state trail. Records console_engine state changes (and
// whether storage ever raised stor_err) so a failing LOAD can be traced to the
// exact transition that reached ST_E0 ("?SN ERROR"). Only collected when
// JMR_STANDALONE is set, so normal runs pay nothing.
static std::vector<int> cons_trail;
static int  cons_last     = -1;
static bool cons_stor_err = false;
// NEW: snapshot of the input line at the instant the console entered its error
// state (ST_E0 / "?SN ERROR"). The state lasts only a few cycles, so polling
// from the host always missed it. JMR_CONS_E0=<state index> arms this.
static int           e0_state    = -1;
static bool          e0_hit      = false;
static unsigned      e0_line_len = 0;
static unsigned char e0_line[128];
static unsigned      e0_tok_pos  = 0;   // tokenizer cursor when it gave up
static unsigned      e0_tok_src_len = 0;
static unsigned char e0_tok_src[128];
static unsigned      cons_lines  = 0;   // times the console classified a line
static int           class_state = -1;  // JMR_CONS_CLASS=<state index>
// NEW: what the console actually commits per program line. LOAD stored bodies
// under the FOLLOWING line's number, so log (line_no, tok_len, insert_a) as the
// record write starts. JMR_CONS_WL=<ST_WL index> arms it.
static int           wl_state = -1;
struct StoreLog { unsigned no, len, at, srclen; };
static std::vector<StoreLog> cons_stores;
// NEW: float_engine step trace (JMR_FTRACE=1). SQR came back as one Newton
// iteration instead of five, and nothing else exposes the microcoded FSM.
static bool g_ftrace = false;
struct FLog { unsigned st, step; unsigned rf0, rf1, q; };
static std::vector<FLog> flogs;

static void tick() {
    top->standalone_mode = g_standalone ? 1 : 0;
    top->clk = 0;
    top->pixel_clk = 0; // NEW: VRAM scanout port B tracks clk in sim
    top->eval();
    // NEW Phase6: card model runs on the settled pin values, so the MISO bit it
    // drives here is stable for the master's sample at the next posedge.
    {
        uint8_t miso = 1;
        sd.step(top->sd_cs_n != 0, top->sd_sck != 0, top->sd_mosi != 0, &miso);
        top->sd_miso = miso;
        top->eval();
    }
    sim_time++;
    top->clk = 1;
    top->pixel_clk = 1; // NEW
    top->eval();
    sim_time++;
    if (g_ftrace && flogs.size() < 400) {   // NEW: divider iteration trace
        // NEW: the divider signals only exist in the SYNTHESIS build. Both
        // builds compile the same float_engine.sv, but the DPI build hands
        // divide to C, so nothing there reads dstate/dv_i/dv_e/dv_q/div_q and
        // Verilator folds them away -- which broke `make sim_server` outright,
        // for a trace that build cannot produce anyway. Probe the sequential
        // divider where it exists and the engine handshake where it does not.
#ifdef JMR_SYNTH_FLOAT
        unsigned ds = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__dstate;
        unsigned di = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__dv_i;
#else
        unsigned ds = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__busy_r;
        unsigned di = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__done_r;
#endif
        if (flogs.empty() || flogs.back().st != ds || flogs.back().step != di) {
            FLog f;
            f.st = ds; f.step = di;
#ifdef JMR_SYNTH_FLOAT
            f.rf0 = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__dv_e;
            f.rf1 = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__dv_q;
            f.q   = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__div_q;
#else
            f.rf0 = 0;
            f.rf1 = 0;
            f.q   = (unsigned)top->rootp->jmr_core__DOT__u_float__DOT__result_r;
#endif
            flogs.push_back(f);
        }
    }
    if (g_standalone) {   // NEW: console state trail (see above)
#ifdef JMR_T25_SIM
        // Shared console_engine (Tang): same `state` as T100 (old t25_console used `st`).
        int s = (int)top->rootp->jmr_core__DOT__u_console__DOT__state;
        if (s != cons_last) {
            cons_last = s;
            if (cons_trail.size() < 100000) cons_trail.push_back(s);
        }
#else
        int s = (int)top->rootp->jmr_core__DOT__u_console__DOT__state;
        if (s != cons_last) {
            cons_last = s;
            if (cons_trail.size() < 100000) cons_trail.push_back(s);
            if (s == class_state) cons_lines++;
            if (s == wl_state && cons_stores.size() < 4000) {
                StoreLog sl;
                sl.no  = (unsigned)top->rootp->jmr_core__DOT__u_console__DOT__line_no;
                sl.len = (unsigned)top->rootp->jmr_core__DOT__u_console__DOT__tok_len;
                sl.at  = (unsigned)top->rootp->jmr_core__DOT__u_console__DOT__insert_a;
                sl.srclen =
                    (unsigned)top->rootp->jmr_core__DOT__u_tok__DOT__src_len;
                cons_stores.push_back(sl);
            }
            if (s == e0_state && !e0_hit) {   // NEW: freeze the offending line
                e0_tok_pos     = (unsigned)top->rootp->jmr_core__DOT__u_tok__DOT__pos;
                e0_tok_src_len = (unsigned)top->rootp->jmr_core__DOT__u_tok__DOT__src_len;
                for (int i = 0; i < 128; i++)
                    e0_tok_src[i] = (unsigned char)(
                        top->rootp->jmr_core__DOT__u_tok__DOT__src[i] & 0xFF);
                e0_hit = true;
                e0_line_len =
                    (unsigned)top->rootp->jmr_core__DOT__u_console__DOT__line_len;
                for (int i = 0; i < 128; i++)
                    e0_line[i] = (unsigned char)(
                        top->rootp->jmr_core__DOT__u_console__DOT__line[i] & 0xFF);
            }
        }
#endif
#ifdef JMR_T25_SIM
        if (top->rootp->jmr_core__DOT__u_stor__DOT__err_r) cons_stor_err = true;
#else
        if (top->rootp->jmr_core__DOT__stor_err) cons_stor_err = true;
#endif
    }
}

static void reset_dut() {
    top->rst_n = 0;
    top->host_cls = 0;
    top->host_char_valid = 0;
    top->host_print_start = 0;
    top->host_print_nl = 0;
    top->host_var_req = 0;
    top->kbd_push = 0;
    top->kbd_pop = 0;
    top->seq_run = 0;
    top->seq_restart = 0;
    top->seq_entry = 0x200;
    top->cond_ext = 0;
    top->float_start = 0;
    top->host_mem_en = 0;
    top->host_mem_we = 0;
    // PCU host start — present after Verilator regenerates Vtop.h
    top->host_run_program = 0;
    // NEW Phase2
    top->host_input_ready = 0;
    top->flight_peek_idx = 0; // NEW: on-chip dashcam peek
    // NEW: Rev B patch host inject (no-op when ENABLE_PATCH_ARCH=0)
    top->host_patch_commit = 0;
    top->host_patch_clear = 0;
    top->host_patch_features = 0;
    top->host_patch_features_we = 0;
    top->forced_factory = (std::getenv("JMR_SIM_FORCED_FACTORY") &&
        std::string(std::getenv("JMR_SIM_FORCED_FACTORY")) == "1") ? 1 : 0;
    top->gpio_user_in = 0;
#ifdef JMR_ASIC_SIM
    top->joy_scl_i = 1;
    top->joy_sda_i = 1;
#endif
    for (int i = 0; i < 10; i++) tick();
    top->rst_n = 1;
    for (int i = 0; i < 5; i++) tick();
}

static std::vector<std::string> trace_buf;

static void drain_trace_cycle() {
    // Skip NOP (opcode 0) — idle/fill spam. Keep TRAP (0xFF) always.
    unsigned op = (unsigned)top->trace_opcode;
    if (top->trace_strobe && (op != 0 || top->seq_trap)) {
        char line[160];
        if (op == 0xFFu) {
            std::snprintf(line, sizeof line,
                          "TRAP uPC=0x%04x bad_op=0x%02x arg=0x%04x",
                          (unsigned)top->trace_upc,
                          (unsigned)(top->trace_arg & 0xFF),
                          (unsigned)top->trace_arg);
        } else {
            std::snprintf(line, sizeof line,
                          "uPC=0x%04x opcode=%u arg=%u arg2=%u cond=%u",
                          (unsigned)top->trace_upc,
                          op,
                          (unsigned)top->trace_arg,
                          (unsigned)top->trace_arg2,
                          (unsigned)top->trace_cond);
        }
        trace_buf.emplace_back(line);
    }
}

static void run_clocks(unsigned n) {
    for (unsigned i = 0; i < n; i++) {
        top->host_cls = 0;
        top->host_char_valid = 0;
        top->host_print_start = 0;
        top->host_print_nl = 0;
        top->kbd_push = 0;
        top->host_mem_en = 0;
        top->seq_restart = 0;
        // Keep host_run_program deasserted every cycle (pulse is one tick only)
        top->host_run_program = 0;
        top->host_input_ready = 0; // NEW Phase2: one-cycle pulse only
        top->host_patch_commit = 0;
        top->host_patch_clear = 0;
        top->host_patch_features_we = 0;
        tick();
        drain_trace_cycle();
    }
}

// NEW: wait until print+video idle (scroll can take ~3k clocks)
static void wait_io_idle() {
    for (unsigned i = 0; i < 20000u; i++) {
        if (!top->host_io_busy)
            return;
        run_clocks(1);
    }
}

static std::string screen_text() {
    // ASCII text + TRS-80 semigraphics (bit7). High bytes are escaped as \xHH
    // for the one-line SCREEN: transport (GUI paints sextants from those cells).
    // Previously bytes>126 became spaces — SET(x,y) filled VRAM but the glass
    // stayed black under SIM.
    std::string out;
    out.reserve(64 * 16 * 4);
    char hex[8];
    for (int row = 0; row < 16; row++) {
        for (int col = 0; col < 64; col++) {
            // NEW: read VRAM straight from the model — ZERO clock ticks.
            // The old dump-port loop (2 ticks x 1024 cells) advanced the
            // machine ~2048 clocks per SCREEN?: under F7/F8 teaching whole
            // statements executed invisibly (µops never traced), so the
            // architecture monitor story skipped them in FPGA-SIM.
            unsigned c = jmr_mem_peek(0xB000u + (unsigned)(row * 64 + col));
            if (c == '\\') {
                out += "\\\\";
            } else if (c >= 0x80u) {
                std::snprintf(hex, sizeof hex, "\\x%02x", c);
                out += hex;
            } else if (c < 32u || c > 126u) {
                out.push_back(' ');
            } else {
                out.push_back((char)c);
            }
        }
        out += "\\n";
    }
    return out;
}

static unsigned parse_hex(const std::string &s) {
    return (unsigned)std::strtoul(s.c_str(), nullptr, 0);
}

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    top = new Vtop;
    sim_time = 0;
    {   // NEW: standalone console mode (see g_standalone above)
        const char *e = std::getenv("JMR_STANDALONE");
        g_standalone = e && *e && std::string(e) != "0";
        const char *e0 = std::getenv("JMR_CONS_E0");
        if (e0 && *e0) e0_state = std::atoi(e0);
        const char *ec = std::getenv("JMR_CONS_CLASS");
        if (ec && *ec) class_state = std::atoi(ec);
        const char *wl = std::getenv("JMR_CONS_WL");
        if (wl && *wl) wl_state = std::atoi(wl);
    }
    {
        const char *ft = std::getenv("JMR_FTRACE");
        if (ft && *ft == '1') g_ftrace = true;
        std::memset(e0_line, 0, sizeof(e0_line));
    }
    sd_load_image();   // NEW Phase6
    reset_dut();
    std::cout << "READY" << std::endl;

    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        std::istringstream iss(line);
        std::string cmd;
        iss >> cmd;
        if (cmd == "QUIT") {
            std::cout << "BYE" << std::endl;
            break;
        } else if (cmd == "PING") {
            std::cout << "PONG" << std::endl;
        } else if (cmd == "RESET") {
            reset_dut();
            trace_buf.clear();
            std::cout << "OK" << std::endl;
        } else if (cmd == "DBG?") {
            // NEW: report the gates that decide whether the standalone RTL
            // console (console_engine) is allowed to run.
            std::cout << "DBG standalone=" << (int)top->standalone_mode
                      << " pcu_running=" << (int)top->pcu_running
                      << " pcu_waiting_input=" << (int)top->pcu_waiting_input
                      << " stor_err=" << (int)cons_stor_err
                      << " cons_state=" << (int)top->rootp
                             ->jmr_core__DOT__u_console__DOT__state
                      << std::endl;
        } else if (cmd == "STOR?") {
            // NEW: storage_engine snapshot. SAVE left the engine in a state where
            // every later LOAD in the same session opened the file and then read
            // nothing, which is invisible from the outside -- these are the
            // registers that decide where a read lands and when it stops.
            auto *r = top->rootp;
            std::cout << "STOR state=" << (int)r->jmr_core__DOT__u_stor__DOT__state
                      << " mode=" << (int)r->jmr_core__DOT__u_stor__DOT__mode_r
                      << " err=" << (int)r->jmr_core__DOT__u_stor__DOT__err_r
                      << " eof=" << (int)r->jmr_core__DOT__u_stor__DOT__eof_r
                      << " mounted=" << (int)r->jmr_core__DOT__u_stor__DOT__mounted
                      << " found=" << (int)r->jmr_core__DOT__u_stor__DOT__found_r
                      << std::hex
                      << " f_size=0x" << r->jmr_core__DOT__u_stor__DOT__f_size
                      << " f_pos=0x" << r->jmr_core__DOT__u_stor__DOT__f_pos
                      << " f_first=0x" << r->jmr_core__DOT__u_stor__DOT__f_first
                      << " cur_clus=0x" << r->jmr_core__DOT__u_stor__DOT__cur_clus
                      << " data_lba=0x" << r->jmr_core__DOT__u_stor__DOT__data_lba
                      << " buf_lba=0x" << r->jmr_core__DOT__u_stor__DOT__buf_lba
                      << " dir_lba=0x" << r->jmr_core__DOT__u_stor__DOT__dir_lba
                      << " fat_start=0x" << r->jmr_core__DOT__u_stor__DOT__fat_start
                      << " data_start=0x" << r->jmr_core__DOT__u_stor__DOT__data_start
                      << std::dec << std::endl;
        } else if (cmd == "TRAIL?") {
            // NEW: console_engine state trail, oldest first (see cons_trail).
            unsigned n = 0;
            iss >> n;
            size_t start = 0;
            if (n && cons_trail.size() > n) start = cons_trail.size() - n;
            std::cout << "TRAIL";
            for (size_t i = start; i < cons_trail.size(); i++)
                std::cout << " " << cons_trail[i];
            std::cout << std::endl;
        } else if (cmd == "FAIL?") {
            // NEW: the line that pushed the console into ST_E0 (see e0_* above).
            std::cout << "FAIL hit=" << (int)e0_hit
                      << " lines=" << cons_lines
                      << " len=" << e0_line_len << " text=";
            for (unsigned i = 0; i < 96; i++) {
                unsigned char c = e0_line[i];
                std::cout << (char)((c >= 32 && c < 127) ? c : '.');
            }
            std::cout << std::endl;
            std::cout << "FAILTOK pos=" << e0_tok_pos
                      << " src_len=" << e0_tok_src_len << " at=";
            if (e0_tok_pos < 128) {
                unsigned char c = e0_tok_src[e0_tok_pos];
                std::cout << "0x" << std::hex << (unsigned)c << std::dec
                          << "('" << (char)((c >= 32 && c < 127) ? c : '.') << "')";
            }
            std::cout << " src=";
            for (unsigned i = 0; i < 96 && i < e0_tok_src_len; i++) {
                unsigned char c = e0_tok_src[i];
                std::cout << (char)((c >= 32 && c < 127) ? c : '.');
            }
            std::cout << std::endl;
        } else if (cmd == "LINE?") {
            // NEW: console_engine's captured input line, to compare against the
            // storage buffer at 0xBB00 (catches an off-by-one BRAM capture).
#ifdef JMR_T25_SIM
            // Shared console_engine: line_len (not old t25_console lnlen).
            std::cout << "LINE len=" << (int)top->rootp
                             ->jmr_core__DOT__u_console__DOT__line_len;
            for (int i = 0; i < 32; i++)
                std::cout << " " << std::hex
                          << (unsigned)(top->rootp
                                 ->jmr_core__DOT__u_console__DOT__line[i] & 0xFF)
                          << std::dec;
            std::cout << std::endl;
#else
            std::cout << "LINE len=" << (int)top->rootp
                             ->jmr_core__DOT__u_console__DOT__line_len;
            for (int i = 0; i < 32; i++)
                std::cout << " " << std::hex
                          << (unsigned)(top->rootp
                                 ->jmr_core__DOT__u_console__DOT__line[i] & 0xFF)
                          << std::dec;
            std::cout << std::endl;
#endif
        } else if (cmd == "FTRACE?") {
            std::cout << "FTRACE n=" << flogs.size();
            for (size_t i = 0; i < flogs.size(); i++)
                std::cout << " " << flogs[i].st << "/" << flogs[i].step
                          << ":" << std::hex << flogs[i].rf0
                          << "," << flogs[i].rf1 << "," << flogs[i].q << std::dec;
            std::cout << std::endl;
        } else if (cmd == "FTRACE_CLEAR") {
            flogs.clear();
            std::cout << "OK" << std::endl;
        } else if (cmd == "STORE?") {
            // NEW: one line per committed record (see cons_stores).
            unsigned n = 0;
            iss >> n;
            size_t start = 0;
            if (n && cons_stores.size() > n) start = cons_stores.size() - n;
            std::cout << "STORE n=" << cons_stores.size();
            for (size_t i = start; i < cons_stores.size(); i++)
                std::cout << " " << cons_stores[i].no
                          << ":" << cons_stores[i].len
                          << "@" << std::hex << cons_stores[i].at << std::dec
                          << "/" << cons_stores[i].srclen;
            std::cout << std::endl;
        } else if (cmd == "TRAIL_CLEAR") {
            cons_trail.clear();
            cons_last = -1;
            std::cout << "OK" << std::endl;
        } else if (cmd == "KEY") {
            std::string hx;
            iss >> hx;
            top->kbd_data = parse_hex(hx) & 0xFF;
            top->kbd_push = 1;
            tick();
            drain_trace_cycle();
            top->kbd_push = 0;
            std::cout << "OK" << std::endl;
        } else if (cmd == "CLS") {
            wait_io_idle();
            top->host_cls = 1;
            tick();
            drain_trace_cycle();
            top->host_cls = 0;
            // CLS writes 1024 cells + cursor regs
            run_clocks(2000);
            wait_io_idle();
            std::cout << "OK" << std::endl;
        } else if (cmd == "CHAR") {
            wait_io_idle();
            std::string hx;
            iss >> hx;
            top->host_char = parse_hex(hx) & 0xFF;
            top->host_char_valid = 1;
            tick();
            drain_trace_cycle();
            top->host_char_valid = 0;
            std::cout << "OK" << std::endl;
        } else if (cmd == "PRINT_FLUSH") {
            wait_io_idle();
            top->host_print_start = 1;
            tick();
            drain_trace_cycle();
            top->host_print_start = 0;
            run_clocks(5000);
            wait_io_idle();
            std::cout << "OK" << std::endl;
        } else if (cmd == "NL") {
            // NEW: real newline — empty PRINT_FLUSH wrongly prints ACC I:0 as " 0 "
            wait_io_idle();
            top->host_print_nl = 1;
            tick();
            drain_trace_cycle();
            top->host_print_nl = 0;
            run_clocks(4000);
            wait_io_idle();
            std::cout << "OK" << std::endl;
        } else if (cmd == "MEM_WR") {
            std::string a, d;
            iss >> a >> d;
            // NEW: wait for print/console/video to release the mem mux — host is
            // lowest priority. Without this, OpenRAM ASIC-SIM silently drops pokes.
            wait_io_idle();
            top->host_mem_addr = parse_hex(a) & 0xFFFF;
            top->host_mem_wdata = parse_hex(d) & 0xFF;
            top->host_mem_we = 1;
            top->host_mem_en = 1;
            tick();
            drain_trace_cycle();
            top->host_mem_en = 0;
            top->host_mem_we = 0;
            std::cout << "OK" << std::endl;
        } else if (cmd == "PATCH_COMMIT") {
            // NEW: Rev B — host inject FEATURE_FLAGS then commit (ASIC-SIM/FPGA-SIM)
            // PATCH_COMMIT [flags_hex]   default flags=1 (LIST_RANGE)
            std::string hx;
            unsigned flags = 1u;
            if (iss >> hx)
                flags = parse_hex(hx);
            top->host_patch_features = flags;
            top->host_patch_features_we = 1;
            tick();
            drain_trace_cycle();
            top->host_patch_features_we = 0;
            top->host_patch_commit = 1;
            tick();
            drain_trace_cycle();
            top->host_patch_commit = 0;
            run_clocks(2);
            std::cout << "OK enable=" << (unsigned)top->patch_enable_o
                      << " list_range=" << (unsigned)top->patch_list_range_o
                      << std::endl;
        } else if (cmd == "PATCH_STATUS") {
            std::cout << "OK enable=" << (unsigned)top->patch_enable_o
                      << " list_range=" << (unsigned)top->patch_list_range_o
                      << std::endl;
        } else if (cmd == "BULK") {
            // Contiguous hex string → sequential host_mem writes (max ~4K bytes)
            std::string a, hexbytes;
            iss >> a >> hexbytes;
            unsigned addr = parse_hex(a) & 0xFFFF;
            if (hexbytes.empty() || (hexbytes.size() % 2) != 0 ||
                (hexbytes.size() / 2) > 4096) {
                std::cout << "ERR BULK bad length" << std::endl;
            } else {
                wait_io_idle();
                unsigned count = 0;
                for (size_t i = 0; i + 1 < hexbytes.size(); i += 2) {
                    unsigned byte =
                        (unsigned)std::strtoul(hexbytes.substr(i, 2).c_str(),
                                               nullptr, 16);
                    top->host_mem_addr = (addr + count) & 0xFFFF;
                    top->host_mem_wdata = byte & 0xFF;
                    top->host_mem_we = 1;
                    top->host_mem_en = 1;
                    tick();
                    drain_trace_cycle();
                    top->host_mem_en = 0;
                    top->host_mem_we = 0;
                    count++;
                }
                std::cout << "OK n=" << count << std::endl;
            }
        } else if (cmd == "MEM_RD") {
            // NEW: read the model array directly — ZERO clock ticks.  The old
            // host-port read ticked 2 clocks per byte AND never sampled the
            // trace strobe, so the monitor's memory_stats() walk (sysvars +
            // scalar table = hundreds of bytes per refresh) silently ran the
            // program while F7 said "stopped" (INVADERS kept animating) and
            // the µops retired in those ticks vanished from the µop stream.
            std::string a;
            iss >> a;
            unsigned addr = parse_hex(a) & 0xFFFF;
            unsigned v;
            // SYSVAR_PROGRAM_END is a core register, not RAM. jmr_core serves it
            // on the host read port (that is what the board's UART MEM_RD gets),
            // so this shortcut has to substitute it too or a standalone LOAD
            // looks like a zero-length program to the tether.
            if ((addr & 0xFFE0) == 0xB4E0) {
                // File-service accesses use the real host port and advance the
                // device. Normal debugger peeks remain tick-free.
                top->host_mem_addr = addr;
                top->host_mem_we = 0;
                top->host_mem_en = 1;
                run_clocks(1000);
                v = (unsigned)top->host_mem_rdata;
                top->host_mem_en = 0;
            } else if (addr == 0xBFF0 || addr == 0xBFF1) {
                unsigned pe = (unsigned)top->rootp
                                  ->jmr_core__DOT__program_end_r & 0xFFFF;
                v = (addr == 0xBFF0) ? (pe & 0xFF) : ((pe >> 8) & 0xFF);
            } else {
                v = jmr_mem_peek(addr);
            }
            std::cout << "DATA 0x" << std::hex << v << std::dec << std::endl;
        } else if (cmd == "RUN_PROGRAM") {
            // One-tick pulse then chunked clocks until PCU settles
            // NEW: optional budget (RUN_PROGRAM <clocks>) — GUI F8/F7 teaching
            // starts the program with a tiny burst so the monitor can narrate
            // from the first statement instead of skipping the whole run.
            unsigned max_clocks = 20000000u;  // large programs (STARTREK init)
            {
                std::string budget;
                if (iss >> budget) {
                    unsigned v = (unsigned)std::strtoul(budget.c_str(), nullptr, 0);
                    if (v) max_clocks = v;
                }
            }
            top->host_run_program = 1;
            tick();
            drain_trace_cycle();
            top->host_run_program = 0;
            unsigned clocks = 0;
            const char *status = "timeout";
            while (clocks < max_clocks) {
                unsigned chunk = 1000u;
                if (clocks + chunk > max_clocks)
                    chunk = max_clocks - clocks;
                run_clocks(chunk);
                clocks += chunk;
                if (top->pcu_halted) {
                    status = top->seq_trap ? "trap" : "halted";
                    break;
                }
                if (top->pcu_waiting_input) {
                    status = "waiting";
                    break;
                }
                if (top->seq_trap) {
                    status = "trap";
                    break;
                }
            }
            std::cout << "OK status=" << status << " clocks=" << clocks
                      << std::endl;
            wait_io_idle();
        } else if (cmd == "STEPUOP") {
            // NEW: GUI F7 µop-step — clock until exactly ONE µop retires
            // (trace strobe) and stop the clock right there.  RUNCLK-chunk
            // stepping from the host retired 2-4 µops per press (µops retire
            // every ~2 clocks) and cost a round trip per chunk.  A waiting
            // INPUT with queued keys consumes them and retires INPUT_LINE
            // within the bound; an idle prompt just returns status=limit.
            unsigned clocks = 0;
            const unsigned max_clocks = 20000u;
            size_t start = trace_buf.size();
            const char *status = "limit";
            while (clocks < max_clocks) {
                run_clocks(1);
                clocks++;
                if (trace_buf.size() > start) { status = "uop"; break; }
                if (top->pcu_halted) { status = "halted"; break; }
                if (top->seq_trap) { status = "trap"; break; }
                if (!top->pcu_running) { status = "stopped"; break; }
            }
            std::cout << "OK status=" << status << " clocks=" << clocks
                      << std::endl;
        } else if (cmd == "SOUND?") {
            // NEW V1.6.8: minimal ASIC/FPGA-SIM probe for sound engine + MMIO
            // overlay (PEEK B4D4–B4D6). Not a firehose — one line.
            // Optional: SOUND? FORCE — 2-tick host read of B4D4 through real
            // mem port (exercises sound_mmio_* overlay, unlike MEM_RD peek).
            std::string arg;
            iss >> arg;
            unsigned force_data = 0xFFFF;
            if (arg == "FORCE") {
                wait_io_idle();
                top->host_mem_addr = 0xB4D4;
                top->host_mem_we = 0;
                top->host_mem_en = 1;
                tick();
                drain_trace_cycle();
                // sample after 1-cycle mem latency
                tick();
                drain_trace_cycle();
                force_data = (unsigned)top->host_mem_rdata & 0xFF;
                top->host_mem_en = 0;
            }
#ifdef JMR_T25_SIM
            std::cout << "SOUND run=0 qfull=0 qcnt=0 div=0 mmio_hit=0 mmio_b=0x0";
            if (force_data != 0xFFFF)
                std::cout << " host_b4d4=" << force_data;
            std::cout << std::endl;
#else
            std::cout << "SOUND run="
                      << (unsigned)top->rootp->jmr_core__DOT__sound_running
                      << " qfull="
                      << (unsigned)top->rootp->jmr_core__DOT__sound_q_full
                      << " qcnt="
                      << (unsigned)top->rootp->jmr_core__DOT__u_sound__DOT__q_cnt
                      << " div="
                      << (unsigned)top->rootp->jmr_core__DOT__u_sound__DOT__div_busy
                      << " mmio_hit="
                      << (unsigned)top->rootp->jmr_core__DOT__sound_mmio_hit
                      << " mmio_b=0x" << std::hex
                      << (unsigned)top->rootp->jmr_core__DOT__sound_mmio_byte
                      << std::dec;
            if (force_data != 0xFFFF)
                std::cout << " host_b4d4=" << force_data;
            std::cout << std::endl;
#endif
        } else if (cmd == "STATUS?") {
            // NEW: expose live µPC / PCU pointers / ACC so FPGA-SIM inspectors
            // can animate like PYTHON (not idle FM placeholders).
            std::cout << "STATUS running=" << (top->pcu_running ? 1 : 0)
                      << " halted=" << (top->pcu_halted ? 1 : 0)
                      << " waiting=" << (top->pcu_waiting_input ? 1 : 0)
                      << " trap=" << (top->seq_trap ? 1 : 0)
                      << " upc=0x" << std::hex << (unsigned)top->seq_upc
                      << " line_addr=0x" << (unsigned)top->pcu_line_addr
                      << " tptr=0x" << (unsigned)top->pcu_token_ptr
                      << " acc_kind=0x" << (unsigned)top->acc_kind
                      << " acc=0x" << (unsigned)top->acc_data
                      << " digits=0x" << (unsigned)top->digits_o
                      << " gpio_out=0x" << (unsigned)top->gpio_user_out
                      << " gpio_in=0x" << (unsigned)(top->gpio_user_in & 0xF)
                      // NEW debug: tptr above is the SHARED core token_ptr_r, which
                      // can look right while the PCU's own copy has drifted -- the
                      // PCU only mirrors the sequencer under
                      // (seq_tptr_we && state==ST_RUN_MICRO).  A dispatch entry of 0
                      // sends the sequencer to uPC 0 and traps, so print what the
                      // PCU actually fetched and asked the ROM for.
                      << " pcu_state=" << std::dec
                      << (unsigned)top->rootp->jmr_core__DOT__u_pcu__DOT__state
                      << std::hex
                      << " pcu_tptr=0x"
                      << (unsigned)top->rootp->jmr_core__DOT__u_pcu__DOT__tptr
                      << " pcu_tok=0x"
                      << (unsigned)top->rootp->jmr_core__DOT__u_pcu__DOT__tok_r
                      << " pcu_ilet="
                      << (unsigned)top->rootp->jmr_core__DOT__u_pcu__DOT__implied_let
                      // dispatch_token is (pcu_ilet ? T_LET : pcu_tok); the wires
                      // themselves are optimised away, entry_r is the latched result.
                      << " pcu_entry=0x"
                      << (unsigned)top->rootp->jmr_core__DOT__u_pcu__DOT__entry_r
                      // NEW debug: sticky keyboard BREAK request + the PCU's view of
                      // the sequencer's INPUT stall, so a BREAK that never fires can
                      // be told apart from one that fired and was mis-dispatched.
                      << std::dec
                      << " brk=" << (unsigned)top->rootp->jmr_core__DOT__break_req_r
                      << " stall="
                      << (unsigned)top->rootp->jmr_core__DOT__seq_input_stall
                      << std::endl;
        } else if (cmd == "INPUT_LINE") {
            // NEW Phase2: write INPUT_LINE_BUFFER @ 0xB800 + NUL, pulse ready
            std::string text;
            std::getline(iss, text);
            if (!text.empty() && text[0] == ' ')
                text.erase(0, 1);
            unsigned addr = 0xB800;
            unsigned n = 0;
            for (unsigned char ch : text) {
                if (n >= 255) break;
                top->host_mem_addr = (addr + n) & 0xFFFF;
                top->host_mem_wdata = ch & 0xFF;
                top->host_mem_we = 1;
                top->host_mem_en = 1;
                tick();
                drain_trace_cycle();
                top->host_mem_en = 0;
                top->host_mem_we = 0;
                n++;
            }
            top->host_mem_addr = (addr + n) & 0xFFFF;
            top->host_mem_wdata = 0;
            top->host_mem_we = 1;
            top->host_mem_en = 1;
            tick();
            drain_trace_cycle();
            top->host_mem_en = 0;
            top->host_mem_we = 0;
            top->host_input_ready = 1;
            tick();
            drain_trace_cycle();
            top->host_input_ready = 0;
            run_clocks(500);
            std::cout << "OK n=" << n << std::endl;
        } else if (cmd == "SEQ_RUN") {
            std::string e;
            iss >> e;
            top->seq_entry = parse_hex(e) & 0xFFFF;
            top->seq_restart = 1;
            top->seq_run = 1;
            tick();
            top->seq_restart = 0;
            std::cout << "OK" << std::endl;
        } else if (cmd == "SEQ_STOP") {
            top->seq_run = 0;
            std::cout << "OK" << std::endl;
        } else if (cmd == "RUNCLK") {
            unsigned n = 1;
            iss >> n;
            run_clocks(n);
            std::cout << "OK halted=" << (top->seq_halted ? 1 : 0) << std::endl;
        } else if (cmd == "SCREEN?") {
            // screen_text() already escapes \n / \\ / \xHH for one-line transport
            std::cout << "SCREEN:" << screen_text() << std::endl;
        } else if (cmd == "COLOR?") {
            // NEW: packed color plane hex (3072 bytes) for host glass palette paint
            std::cout << "COLOR:";
            std::cout << std::hex << std::setfill('0');
            for (unsigned i = 0; i < 3072u; i++)
                std::cout << std::setw(2) << jmr_color_peek(i);
            std::cout << std::dec << std::endl;
        } else if (cmd == "COLOR_WR") {
            // NEW: COLOR_WR <byte_idx_hex> <packed_byte_hex> — host LINE paint
            std::string a, d;
            iss >> a >> d;
            jmr_color_poke(parse_hex(a), parse_hex(d) & 0xFF);
            std::cout << "OK" << std::endl;
        } else if (cmd == "INK?") {
            // NEW: COLOR FG/BG for host text ink (gui was stuck phosphor green)
            std::cout << "INK fg=" << (unsigned)(top->color_fg & 0xF)
                      << " bg=" << (unsigned)(top->color_bg & 0xF) << std::endl;
        } else if (cmd == "TRACE?") {
            for (auto &t : trace_buf) std::cout << "TRACE " << t << std::endl;
            trace_buf.clear();
            std::cout << "TRACE_END" << std::endl;
        } else if (cmd == "RESET_PROFILE") {
#ifdef JMR_PROFILE
            // Zero the census so LOAD / typing the program does not pollute the
            // RUN numbers. Writing the RTL counters directly is legitimate here
            // -- they are simulation-only state, not silicon.
            auto *rp = top->rootp;
            for (int i = 0; i < 32; i++) {
                rp->jmr_core__DOT__u_seq__DOT__prof_state_cyc[i] = 0;
                rp->jmr_core__DOT__u_pcu__DOT__prof_pcu_state_cyc[i] = 0;
            }
            for (int i = 0; i < 256; i++)
                rp->jmr_core__DOT__u_seq__DOT__prof_op_cyc[i] = 0;
            for (int i = 0; i < 128; i++)
                rp->jmr_core__DOT__u_expr__DOT__prof_expr_state_cyc[i] = 0;
            rp->jmr_core__DOT__u_expr__DOT__prof_evals = 0;
            rp->jmr_core__DOT__u_seq__DOT__prof_uops = 0;
            rp->jmr_core__DOT__u_seq__DOT__prof_busy_cyc = 0;
            rp->jmr_core__DOT__u_seq__DOT__prof_wait_busy = 0;
            rp->jmr_core__DOT__u_seq__DOT__prof_wait_idle = 0;
            rp->jmr_core__DOT__prof_busy_expr  = 0;
            rp->jmr_core__DOT__prof_busy_var   = 0;
            rp->jmr_core__DOT__prof_busy_flow  = 0;
            rp->jmr_core__DOT__prof_busy_str   = 0;
            rp->jmr_core__DOT__prof_busy_arr   = 0;
            rp->jmr_core__DOT__prof_busy_print = 0;
            rp->jmr_core__DOT__prof_busy_stor  = 0;
            rp->jmr_core__DOT__prof_busy_float = 0;
            for (int i = 0; i < 256; i++)
                rp->jmr_core__DOT__u_seq__DOT__prof_waitidle_op[i] = 0;
            rp->jmr_core__DOT__u_pcu__DOT__prof_stmts = 0;
            rp->jmr_core__DOT__u_pcu__DOT__prof_pcu_stall = 0;
#endif
            std::cout << "OK" << std::endl;
        } else if (cmd == "STATEHIST?") {
#ifdef JMR_PROFILE
            // Per-state / per-opcode cycle census from the RTL (JMR_PROFILE
            // build only). This is the measurement the speed work is supposed
            // to be driven by -- functional_model/cycle_counter.py is a COST
            // MODEL, an estimate, not what the silicon actually does.
            //
            // One line per non-zero bucket so the reader can pipe it straight
            // into sort/awk. Names live host-side in tools/profile_cycles.py:
            // an index here is the enum ordinal, and keeping the table in one
            // place stops it drifting the way the sibling project's vm_sname[]
            // did (four tail states printed "sname=?" for a week).
            auto *r = top->rootp;
            for (int i = 0; i < 32; i++) {
                uint64_t v = r->jmr_core__DOT__u_seq__DOT__prof_state_cyc[i];
                if (v) std::cout << "SEQ_STATE " << i << " " << v << std::endl;
            }
            for (int i = 0; i < 256; i++) {
                uint64_t v = r->jmr_core__DOT__u_seq__DOT__prof_op_cyc[i];
                if (v) std::cout << "SEQ_OP " << i << " " << v << std::endl;
            }
            for (int i = 0; i < 32; i++) {
                uint64_t v = r->jmr_core__DOT__u_pcu__DOT__prof_pcu_state_cyc[i];
                if (v) std::cout << "PCU_STATE " << i << " " << v << std::endl;
            }
            for (int i = 0; i < 128; i++) {
                uint64_t v = r->jmr_core__DOT__u_expr__DOT__prof_expr_state_cyc[i];
                if (v) std::cout << "EXPR_STATE " << i << " " << v << std::endl;
            }
            std::cout << "EXPR_EVALS " << (uint64_t)r->jmr_core__DOT__u_expr__DOT__prof_evals << std::endl;
            std::cout << "SEQ_UOPS "   << (uint64_t)r->jmr_core__DOT__u_seq__DOT__prof_uops     << std::endl;
            std::cout << "SEQ_BUSY "   << (uint64_t)r->jmr_core__DOT__u_seq__DOT__prof_busy_cyc << std::endl;
            std::cout << "SEQ_WAIT_BUSY " << (uint64_t)r->jmr_core__DOT__u_seq__DOT__prof_wait_busy << std::endl;
            std::cout << "SEQ_WAIT_IDLE " << (uint64_t)r->jmr_core__DOT__u_seq__DOT__prof_wait_idle << std::endl;
            std::cout << "BUSY_expr "  << (uint64_t)r->jmr_core__DOT__prof_busy_expr  << std::endl;
            std::cout << "BUSY_var "   << (uint64_t)r->jmr_core__DOT__prof_busy_var   << std::endl;
            std::cout << "BUSY_flow "  << (uint64_t)r->jmr_core__DOT__prof_busy_flow  << std::endl;
            std::cout << "BUSY_str "   << (uint64_t)r->jmr_core__DOT__prof_busy_str   << std::endl;
            std::cout << "BUSY_arr "   << (uint64_t)r->jmr_core__DOT__prof_busy_arr   << std::endl;
            std::cout << "BUSY_print " << (uint64_t)r->jmr_core__DOT__prof_busy_print << std::endl;
            std::cout << "BUSY_stor "  << (uint64_t)r->jmr_core__DOT__prof_busy_stor  << std::endl;
            std::cout << "BUSY_float " << (uint64_t)r->jmr_core__DOT__prof_busy_float << std::endl;
            for (int i = 0; i < 256; i++) {
                uint64_t v = r->jmr_core__DOT__u_seq__DOT__prof_waitidle_op[i];
                if (v) std::cout << "SEQ_WIOP " << i << " " << v << std::endl;
            }
            std::cout << "PCU_STMTS "  << (uint64_t)r->jmr_core__DOT__u_pcu__DOT__prof_stmts    << std::endl;
            std::cout << "PCU_STALL "  << (uint64_t)r->jmr_core__DOT__u_pcu__DOT__prof_pcu_stall << std::endl;
            std::cout << "SIM_CYCLES " << (uint64_t)sim_time << std::endl;
            std::cout << "STATEHIST_END" << std::endl;
#else
            // Answer on every build so a host script can tell "not a profile
            // build" from "the command does not exist".
            std::cout << "STATEHIST_UNAVAILABLE build without JMR_PROFILE"
                      << std::endl;
            std::cout << "STATEHIST_END" << std::endl;
#endif
        } else if (cmd == "FLIGHT?") {
            // NEW: dump on-chip flight_ring (RTL dashcam) — oldest first
            unsigned n = (unsigned)top->flight_count;
            if (n > 64u) n = 64u;
            for (unsigned i = 0; i < n; i++) {
                top->flight_peek_idx = (uint8_t)i;
                top->eval(); // combo peek
                std::cout << "FLIGHT upc=0x" << std::hex
                          << (unsigned)top->flight_peek_upc
                          << " op=0x" << (unsigned)top->flight_peek_opcode
                          << std::dec << std::endl;
            }
            std::cout << "FLIGHT_END" << std::endl;
        } else if (cmd == "SD?") {
            // NEW Phase6: card-model activity (file-load progress at a glance)
            std::cout << "OK present=" << (sd.present ? 1 : 0)
                      << " reads=" << sd.reads << " writes=" << sd.writes
                      << " last_lba=" << sd.last_lba << std::endl;
        } else if (cmd == "SD_RELOAD") {
            // NEW: host SAVE wrote card.img — pull it into the SPI model so
            // RTL OPEN/LOAD sees the same FAT32 volume PYTHON uses.
            sd_load_image();
            std::cout << "OK present=" << (sd.present ? 1 : 0)
                      << " bytes=" << sd.image.size() << std::endl;
        } else if (cmd == "SD_FLUSH") {
            // NEW: RTL adventure PRINT#/SAVE wrote sectors in RAM — push to
            // card.img so the next PYTHON mount / real µSD dump matches.
            std::cout << (sd_flush_image() ? "OK" : "ERR") << std::endl;
        } else if (cmd == "CURSOR?") {
            std::cout << "CURSOR 0x" << std::hex << (unsigned)top->cursor
                      << std::dec << std::endl;
        } else {
            std::cout << "ERR unknown " << cmd << std::endl;
        }
        std::cout.flush();
    }
    top->final();
    delete top;
    return 0;
}
