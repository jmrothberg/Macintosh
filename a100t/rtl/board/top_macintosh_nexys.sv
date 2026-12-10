// Nexys A7-100T CSG324. Pin mapping from the owner's tested BASIC target.
// Board integration prepared; no physical Macintosh acceptance claimed.
module top_macintosh_nexys(
 input wire clk100,btnC,ps2_clk,ps2_data,
 output wire [3:0] vga_r,vga_g,vga_b,
 output wire vga_hs,vga_vs,
 output wire aud_pwm,
 output wire aud_sd,
 inout tri1 joy_scl,joy_sda,
 output wire sd_reset,sd_sck,sd_mosi,sd_cs_n,
 input wire sd_miso,
 output wire [2:0] led
);
 wire core_clk,pixel_clk,locked,fb,fb_buf,core_raw,pixel_raw;
 MMCME2_BASE #(.CLKIN1_PERIOD(10.0),.CLKFBOUT_MULT_F(6.5),
 .DIVCLK_DIVIDE(1),.CLKOUT0_DIVIDE_F(20.0),.CLKOUT1_DIVIDE(13)) clocks(
 .CLKIN1(clk100),.CLKFBIN(fb_buf),.CLKFBOUT(fb),.CLKOUT0(core_raw),
 .CLKOUT1(pixel_raw),.LOCKED(locked),.RST(btnC),.PWRDWN(1'b0));
 BUFG feedback(.I(fb),.O(fb_buf));
 BUFG core_buffer(.I(core_raw),.O(core_clk));
 BUFG pixel_buffer(.I(pixel_raw),.O(pixel_clk));
 wire reset_async=btnC || !locked;
 (* ASYNC_REG="TRUE" *) reg [2:0] core_rst=7,pixel_rst=7;
 always @(posedge core_clk or posedge reset_async)
  if(reset_async)core_rst<=7;else core_rst<={core_rst[1:0],1'b0};
 always @(posedge pixel_clk or posedge reset_async)
  if(reset_async)pixel_rst<=7;else pixel_rst<={pixel_rst[1:0],1'b0};
 reg reset=1,pixel_reset=1;
 always @(posedge core_clk)reset<=core_rst[2];
 always @(posedge pixel_clk)pixel_reset<=pixel_rst[2];
 wire [9:0] key_event;wire key_valid,key_ready,key_fault;
 mac_ps2_keyboard keyboard(.clk(core_clk),.reset(reset),.ps2_clk(ps2_clk),.ps2_data(ps2_data),
 .key_ready(key_ready),.key_valid(key_valid),.key_event(key_event),.fault(key_fault));
 wire [24:0] mouse;wire joy_present,joy_fault;
 mac_joystick joystick(.clk(core_clk),.reset(reset),.scl(joy_scl),.sda(joy_sda),
 .mouse(mouse),.present(joy_present),.fault(joy_fault));
 wire pixel,ha,va,hs,vs,ready,halted,screen_wide;wire [10:0] sound;wire [7:0] storage;
 mac128_top #(.FAT32_CARD(1),.KEY_STREAM(1)) mac(
 .clk_sys(core_clk),.reset(reset),.ps2_mouse(mouse),.ps2_key({1'b0,key_event}),
 .media_cmd(2'b0),.media_drive(1'b0),.media_index(6'b0),.catalog_index(6'b0),
 .key_valid(key_valid),.key_ready(key_ready),.write_protect(1'b0),
 .sd_miso(sd_miso),.sd_sck(sd_sck),.sd_mosi(sd_mosi),.sd_cs_n(sd_cs_n),
 .pixelOut(pixel),.hsync(hs),.vsync(vs),._hblank(ha),._vblank(va),
 .audio(sound),.cache_ready(ready),.storage_status(storage),.cpu_halted(halted),.screen_wide(screen_wide));
 wire [3:0] gray; wire video_de;
 mac_vga video(.core_clk(core_clk),.core_reset(reset),.mac_pixel(pixel),
 .mac_hactive(ha),.mac_vactive(va),.pixel_clk(pixel_clk),.pixel_reset(pixel_reset),.screen_wide(screen_wide),
 .hsync(vga_hs),.vsync(vga_vs),.de(video_de),.gray(gray));
 assign vga_r=gray; assign vga_g=gray; assign vga_b=gray;
 wire audio_pwm;
 mac_audio audio_out(.clk(core_clk),.reset(reset),.sample(sound),.pwm(audio_pwm),.amplifier_enable(aud_sd));
 assign aud_pwm=audio_pwm ? 1'bz : 1'b0;
 assign sd_reset=1'b0;
 assign led={key_fault || joy_fault || !halted || storage[2],ready && joy_present,locked && !reset};
endmodule
