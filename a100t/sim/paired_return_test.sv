// Exercise the production menu, eject arbiter, cache and FAT/SPI mapper.
// Stand in for the guest at the mouse-position and floppy-control boundaries.
module paired_return_test (
 input clk, reset, miso, button, toggle,
 input [15:0] x, y,
 input read_drive, input [21:0] read_addr, output [7:0] disk_byte,
 input [1:0] eject, committing, motor,
 output cs_n, sck, mosi, menu_open, cache_ready, boot_hold, returning, error,
 output [1:0] inserted, mapped,
 output [5:0] index0, index1
);
 mac128_top #(.FAT32_CARD(1),.RAM512(1)) dut(
  .clk_sys(clk),.reset(reset),.ps2_mouse({toggle,23'd0,button}),
  .ps2_key(0),.key_valid(0),.write_protect(1),
  .sd_miso(miso),.sd_sck(sck),.sd_mosi(mosi),.sd_cs_n(cs_n),
  .media_cmd(0),.media_drive(0),.media_index(0),.catalog_index(0),
  .media_inserted(inserted),.cache_ready(cache_ready)
 );
 always_comb begin
  force dut._cpuReset=0; // guest inputs below drive the menu and eject sequences
  force dut.cursor_x=x;
  force dut.cursor_y=y;
  force dut.native_menu.menu.menu_present=!reset;
  force dut.cache_drive=read_drive;
  force dut.dskReadAddrInt=read_addr;
  force dut.dskReadAddrExt=read_addr;
  force dut.diskEject=eject;
  force dut.diskMotor=motor;
  force dut.disk_commit_busy=committing;
 end
 assign menu_open=dut.native_menu.menu.menu_open;
 assign boot_hold=dut.boot_hold;
 assign returning=dut.requested_return;
 assign error=dut.storage_status[2];
 assign disk_byte=dut.disk_byte;
 assign mapped=dut.cache.fat_card.sd.drive_mounted;
 assign index0=dut.cache.fat_card.sd.drive_index[0];
 assign index1=dut.cache.fat_card.sd.drive_index[1];
endmodule
