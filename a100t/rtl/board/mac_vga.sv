// Functional display bridge: capture the same 512x342 raster as sim/main.cpp,
// then scan it out. pixel_clk is 50 MHz. screen_wide 0 holds each 640x480
// pixel for two clocks (the original 25 MHz, 800x525 timing, 512x342 centered).
// screen_wide 1 is 1024x600 at one pixel per clock: each Mac column is two
// pixels and the 342 rows share 600 lines. Single buffer: tearing is possible.
module mac_vga(input logic core_clk,core_reset,input logic mac_pixel,mac_hactive,mac_vactive,
 input logic pixel_clk,pixel_reset,screen_wide,output logic hsync,vsync,de,output wire [3:0] gray);
 (* ram_style="block" *) logic framebuffer[0:175103];
 logic [10:0] capture_x,capture_y;
 logic previous_h,previous_v;
 logic frame_seen;
 logic [10:0] x;
 logic [9:0] y;
 logic phase,sample_pixel,inside_picture;
 // mac_y follows (line * 342) / 600. 258 rows are two lines tall and 84 are one.
 logic [8:0] mac_y;
 logic [9:0] row_acc;
 (* ASYNC_REG="TRUE" *) logic [1:0] wide_sync;
 logic use_wide;
 wire [17:0] write_address={capture_y[9:1],9'b0}+18'(capture_x-4);
 wire [17:0] read_address=use_wide ? {mac_y,9'b0}+18'(x[10:1]) : 18'(y-69)*512+18'(x-64);
 // No memory reset, allowing true dual-port block RAM inference. The read
 // display is suppressed until one complete Mac frame has been captured.
 always_ff @(posedge core_clk) begin
  if(core_reset) begin capture_x<=0;capture_y<=0;previous_h<=0;previous_v<=0;frame_seen<=0;end
  else begin
   previous_h<=mac_hactive;previous_v<=mac_vactive;
   if(mac_vactive && !previous_v) begin capture_y<=0;frame_seen<=1;end
   else if(!mac_hactive && previous_h && mac_vactive) capture_y<=capture_y+1;
   if(mac_hactive && !previous_h) capture_x<=1;
   else if(mac_hactive && mac_vactive) capture_x<=capture_x+1;
   if(mac_hactive && mac_vactive && previous_h && capture_x>=4 && capture_x<516 && capture_y<684)
    framebuffer[write_address]<=mac_pixel;
  end
 end
 // Synchronize the level only. Image bytes cross through independent BRAM
 // ports; a simultaneous read/write may show either pixel for that frame.
 (* ASYNC_REG="TRUE" *) logic [1:0] completed_sync;
 logic completed;
 always_ff @(posedge core_clk) begin
  if(core_reset) begin completed<=0;end
  else begin
   if(frame_seen && !mac_vactive && previous_v) completed<=1;
  end
 end
 always_ff @(posedge pixel_clk) begin
  if(pixel_reset) begin
   x<=0;y<=0;phase<=0;completed_sync<=0;wide_sync<={screen_wide,screen_wide};use_wide<=screen_wide;mac_y<=0;row_acc<=0;
   hsync<=1;vsync<=1;de<=0;inside_picture<=0;sample_pixel<=0;
  end else begin
   completed_sync<={completed_sync[0],completed};
   wide_sync<={wide_sync[0],screen_wide};
   // Restart the frame when the Screen menu changes size, so sync stays whole.
   if(use_wide!=wide_sync[1]) begin
    use_wide<=wide_sync[1];x<=0;y<=0;phase<=0;mac_y<=0;row_acc<=0;
    hsync<=1;vsync<=1;de<=0;inside_picture<=0;sample_pixel<=0;
   end else if(!wide_sync[1] && !phase) phase<=1;
   else begin
    phase<=0;use_wide<=wide_sync[1];
    if(use_wide) begin
     if(x==1343) begin
      x<=0;
      if(y==624) begin y<=0;mac_y<=0;row_acc<=0;end
      else begin
       y<=y+1;
       if(y<599) begin
        if(11'(row_acc)+11'd342>=11'd600) begin row_acc<=row_acc+10'd342-10'd600;mac_y<=mac_y+9'd1;end
        else row_acc<=row_acc+10'd342;
       end
      end
     end else x<=x+1;
     // 1024x600 at 50 MHz: 32+48+240 horizontal, 10+3+12 vertical, both syncs low.
     hsync<=!(x>=1056 && x<1104);vsync<=!(y>=610 && y<613);de<=x<1024 && y<600;
     inside_picture<=completed_sync[1] && x<1024 && y<600;
     if(x<1024 && y<600) sample_pixel<=framebuffer[read_address];
    end else begin
     if(x==799) begin x<=0;if(y==524)y<=0;else y<=y+1;end
     else x<=x+1;
     hsync<=!(x>=656 && x<752);vsync<=!(y>=490 && y<492);de<=x<640 && y<480;
     inside_picture<=completed_sync[1] && x>=64 && x<576 && y>=69 && y<411;
     if(x>=64 && x<576 && y>=69 && y<411) sample_pixel<=framebuffer[read_address];
    end
   end
  end
 end
 assign gray={4{inside_picture && sample_pixel}};
endmodule
