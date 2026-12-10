// A100T M.2 card top — same BASIC as top_nexys_a7, different board.
// Part: XC7A100T-2FGG484I (pcb/a100t_bram_daughtercard_d1).
// The same top builds for XC7A100T-1CSG324C with constraints/a100t_m2_csg324.xdc
// (pcb/a100t_m2_plug_d1, the 22 mm card). Do not load the FGG484 bit on CSG324.
// Clock: 25 MHz on M.2 contact 49 (C3 CLK_VGA_IN). MMCM makes 25 MHz
// pixels and a 30 MHz core, same clocks the Nexys image runs.
// Keyboard: carrier UART bytes (C3 USB keyboard bridge, 115200). There
// is no PS/2 jack on this card. Host commands still need lead byte 0x1E.
// JP2/JP3 (DIV_SEL) are sampled and ignored. The ASIC uses them to divide
// 25 MHz; this image stays at 30 MHz.
// STAT0/1/2 drive the carrier RUN / HALT / TRAP LEDs (active high).
// Banner stays the live V2.0.2 string. This file does not change BASIC.

module top_a100t_m2 (
    input  logic SYS_CLK,
    input  logic RESET_N,
    input  logic DIV_SEL0,
    input  logic DIV_SEL1,
    input  logic UART_RX,
    output logic UART_TX,
    output logic VGA_R0,
    output logic VGA_R1,
    output logic VGA_R2,
    output logic VGA_R3,
    output logic VGA_G0,
    output logic VGA_G1,
    output logic VGA_G2,
    output logic VGA_G3,
    output logic VGA_B0,
    output logic VGA_B1,
    output logic VGA_B2,
    output logic VGA_B3,
    output logic VGA_HSYNC,
    output logic VGA_VSYNC,
    output logic PIXEL_CLK,
    output logic VIDEO_DE,
    output logic AUD_PWM,
    output logic AUD_SD,
    inout  tri1  I2C_SCL,
    inout  tri1  I2C_SDA,
    output logic GPIO_OUT0,
    output logic GPIO_OUT1,
    output logic GPIO_OUT2,
    output logic GPIO_OUT3,
    output logic GPIO_OUT4,
    output logic GPIO_OUT5,
    output logic GPIO_OUT6,
    output logic GPIO_OUT7,
    input  logic GPIO_IN0,
    input  logic GPIO_IN1,
    input  logic GPIO_IN2,
    input  logic GPIO_IN3,
    output logic SD_SCK,
    output logic SD_MOSI,
    input  logic SD_MISO,
    output logic SD_CS_N,
    output logic STAT0,
    output logic STAT1,
    output logic STAT2
);
    // XDC names each ball. The core still uses buses.
    wire [7:0] gpio_out;
    wire [3:0] gpio_in;
    wire [3:0] vga_r, vga_g, vga_b;
    assign gpio_in = {GPIO_IN3, GPIO_IN2, GPIO_IN1, GPIO_IN0};
    assign {GPIO_OUT7, GPIO_OUT6, GPIO_OUT5, GPIO_OUT4,
            GPIO_OUT3, GPIO_OUT2, GPIO_OUT1, GPIO_OUT0} = gpio_out;
    assign {VGA_R3, VGA_R2, VGA_R1, VGA_R0} = vga_r;
    assign {VGA_G3, VGA_G2, VGA_G1, VGA_G0} = vga_g;
    assign {VGA_B3, VGA_B2, VGA_B1, VGA_B0} = vga_b;

    logic rst_n;

`ifdef SYNTHESIS
    logic pixel_clk, core_clk, mmcm_locked, clkfb;
    // Debounce RESET_N on the 25 MHz pin. 2^15 / 25e6 ≈ 1.3 ms, same
    // window the Nexys button uses at 100 MHz. Starts in reset so the
    // core waits for MMCM lock after configuration.
    logic [1:0]  rst_sync = 2'b00;
    logic [14:0] rst_cnt  = '0;
    logic        reset_filt = 1'b1;
    always_ff @(posedge SYS_CLK) begin
        rst_sync <= {rst_sync[0], ~RESET_N};
        if (rst_sync[1] == reset_filt)
            rst_cnt <= '0;
        else if (rst_cnt[14])
            reset_filt <= rst_sync[1];
        else
            rst_cnt <= rst_cnt + 15'd1;
    end
    assign rst_n = ~reset_filt & mmcm_locked;

    localparam int CORE_HZ = 30_000_000;

    // 25 MHz × 24 = 600 MHz VCO (Artix-7 minimum). /24 = 25 MHz pixels,
    // /20 = 30 MHz core. Same output clocks as the Nexys 100 MHz MMCM.
    MMCME2_BASE #(
        .CLKIN1_PERIOD(40.0),
        .CLKFBOUT_MULT_F(24.0),
        .CLKOUT0_DIVIDE_F(24.0),
        .CLKOUT1_DIVIDE(20)
    ) u_mmcm (
        .CLKIN1(SYS_CLK),
        .CLKFBIN(clkfb),
        .CLKFBOUT(clkfb),
        .CLKOUT0(pixel_clk),
        .CLKOUT1(core_clk),
        .LOCKED(mmcm_locked),
        .PWRDWN(1'b0),
        .RST(reset_filt)
    );
`else
    logic core_clk;
    logic [1:0] pix_div;
    logic pixel_clk;
    assign core_clk = SYS_CLK;
    localparam int CORE_HZ = 25_000_000;
    assign rst_n = RESET_N;
    always_ff @(posedge SYS_CLK or negedge rst_n) begin
        if (!rst_n) pix_div <= '0;
        else pix_div <= pix_div + 2'd1;
    end
    assign pixel_clk = pix_div[1];
`endif

    assign PIXEL_CLK = pixel_clk;

    // Keep the jumper pins in the netlist. They do not select the clock.
    (* DONT_TOUCH = "true" *) logic div_sel0_q, div_sel1_q;
    always_ff @(posedge SYS_CLK) begin
        div_sel0_q <= DIV_SEL0;
        div_sel1_q <= DIV_SEL1;
    end

    logic [9:0] vram_scan_addr;
    logic [7:0] vram_scan_data;
    logic [3:0]  color_fg, color_bg, color_scan_c;
    logic [6:0]  color_scan_x;
    logic [5:0]  color_scan_y;
    logic [11:0] pal0, pal1, pal2, pal3, pal4, pal5, pal6, pal7;
    logic [11:0] pal8, pal9, pal10, pal11, pal12, pal13, pal14, pal15;
    logic        aud_pwm_i;
    logic [9:0] cursor;

    logic [7:0] uart_rx_data;
    logic       uart_rx_ready;
    logic       uart_tx_busy;
    logic       uart_wr_en;
    logic [7:0] uart_wr_data;

    logic [9:0] dump_addr;
    logic [7:0] dump_data;
    logic       dump_active;
    logic       dump_active_q;
    logic [15:0] dump_div;
    typedef enum logic [2:0] {
        HB_IDLE, HB_HDR, HB_ROW, HB_COLON, HB_BYTE, HB_NL
    } hb_t;
    hb_t hb_state;
    logic [7:0]  vdbg_st;
    logic [15:0] vdbg_upc;
    logic [15:0] vdbg_line;
    logic [63:0] vdbg_sys;
    logic [15:0] vdbg_lineno;
    logic [15:0] pcu_line_r;
    logic        dump_done_pulse;

    logic kbd_pop_pulse;
    assign kbd_pop_pulse = 1'b0;

    logic        host_cls, host_char_valid, host_print_start, host_print_nl;
    logic [7:0]  host_char;
    logic        host_soft_reset;
    logic [7:0]  host_mem_rdata;
    logic        pcu_running, pcu_halted, pcu_waiting_input;
    logic        seq_trap;
    logic        stor_busy_led;
    logic        seq_halted;
    logic [5:0]  flight_peek_idx;
    logic [6:0]  flight_count;
    logic [15:0] flight_peek_upc;
    logic [7:0]  flight_peek_opcode;
    logic [15:0] core_upc;
    logic [31:0] digits_val;

    logic        hb_mem_en, hb_mem_we;
    logic [15:0] hb_mem_addr;
    logic [7:0]  hb_mem_wdata;
    logic        hb_run_program;
    logic        hb_kbd_push;
    logic [7:0]  hb_kbd_data;
    logic        hb_reply_valid;
    logic [7:0]  hb_reply_data;

    uart_host_bridge u_host_bridge (
        .clk              (core_clk),
        .rst_n            (rst_n),
        .rx_strobe        (uart_rx_ready),
        .rx_data          (uart_rx_data),
        .host_mem_en      (hb_mem_en),
        .host_mem_we      (hb_mem_we),
        .host_mem_addr    (hb_mem_addr),
        .host_mem_wdata   (hb_mem_wdata),
        .host_mem_rdata   (host_mem_rdata),
        .host_run_program (hb_run_program),
        .kbd_push         (hb_kbd_push),
        .kbd_data         (hb_kbd_data),
        .host_cls         (host_cls),
        .host_char_valid  (host_char_valid),
        .host_char        (host_char),
        .host_print_start (host_print_start),
        .host_print_nl    (host_print_nl),
        .host_soft_reset  (host_soft_reset),
        .status_running   (pcu_running),
        .status_halted    (pcu_halted),
        .status_waiting   (pcu_waiting_input),
        .status_trap      (seq_trap),
        .status_digits    (digits_val),
        .vdbg_st          (vdbg_st),
        .vdbg_upc         (vdbg_upc),
        .vdbg_line        (vdbg_line),
        .vdbg_cursor      (cursor),
        .vdbg_sys         (vdbg_sys),
        .vdbg_lineno      (vdbg_lineno),
        .gpio_out         (gpio_out),
        .gpio_in          (gpio_in),
        .vdbg_pulse       (dump_done_pulse),
        .vdbg_timer_en    (1'b0),
        .key_evt          (1'b0),
        .key_code         (8'h00),
        .flight_peek_idx  (flight_peek_idx),
        .flight_count     (flight_count),
        .flight_peek_upc  (flight_peek_upc),
        .flight_peek_opcode(flight_peek_opcode),
        .reply_valid      (hb_reply_valid),
        .reply_data       (hb_reply_data),
        .reply_ready      (~uart_tx_busy && hb_state == HB_IDLE)
    );

    jmr_core #(
        .SD_INIT_DIV (((CORE_HZ + 749999) / 750000) - 1),
        .SD_RUN_DIV  (1),
        .CORE_HZ     (CORE_HZ)
`ifdef ENABLE_PATCH_ARCH
        ,.ENABLE_PATCH_ARCH (1'b1)
`else
        ,.ENABLE_PATCH_ARCH (1'b0)
`endif
    ) u_core (
        .clk              (core_clk),
        .rst_n            (rst_n & ~host_soft_reset),
        .pixel_clk        (pixel_clk),
        .forced_factory   (1'b0),
        .host_patch_commit (1'b0),
        .host_patch_clear  (1'b0),
        .host_patch_features (32'h0),
        .host_patch_features_we (1'b0),
        .patch_enable_o   (),
        .patch_list_range_o (),
        .host_cls         (host_cls),
        .host_char_valid  (host_char_valid),
        .host_char        (host_char),
        .host_print_start (host_print_start),
        .host_print_nl    (host_print_nl),
        .host_var_req     (2'b0),
        .host_var_name0   (8'h0),
        .host_var_name1   (8'h0),
        .host_var_kind    (8'h0),
        .host_var_wdata   (32'h0),
        .host_var_slot    (),
        .host_var_rdata   (),
        .host_var_done    (),
        .kbd_push         (hb_kbd_push),
        .kbd_data         (hb_kbd_data),
        .kbd_pop_data     (),
        .kbd_pop          (kbd_pop_pulse),
        .kbd_ready        (),
        .seq_run          (1'b1),
        .seq_restart      (1'b0),
        .seq_entry        (16'h0200),
        .seq_halted       (seq_halted),
        .seq_trap         (seq_trap),
        .seq_upc          (core_upc),
        .seq_last_op      (),
        .host_run_program (hb_run_program),
        .cond_ext         (1'b0),
        .standalone_mode  (1'b1),
        .float_start      (1'b0),
        .float_op         (4'h0),
        .float_a          (32'h0),
        .float_b          (32'h0),
        .float_result     (),
        .float_exc        (),
        .float_done       (),
        .vram_dump_addr   (dump_addr),
        .vram_dump_data   (dump_data),
        .vram_scan_addr   (vram_scan_addr),
        .vram_scan_data   (vram_scan_data),
        .color_scan_x     (color_scan_x),
        .color_scan_y     (color_scan_y),
        .color_scan_c     (color_scan_c),
        .color_fg         (color_fg),
        .color_bg         (color_bg),
        .pal0(pal0), .pal1(pal1), .pal2(pal2), .pal3(pal3),
        .pal4(pal4), .pal5(pal5), .pal6(pal6), .pal7(pal7),
        .pal8(pal8), .pal9(pal9), .pal10(pal10), .pal11(pal11),
        .pal12(pal12), .pal13(pal13), .pal14(pal14), .pal15(pal15),
        .aud_pwm          (aud_pwm_i),
        .aud_sd           (),
        .cursor           (cursor),
        .host_io_busy     (),
        .host_mem_en      (hb_mem_en),
        .host_mem_we      (hb_mem_we),
        .host_mem_addr    (hb_mem_addr),
        .host_mem_wdata   (hb_mem_wdata),
        .host_mem_rdata   (host_mem_rdata),
        .pcu_running      (pcu_running),
        .pcu_halted       (pcu_halted),
        .pcu_waiting_input(pcu_waiting_input),
        .pcu_line_addr    (pcu_line_r),
        .pcu_token_ptr    (),
        .acc_kind         (),
        .acc_data         (),
        .trace_strobe     (),
        .trace_upc        (),
        .trace_opcode     (),
        .trace_arg        (),
        .trace_arg2       (),
        .trace_cond       (),
        .flight_peek_idx  (flight_peek_idx),
        .flight_count     (flight_count),
        .flight_peek_upc  (flight_peek_upc),
        .flight_peek_opcode(flight_peek_opcode),
        .err_code_o       (),
        .digits_o         (digits_val),
        .vdbg_st_o        (vdbg_st),
        .vdbg_upc_o       (vdbg_upc),
        .vdbg_line_o      (vdbg_line),
        .vdbg_sys_o       (vdbg_sys),
        .vdbg_lineno_o    (vdbg_lineno),
        .sd_sck           (SD_SCK),
        .sd_mosi          (SD_MOSI),
        .sd_miso          (SD_MISO),
        .sd_cs_n          (SD_CS_N),
        .stor_busy_o      (stor_busy_led),
        .joy_scl          (I2C_SCL),
        .joy_sda          (I2C_SDA),
        .gpio_user_out    (gpio_out),
        .gpio_user_in     (gpio_in)
    );

    // Carrier LEDs: Q1 STAT0 = RUN, Q2 STAT1 = HALT, Q3 STAT2 = TRAP.
    assign STAT0 = pcu_running;
    assign STAT1 = seq_halted;
    assign STAT2 = seq_trap;

    // Translator input is CMOS. Drive the PWM level; do not Hi-Z it.
    // Amp enable stays on, same as the Nexys jack.
    assign AUD_PWM = aud_pwm_i;
    assign AUD_SD  = 1'b1;

    assign dump_done_pulse = dump_active_q & ~dump_active;

    // Same "S<row>:" glass dump the Nexys host parser reads.
    always_ff @(posedge core_clk or negedge rst_n) begin
        if (!rst_n) begin
            hb_state <= HB_IDLE;
            dump_addr <= '0;
            dump_active <= 1'b0;
            dump_active_q <= 1'b0;
            dump_div <= '0;
            uart_wr_en <= 1'b0;
            uart_wr_data <= 8'h0;
        end else begin
            uart_wr_en <= 1'b0;
            dump_div <= dump_div + 16'd1;
            dump_active_q <= dump_active;
            unique case (hb_state)
                HB_IDLE: begin
                    if (hb_reply_valid && !uart_tx_busy) begin
                        uart_wr_en   <= 1'b1;
                        uart_wr_data <= hb_reply_data;
                    end else if (dump_active && !uart_tx_busy) begin
                        hb_state <= HB_HDR;
                    end else if (dump_div == 16'hFFFF && !uart_tx_busy) begin
                        dump_addr <= '0;
                        dump_active <= 1'b1;
                        hb_state <= HB_HDR;
                    end
                end
                HB_HDR: if (!uart_tx_busy) begin
                    uart_wr_en <= 1'b1;
                    uart_wr_data <= "S";
                    hb_state <= HB_ROW;
                end
                HB_ROW: if (!uart_tx_busy) begin
                    uart_wr_en <= 1'b1;
                    uart_wr_data <= (dump_addr[9:6] < 4'd10)
                                  ? (8'h30 + {4'b0, dump_addr[9:6]})
                                  : (8'h37 + {4'b0, dump_addr[9:6]});
                    hb_state <= HB_COLON;
                end
                HB_COLON: if (!uart_tx_busy) begin
                    uart_wr_en <= 1'b1;
                    uart_wr_data <= ":";
                    hb_state <= HB_BYTE;
                end
                HB_BYTE: if (!uart_tx_busy) begin
                    uart_wr_en <= 1'b1;
                    begin
                        logic [7:0] ch;
                        ch = dump_data;
                        if (ch < 8'h20 || ch > 8'h7E) ch = 8'h20;
                        uart_wr_data <= ch;
                    end
                    if (dump_addr[5:0] == 6'd63) hb_state <= HB_NL;
                    dump_addr <= dump_addr + 10'd1;
                end
                HB_NL: if (!uart_tx_busy) begin
                    uart_wr_en <= 1'b1;
                    uart_wr_data <= 8'h0A;
                    if (dump_addr == 10'd0) dump_active <= 1'b0;
                    hb_state <= HB_IDLE;
                end
                default: hb_state <= HB_IDLE;
            endcase
        end
    end

    vga_scanout u_vga (
        .pixel_clk   (pixel_clk),
        .rst_n       (rst_n),
        .vram_rdata  (vram_scan_data),
        .vram_addr   (vram_scan_addr),
        .cursor_en   (pcu_waiting_input | ~pcu_running),
        .cursor_cell (cursor),
        .color_idx   (color_scan_c),
        .color_fg    (color_fg),
        .color_bg    (color_bg),
        .pal0(pal0), .pal1(pal1), .pal2(pal2), .pal3(pal3),
        .pal4(pal4), .pal5(pal5), .pal6(pal6), .pal7(pal7),
        .pal8(pal8), .pal9(pal9), .pal10(pal10), .pal11(pal11),
        .pal12(pal12), .pal13(pal13), .pal14(pal14), .pal15(pal15),
        .color_scan_x(color_scan_x),
        .color_scan_y(color_scan_y),
        .hsync       (VGA_HSYNC),
        .vsync       (VGA_VSYNC),
        .de          (VIDEO_DE),
        .vga_r       (vga_r),
        .vga_g       (vga_g),
        .vga_b       (vga_b),
        .scanline    (),
        .frame_count ()
    );

    uart_simple #(.CLK_HZ(CORE_HZ), .BAUD(115200)) u_uart (
        .clk      (core_clk),
        .rst_n    (rst_n),
        .rx       (UART_RX),
        .tx       (UART_TX),
        .wr_en    (uart_wr_en),
        .wr_data  (uart_wr_data),
        .tx_busy  (uart_tx_busy),
        .rx_ready (uart_rx_ready),
        .rx_pop   (uart_rx_ready),
        .rx_data  (uart_rx_data)
    );

    // stor_busy_led and the divider samples are intentionally unread
    // except for the DONT_TOUCH flops. Reference them so the tools keep
    // the jumper pins and do not warn the storage LED away.
    wire _unused_status = stor_busy_led ^ div_sel0_q ^ div_sel1_q ^ core_upc[0];
    wire _unused_sink;
    assign _unused_sink = _unused_status;
endmodule
