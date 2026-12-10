// Repaired A100T D3/C3, CSG324; port names preserve tested BASIC constraints.
module top_macintosh_a100t #(parameter bit RAM512=0) (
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

 wire core_clk,pixel_clk,locked,fb,fb_buf,core_raw,pixel_raw;
 MMCME2_BASE #(.CLKIN1_PERIOD(40.0),.CLKFBOUT_MULT_F(26.0),
 .DIVCLK_DIVIDE(1),.CLKOUT0_DIVIDE_F(20.0),.CLKOUT1_DIVIDE(13)) clocks(
 .CLKIN1(SYS_CLK),.CLKFBIN(fb_buf),.CLKFBOUT(fb),.CLKOUT0(core_raw),
 .CLKOUT1(pixel_raw),.LOCKED(locked),.RST(!RESET_N),.PWRDWN(1'b0));
 BUFG feedback(.I(fb),.O(fb_buf));
 BUFG core_buffer(.I(core_raw),.O(core_clk));
 BUFG pixel_buffer(.I(pixel_raw),.O(pixel_clk));
 wire reset_async=!RESET_N || !locked;
 // Disks > Restart Write & Paint holds the Mac side in reset for 2 ms, like
 // power-on. This counter is outside that reset. The MMCM and the VGA clock keep running.
 wire menu_restart;
 reg [15:0] restart_count=0;reg restart_hold=0;
 always @(posedge core_clk)begin
  if(menu_restart)restart_count<=16'hffff;else if(restart_count!=0)restart_count<=restart_count-1'b1;
  restart_hold<=menu_restart || restart_count!=0;
 end
 wire core_reset_async=reset_async || restart_hold;
 (* ASYNC_REG="TRUE" *) reg [2:0] core_rst=7,pixel_rst=7;
 always @(posedge core_clk or posedge core_reset_async)
  if(core_reset_async)core_rst<=7;else core_rst<={core_rst[1:0],1'b0};
 always @(posedge pixel_clk or posedge reset_async)
  if(reset_async)pixel_rst<=7;else pixel_rst<={pixel_rst[1:0],1'b0};
 reg reset=1,pixel_reset=1;
 always @(posedge core_clk)reset<=core_rst[2];
 always @(posedge pixel_clk)pixel_reset<=pixel_rst[2];
 wire [9:0] key_event;wire key_valid,key_ready,key_fault;
 wire [24:0] mouse;wire mouse_valid;wire signed [7:0] wheel;
 mac_keyboard_trackball keyboard(.clk(core_clk),.reset(reset),.rx(UART_RX),
 .key_ready(key_ready),.key_valid(key_valid),.key_event(key_event),.fault(key_fault),
 .mouse(mouse),.mouse_valid(mouse_valid),.wheel(wheel));
 // Trackball is the sole pointer source; leave joystick bus released.
 assign I2C_SCL=1'bz;assign I2C_SDA=1'bz;
 wire pixel,ha,va,hs,vs,ready,halted,screen_wide;wire [10:0] sound;wire [7:0] storage;
 mac128_top #(.FAT32_CARD(1),.KEY_STREAM(1),.RAM512(RAM512)) mac(
 .media_cmd(2'b0),.media_drive(1'b0),.media_index(6'd0),.catalog_index(6'd0),
 .clk_sys(core_clk),.reset(reset),.ps2_mouse(mouse),.ps2_key({1'b0,key_event}),
 .key_valid(key_valid),.key_ready(key_ready),.write_protect(1'b0),
 .sd_miso(SD_MISO),.sd_sck(SD_SCK),.sd_mosi(SD_MOSI),.sd_cs_n(SD_CS_N),
 .pixelOut(pixel),.hsync(hs),.vsync(vs),._hblank(ha),._vblank(va),
 .audio(sound),.cache_ready(ready),.storage_status(storage),.cpu_halted(halted),.screen_wide(screen_wide),
 .menu_restart(menu_restart));
 wire [3:0] gray;
 mac_vga video(.core_clk(core_clk),.core_reset(reset),.mac_pixel(pixel),
 .mac_hactive(ha),.mac_vactive(va),.pixel_clk(pixel_clk),.pixel_reset(pixel_reset),.screen_wide(screen_wide),
 .hsync(VGA_HSYNC),.vsync(VGA_VSYNC),.de(VIDEO_DE),.gray(gray));
 assign {VGA_R3,VGA_R2,VGA_R1,VGA_R0}=gray;
 assign {VGA_G3,VGA_G2,VGA_G1,VGA_G0}=gray;
 assign {VGA_B3,VGA_B2,VGA_B1,VGA_B0}=gray;
 assign PIXEL_CLK=pixel_clk;
 mac_audio audio_out(.clk(core_clk),.reset(reset),.sample(sound),.pwm(AUD_PWM),.amplifier_enable(AUD_SD));
 assign UART_TX=1'b1;
 assign {GPIO_OUT7,GPIO_OUT6,GPIO_OUT5,GPIO_OUT4,GPIO_OUT3,GPIO_OUT2,GPIO_OUT1,GPIO_OUT0}=0;
 assign STAT0=locked && !reset;
 assign STAT1=ready;
 assign STAT2=key_fault || !halted || storage[2];
endmodule
