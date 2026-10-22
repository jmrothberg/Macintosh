# Verilator + cocotb simulation for JMR BASIC RTL
#
#   make HEX=../vectors/microcode_rom.hex test_hello
#   make test_float
#   make test_seq
#   make sim_server   # persistent GUI SIM backend binary

SIM ?= verilator
TOPLEVEL_LANG ?= verilog
WAVES ?= 0

ROOT := $(abspath ..)
RTL  := $(ROOT)/rtl
HEX  ?= $(ROOT)/vectors/microcode_rom.hex
VENV := $(ROOT)/.venv
export PATH := $(VENV)/bin:/opt/homebrew/bin:$(PATH)

export COCOTB_REDUCED_LOG_FMT ?= 1
export PYTHONPATH := $(ROOT):$(PYTHONPATH)
# Verilator 5.x headers need C++17; Apple clang defaults older without this.
export CXXFLAGS := -std=c++17 $(CXXFLAGS)

# Core RTL shared by DPI and SYNTHESIS builds (float_dpi.c is DPI-only).
VERILOG_SOURCES_CORE = \
	$(RTL)/lib/bin2dec_seq.sv \
	$(RTL)/lib/using_fmt_seq.sv \
	$(RTL)/lib/f32_fmt_seq.sv \
	$(RTL)/lib/dec2f32_seq.sv \
	$(RTL)/lib/token_text_rom.sv \
	$(RTL)/lib/help_text_rom.sv \
	$(RTL)/memory/system_rom.sv \
	$(RTL)/memory/memory_arbiter.sv \
	$(RTL)/patch/jmr_patch_ram.sv \
	$(RTL)/patch/jmr_patch_ctrl.sv \
	$(RTL)/patch/jmr_patch_loader.sv \
	$(RTL)/patch/jmr_patch_fetch.sv \
	$(RTL)/sequencer/micro_sequencer.sv \
	$(RTL)/sequencer/pcu.sv \
	$(RTL)/engines/video_engine.sv \
	$(RTL)/engines/keyboard_fifo.sv \
	$(RTL)/engines/uart.sv \
	$(RTL)/engines/float_engine.sv \
	$(RTL)/engines/expression_engine.sv \
	$(RTL)/engines/variable_engine.sv \
	$(RTL)/engines/flow_engine.sv \
	$(RTL)/engines/print_engine.sv \
	$(RTL)/engines/string_engine.sv \
	$(RTL)/engines/array_engine.sv \
	$(RTL)/engines/tokenizer_engine.sv \
	$(RTL)/engines/host_debug_service.sv $(RTL)/engines/host_file_service.sv $(RTL)/engines/storage_engine.sv \
	$(RTL)/engines/console_engine.sv \
	$(RTL)/debug/flight_ring.sv \
	$(RTL)/debug/digit_status_encode.sv \
	$(RTL)/phys/vga_scanout.sv \
	$(RTL)/phys/ps2_rx.sv \
	$(RTL)/phys/ps2_decode.sv \
	$(RTL)/phys/sd_spi_master.sv \
	$(RTL)/phys/color_plane.sv \
	$(RTL)/phys/sound_engine.sv \
	$(RTL)/phys/jmr_i2c_master.sv \
	$(RTL)/engines/jmr_joystick_engine.sv \
	$(RTL)/jmr_core.sv

# Default (DPI float / PRINT USING) — bit-exact vs golden vectors.
VERILOG_SOURCES = $(VERILOG_SOURCES_CORE) $(RTL)/engines/float_dpi.c

# SYNTHESIS path: same soft-float / synth PRINT the FPGA bitstream uses.
VERILOG_SOURCES_SYNTH = $(VERILOG_SOURCES_CORE)

EXTRA_ARGS += -Wno-WIDTH -Wno-CASEINCOMPLETE -Wno-UNOPTFLAT
EXTRA_ARGS += -Wno-TIMESCALEMOD -Wno-STMTDLY -Wno-INITIALDLY -Wno-SHORTREAL
EXTRA_ARGS += -Wno-PINMISSING -Wno-PINCONNECTEMPTY -Wno-MULTIDRIVEN
EXTRA_ARGS += -Wno-UNSIGNED
EXTRA_ARGS += +incdir+$(RTL)/sequencer
# NEW: SYNTHESIS=1 selects soft-float + synth PRINT USING (matches Vivado).
EXTRA_ARGS_SYNTH = $(EXTRA_ARGS) +define+SYNTHESIS=1
# NEW: Rev A ASIC-SIM — SYNTHESIS soft-float + ASIC clock/memory defines (no MMCM).
EXTRA_ARGS_ASIC = $(EXTRA_ARGS) +define+SYNTHESIS=1 +define+ASIC=1
# Match a candidate ASIC's frequency-dependent counters without changing FPGA
# defaults. Example: make sim_server_asic_patch JMR_ASIC_CORE_HZ=25000000
ifneq ($(strip $(JMR_ASIC_CORE_HZ)),)
EXTRA_ARGS_ASIC += -GCORE_HZ=$(JMR_ASIC_CORE_HZ)
endif

.PHONY: prepare_hex
prepare_hex: prepare_trie
	cp -f $(HEX) microcode_rom.hex

.PHONY: prepare_trie
prepare_trie:
	$(VENV)/bin/python $(ROOT)/tools/export_keyword_trie_hex.py
	cp -f $(ROOT)/vectors/keyword_trie.hex keyword_trie.hex
	# NEW: token -> spelling ROM for the console's on-chip LIST
	$(VENV)/bin/python $(ROOT)/tools/export_token_text_hex.py
	cp -f $(ROOT)/vectors/token_text.hex token_text.hex
	cp -f $(ROOT)/vectors/help_text.hex help_text.hex

TOPLEVEL = jmr_core

.PHONY: test_hello test_float test_seq test_variable test_uop test_vga test_full test_tokenizer all_tests
.PHONY: test_spi test_storage test_expression sim_server sim_server_synth sim_server_profile sim_server_asic sim_server_t25 test_cf_vram_shadow test_patch_ram_cf
.PHONY: test_asic_cdc test_asic_equiv test_gate_level test_openframe_wrapper
.PHONY: gui_servers sim_server_synth_patch sim_server_asic_patch

# Persistent Verilator server for GUI SIM backend (F9) — DPI float path
sim_server: prepare_hex
	mkdir -p sim_build
	$(SIM) -cc --exe -Mdir sim_build --top-module jmr_core \
		--prefix Vtop -o jmr_sim_server \
		$(EXTRA_ARGS) $(VERILOG_SOURCES) sim_main.cpp
	$(MAKE) -C sim_build -f Vtop.mk jmr_sim_server
	@echo "Built sim_build/jmr_sim_server"

# NEW: SYNTHESIS-defined server — soft-float + synth PRINT (FPGA code path).
# GUI / check_runtime_parity.py: JMR_SIM_SERVER=sim/sim_build_synth/jmr_sim_server
sim_server_synth: prepare_hex
	mkdir -p sim_build_synth
	$(SIM) -cc --exe -Mdir sim_build_synth --top-module jmr_core \
		--prefix Vtop -o jmr_sim_server \
		-CFLAGS -DJMR_SYNTH_FLOAT \
		$(EXTRA_ARGS_SYNTH) $(VERILOG_SOURCES_SYNTH) sim_main.cpp
	$(MAKE) -C sim_build_synth -f Vtop.mk jmr_sim_server
	@echo "Built sim_build_synth/jmr_sim_server (SYNTHESIS)"

# NEW: PROFILE server — the SYNTHESIS build plus the per-state cycle census in
# micro_sequencer / pcu (JMR_PROFILE). Use this to decide WHERE to spend speed
# work; the .bit and the ASIC never define JMR_PROFILE, so the counters cost
# zero silicon. Read them with the sim server's STATEHIST? command:
#
#   make -C sim sim_server_profile
#   python3 tools/profile_cycles.py storage/SCOTTADV.bas
sim_server_profile: prepare_hex
	mkdir -p sim_build_profile
	$(SIM) -cc --exe -Mdir sim_build_profile --top-module jmr_core \
		--prefix Vtop -o jmr_sim_server \
		-CFLAGS "-DJMR_SYNTH_FLOAT -DJMR_PROFILE" \
		$(EXTRA_ARGS_SYNTH) +define+JMR_PROFILE=1 $(VERILOG_SOURCES_SYNTH) sim_main.cpp
	$(MAKE) -C sim_build_profile -f Vtop.mk jmr_sim_server
	@echo "Built sim_build_profile/jmr_sim_server (SYNTHESIS + JMR_PROFILE)"

# NEW: ASIC-SIM (4th F9) — V5 CF silicon path: 16× CF_SRAM_1024x32 + 1KB
# OpenRAM VRAM shadow (jmr_sram64k_cf). Host peek uses u_ram.peek_ram.
# Emergency flat array: EXTRA_ARGS_ASIC += +define+JMR_ASIC_SIM_FLAT_RAM
# GUI: runtime/asic_sim_backend.py → sim/sim_build_asic/jmr_sim_server
# Verilator models (PDK/beh .v rejected: delays / BLKANDNBLK).
CF_SIM_V     = $(RTL)/asic/CF_SRAM_1024x32_verilator.v
VRAM_SIM_V   = $(RTL)/asic/sky130_sram_1kbyte_1rw1r_32x256_8_verilator.v
# NEW: Rev B — jmr_patch_ram_cf (4× CF) under +define+ASIC (replaces BRAM patch).
# NEW Rev C: jmr_color_plane_cf moves the colour plane out of flip-flops into
# 3 OpenRAM 1rw1r macros on the ASIC only. SRAM2K_SIM_V is that macro's
# Verilator model (the PDK .v mixes blocking/# delays Verilator rejects).
SRAM2K_SIM_V = $(RTL)/asic/sky130_sram_2kbyte_1rw1r_32x512_8_verilator.v

VERILOG_SOURCES_ASIC = $(VERILOG_SOURCES_SYNTH) \
	$(RTL)/asic/jmr_rst_buf.sv \
	$(RTL)/asic/jmr_sram64k_cf.sv \
	$(RTL)/asic/jmr_patch_ram_cf.sv \
	$(RTL)/asic/jmr_color_plane_cf.sv \
	$(RTL)/asic/jmr_sbuf_cf.sv \
	$(CF_SIM_V) \
	$(VRAM_SIM_V) \
	$(SRAM2K_SIM_V)

sim_server_asic: prepare_hex
	@test -f "$(CF_SIM_V)" -a -f "$(VRAM_SIM_V)" || (echo "ERROR: CF/VRAM Verilator models missing under rtl/asic/"; exit 1)
	mkdir -p sim_build_asic
	$(SIM) -cc --exe -Mdir sim_build_asic --top-module jmr_core \
		--prefix Vtop -o jmr_sim_server \
		--no-timing \
		-CFLAGS "-DJMR_SYNTH_FLOAT -DJMR_ASIC_SIM" \
		$(EXTRA_ARGS_ASIC) $(VERILOG_SOURCES_ASIC) sim_main.cpp
	$(MAKE) -C sim_build_asic -f Vtop.mk jmr_sim_server
	@echo "Built sim_build_asic/jmr_sim_server (ASIC + CF jmr_sram64k_cf)"

# NEW: ASIC-SIM + ENABLE_PATCH_ARCH (Rev B rehearsal — primary patch target)
EXTRA_ARGS_ASIC_PATCH = $(EXTRA_ARGS_ASIC) -GENABLE_PATCH_ARCH=1
sim_server_asic_patch: prepare_hex
	@test -f "$(CF_SIM_V)" -a -f "$(VRAM_SIM_V)" || (echo "ERROR: CF/VRAM Verilator models missing under rtl/asic/"; exit 1)
	mkdir -p sim_build_asic_patch
	$(SIM) -cc --exe -Mdir sim_build_asic_patch --top-module jmr_core \
		--prefix Vtop -o jmr_sim_server \
		--no-timing \
		-CFLAGS "-DJMR_SYNTH_FLOAT -DJMR_ASIC_SIM -DJMR_PATCH_ARCH" \
		$(EXTRA_ARGS_ASIC_PATCH) $(VERILOG_SOURCES_ASIC) sim_main.cpp
	$(MAKE) -C sim_build_asic_patch -f Vtop.mk jmr_sim_server
	@echo "Built sim_build_asic_patch/jmr_sim_server (ASIC + PATCH)"

# FPGA-SIM uses the current Nexys core frequency for peripheral counters.
JMR_FPGA_CORE_HZ ?= 30000000
# NEW: FPGA-SIM synth path with ENABLE_PATCH_ARCH
sim_server_synth_patch: prepare_hex
	mkdir -p sim_build_synth_patch
	$(SIM) -cc --exe -Mdir sim_build_synth_patch --top-module jmr_core \
		--prefix Vtop -o jmr_sim_server \
		-CFLAGS "-DJMR_SYNTH_FLOAT -DJMR_PATCH_ARCH" \
		$(EXTRA_ARGS_SYNTH) -GENABLE_PATCH_ARCH=1 -GCORE_HZ=$(JMR_FPGA_CORE_HZ) $(VERILOG_SOURCES_SYNTH) sim_main.cpp
	$(MAKE) -C sim_build_synth_patch -f Vtop.mk jmr_sim_server
	@echo "Built sim_build_synth_patch/jmr_sim_server (SYNTHESIS + PATCH)"

# F9 GUI sim binaries. After any RTL/banner change this is the lockstep —
# same rule as flashing a new .bit. Do not F9 a server older than console_engine.
gui_servers: sim_server_synth_patch sim_server_asic_patch sim_server_t25
	@echo "GUI servers: synth_patch + asic_patch + t25  (F9 FPGA-SIM / ASIC-SIM / T25-SIM)"

# T25-SIM (F3 / F9) — Tang board code path (+JMR_TANG25K), not T100-only
# SYNTHESIS. PHY (HDMI / USB) is still not in this Verilator top. GUI: T25SimBackend.
sim_server_t25: prepare_hex
	mkdir -p sim_build_t25
	$(SIM) -cc --exe -Mdir sim_build_t25 --top-module jmr_core \
		--prefix Vtop -o jmr_sim_server \
		-CFLAGS "-DJMR_SYNTH_FLOAT -DJMR_T25_SIM" \
		$(EXTRA_ARGS_SYNTH) +define+JMR_TANG25K=1 $(VERILOG_SOURCES_SYNTH) sim_main.cpp
	$(MAKE) -C sim_build_t25 -f Vtop.mk jmr_sim_server
	@echo "Built sim_build_t25/jmr_sim_server (SYNTHESIS+JMR_TANG25K, Tang F3 slot)"

# NEW: V5 wrapper unit test — bank edges, VRAM mirror, concurrent pixel_clk scan.
# Proves the dual-port shadow path that SCREEN?/peek_ram does NOT exercise.
# Re-run after any jmr_sram64k_cf / Verilator model change.
test_cf_vram_shadow:
	@test -f "$(CF_SIM_V)" -a -f "$(VRAM_SIM_V)" || (echo "ERROR: CF/VRAM Verilator models missing"; exit 1)
	mkdir -p sim_build_cf_wrap
	verilator --timing -Wall -Wno-fatal --binary -Mdir sim_build_cf_wrap \
		--top-module tb_jmr_sram64k_cf \
		$(RTL)/asic/jmr_sram64k_cf.sv $(CF_SIM_V) $(VRAM_SIM_V) \
		tb_jmr_sram64k_cf.sv
	./sim_build_cf_wrap/Vtb_jmr_sram64k_cf
	@echo "PASS test_cf_vram_shadow"

# NEW: Rev B Patch RAM CF wrapper bank edges (4×4 KB).
test_patch_ram_cf:
	mkdir -p sim_build_patch_cf
	verilator --timing -Wall -Wno-fatal --binary -Mdir sim_build_patch_cf \
		--top-module tb_jmr_patch_ram_cf \
		$(RTL)/asic/jmr_patch_ram_cf.sv $(CF_SIM_V) \
		tb_jmr_patch_ram_cf.sv
	./sim_build_patch_cf/Vtb_jmr_patch_ram_cf
	@echo "PASS test_patch_ram_cf"

# Cheap ASIC-only structural gates.  These do not replace the runtime tests.
test_asic_cdc:
	$(VENV)/bin/python $(ROOT)/scripts/asic_cdc_reset_check.py

test_asic_equiv:
	bash $(ROOT)/scripts/asic_wrapper_equiv.sh

# Requires a completed LibreLane tag (default: current v168 reference).
test_gate_level:
	bash $(ROOT)/scripts/asic_gate_level_smoke.sh $(JMR_ASIC_RUN_TAG)

# Requires the live sibling OpenFrame repository and KLayout Python bindings.
test_openframe_wrapper:
	bash $(ROOT)/scripts/jmr_asic_env.sh python3 \
		$(ROOT)/scripts/asic_openframe_wrapper_check.py

test_hello: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_hello TOPLEVEL=$(TOPLEVEL)

test_float: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_float_vectors TOPLEVEL=$(TOPLEVEL)

test_seq: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_micro_seq TOPLEVEL=$(TOPLEVEL)

test_variable: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_variable_engine TOPLEVEL=$(TOPLEVEL)

test_uop: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_uop_trace TOPLEVEL=$(TOPLEVEL)

.PHONY: prepare_font
prepare_font:
	cp -f $(ROOT)/vectors/font_rom.hex font_rom.hex

test_vga:
	rm -rf sim_build
	$(MAKE) prepare_hex
	$(MAKE) prepare_font
	$(MAKE) sim MODULE=tests.test_vga_ps2_sd TOPLEVEL=tb_phys \
		VERILOG_SOURCES="$(RTL)/phys/vga_scanout.sv $(RTL)/phys/ps2_rx.sv $(RTL)/phys/ps2_decode.sv $(RTL)/phys/sd_spi_master.sv $(RTL)/tb/tb_phys.sv"

test_full: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_full_program TOPLEVEL=$(TOPLEVEL)

# First expression-engine cocotb gate (nested subscripts / unary^ / strings).
test_expression: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_expression_engine TOPLEVEL=$(TOPLEVEL)

# MVP keyword-trie tokenizer vs FM / vectors/tokenizer.json
test_tokenizer: prepare_trie
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_tokenizer_engine TOPLEVEL=tokenizer_engine \
		VERILOG_SOURCES="$(RTL)/engines/tokenizer_engine.sv $(RTL)/lib/dec2f32_seq.sv"
# NEW V1.7.9: tokenizer_engine instantiates dec2f32_seq (numeric literal parse) —
# the standalone target needs it on the source list too.

# NEW: orphaned SPI transcript smoke (CMD0 MOSI vs vectors)
test_spi:
	rm -rf sim_build
	$(MAKE) prepare_hex
	$(MAKE) prepare_font
	$(MAKE) sim MODULE=tests.test_spi_transcript TOPLEVEL=tb_phys \
		VERILOG_SOURCES="$(RTL)/phys/vga_scanout.sv $(RTL)/phys/ps2_rx.sv $(RTL)/phys/ps2_decode.sv $(RTL)/phys/sd_spi_master.sv $(RTL)/tb/tb_phys.sv"

# NEW: RTL storage_engine OPEN + LINE INPUT# against card.img (via sim_server)
test_storage: sim_server
	$(VENV)/bin/python $(ROOT)/sim/tests/test_storage_fat32.py

# SYNTHESIS=1 float vectors (soft transcendental ULP gate)
test_float_synth: prepare_hex
	rm -rf sim_build
	SYNTHESIS=1 $(MAKE) sim MODULE=tests.test_float_vectors TOPLEVEL=$(TOPLEVEL) \
		EXTRA_ARGS="$(EXTRA_ARGS_SYNTH)" VERILOG_SOURCES="$(VERILOG_SOURCES_SYNTH)"

# NEW: standalone console (PS/2-inject numbered line + RUN, no host poke)
.PHONY: test_standalone
test_standalone: prepare_hex
	rm -rf sim_build
	$(MAKE) sim MODULE=tests.test_standalone_console TOPLEVEL=$(TOPLEVEL)

all_tests: test_hello test_float test_seq test_variable test_uop test_vga test_tokenizer test_spi test_full test_storage test_expression test_standalone

# NEW: standalone Verilator bench for uart_host_bridge (see tb_uart_bridge.cpp).
# The bridge lives only in top_nexys_a7, so jmr_core-based FPGA-SIM never runs
# it. This is a transcript bench: golden captures current behaviour, check
# diffs against it, so an area refactor can be proven behaviour-preserving.
# Not cocotb — cocotb 2.0.1 needs Verilator >= 5.036 and this box has 5.032.
UART_BENCH_GOLD = tests/golden/uart_bridge_transcript.txt

.PHONY: uart_bench uart_bench_golden uart_bench_check
uart_bench:
	mkdir -p sim_build_uart
	$(SIM) -cc --exe -Mdir sim_build_uart --top-module uart_host_bridge \
		--prefix Vuart_host_bridge -o uart_bench \
		$(EXTRA_ARGS) +define+SYNTHESIS=1 $(RTL)/engines/uart.sv tb_uart_bridge.cpp
	$(MAKE) -C sim_build_uart -f Vuart_host_bridge.mk uart_bench
	@./sim_build_uart/uart_bench

uart_bench_golden: uart_bench
	@mkdir -p tests/golden
	@./sim_build_uart/uart_bench > $(UART_BENCH_GOLD)
	@echo "Wrote $(UART_BENCH_GOLD) ($$(wc -l < $(UART_BENCH_GOLD)) lines)"

uart_bench_check: uart_bench
	@./sim_build_uart/uart_bench > sim_build_uart/transcript.txt
	@if diff -u $(UART_BENCH_GOLD) sim_build_uart/transcript.txt; then \
		echo "uart_bench: MATCHES golden transcript"; \
	else \
		echo "uart_bench: DIFFERS from golden transcript"; exit 1; \
	fi

# NEW: only pull in cocotb's makefile for the cocotb-driven `sim` target.
# It asserts Verilator >= 5.036, but sim_server / sim_server_synth invoke
# verilator directly and do not need cocotb at all — an unconditional include
# blocked the GUI FPGA-SIM build on boxes with Verilator 5.032 (newest in the
# Ubuntu archive). test_* targets recurse into `sim`, so they still get it.
# NEW V1.7.9: cocotb 2.x needs Verilator >= 5.036 and Ubuntu ships 5.032.  Point
# cocotb at a per-user OSS CAD Suite install through its own VERILATOR_BIN_DIR
# hook rather than PATH: that suite also ships a non-setuid `bwrap` which would
# shadow /usr/bin/bwrap and break scripts/jmr_asic_env.sh (formal-equiv gate).
# sim_server / sim_server_synth keep using the system verilator (GUI FPGA-SIM).
OSS_CAD_VLT := $(HOME)/opt/oss-cad-suite/bin
ifeq ($(VERILATOR_BIN_DIR),)
ifneq ($(wildcard $(OSS_CAD_VLT)/verilator),)
export VERILATOR_BIN_DIR := $(OSS_CAD_VLT)
endif
endif
# NEW V1.7.9: cocotb's `sim` rule recurses as `make -f Makefile results.xml`,
# so the guard must also admit that goal or the inner make has no rule.
ifneq ($(filter sim results.xml,$(MAKECMDGOALS)),)
include $(shell $(VENV)/bin/cocotb-config --makefiles)/Makefile.sim
endif
