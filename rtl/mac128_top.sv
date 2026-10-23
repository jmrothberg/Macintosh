// Standalone 128K simulation integration. No MiSTer HPS or SDRAM.
module mac128_top #(parameter bit FAT32_CARD=0, KEY_STREAM=0)(input clk_sys, input reset, input [24:0] ps2_mouse,
 input [10:0] ps2_key, input key_valid,output key_ready, input write_protect, input sd_miso, output sd_sck,sd_mosi,sd_cs_n,
 output pixelOut,hsync,vsync, output _hblank,_vblank,
 output [23:0] cpuAddr, output [15:0] cpuDataOut,
 output [7:0] storage_status, output cache_ready, output [6:0] cache_track,
 output [31:0] cache_fills, output [1:0] diskMotor,
 output [10:0] audio, output cpu_halted, output debug_as,debug_lds,debug_rw,output [15:0] debug_din);
 assign debug_as=_cpuAS; assign debug_lds=_cpuLDS; assign debug_rw=_cpuRW; assign debug_din=dataControllerDataOut;
 localparam SCSI_DEVS=2, SCSI_CD_DEV=2;
 wire status_turbo=0, machineType=0, scsiPresent=0;
 wire [1:0] configROMSize=0,configRAMSize=0;
 wire n_reset = !reset;
 wire _cpuReset,_cpuReset_o,_cpuRW,_cpuAS,_cpuUDS,_cpuLDS,_cpuVMA;
 wire E_falling,E_rising; wire [2:0] cpuFC,_cpuIPL;
 assign cpuAddr[0]=0;
 wire _cpuVPA = cpuFC==7 ? 1'b0 : ~(!_cpuAS && cpuAddr[23:21]==7);
 wire scsi_bus_hold;
 wire _cpuDTACK = ~(!_cpuAS && cpuAddr[23:21]!=7) | scsi_bus_hold;
 wire clk8,clk8_en_p,clk8_en_n,clk16_en_p,clk16_en_n;
 wire [21:0] memoryAddr;
 wire memoryLatch,_memoryUDS,_memoryLDS,_romOE,_ramOE,_ramWE;
 wire videoBusControl,dioBusControl,cpuBusControl;
 wire selectSCSI,selectSCC,selectIWM,selectVIA,selectRAM,selectROM,selectSEOverlay;
 wire loadPixels,vid_alt,memoryOverlayOn,snd_alt,loadSound,snd_advance;
 wire [21:0] dskReadAddrInt,dskReadAddrExt;
 wire dskReadAckInt,dskReadAckExt;
 wire [15:0] dataControllerDataOut,memoryDataOut;
 wire [1:0] diskEject,diskAct;
 reg disk_inserted;
 always @(posedge clk_sys) if(reset) disk_inserted<=0;
 else if(diskEject[0]) disk_inserted<=0;
 else if(cache_ready) disk_inserted<=1;
 (* ram_style="block" *) reg [15:0] ram[0:65535];
 (* rom_style="block" *) reg [15:0] rom[0:32767];
 initial $readmemh("mac-rom.hex",rom);
 // Separate registered memory ports preserve the previous one-clock read
 // latency while allowing both memories to infer Xilinx block RAM.
 reg [15:0] rom_q,ram_q;reg select_rom_q;
 wire [15:0] mem_q=select_rom_q ? rom_q : ram_q;
 always @(posedge clk_sys) begin
   rom_q<=rom[memoryAddr[15:1]];
   ram_q<=ram[memoryAddr[16:1]];
   select_rom_q<=!_romOE;
   if(!_ramWE) begin
    if(!_memoryUDS) ram[memoryAddr[16:1]][15:8]<=memoryDataOut[15:8];
    if(!_memoryLDS) ram[memoryAddr[16:1]][7:0]<=memoryDataOut[7:0];
   end
 end
 wire [7:0] disk_byte;
 wire [21:0] disk_wr_addr;wire [15:0] disk_wr_data;wire disk_wr_req,disk_wr_ack;
 wire [31:0] disk_writes;wire disk_write_error;
 wire [15:0] sdram_do = dskReadAckInt ? {disk_byte,disk_byte} : dskReadAckExt ? 16'hffff : mem_q;
 track_cache #(.FAT32_CARD(FAT32_CARD)) cache(.clk(clk_sys),.reset(reset),.track(cache_track),.addr(dskReadAddrInt),
 .wr_addr(disk_wr_addr),.wr_data(disk_wr_data),.wr_req(disk_wr_req),.wr_ack(disk_wr_ack),.writes(disk_writes),.write_error(disk_write_error),
 .data(disk_byte),.ready(cache_ready),.status(storage_status),.fills(cache_fills),
 .sd_sck(sd_sck),.sd_mosi(sd_mosi),.sd_miso(sd_miso),.sd_cs_n(sd_cs_n));
fx68k fx68k (
	.clk        ( clk_sys ),
	.extReset   ( !_cpuReset ),
	.pwrUp      ( !_cpuReset ),
	.enPhi1     ( clk8_en_p   ),
	.enPhi2     ( clk8_en_n   ),

	.eRWn       ( _cpuRW ),
	.ASn        ( _cpuAS ),
	.LDSn       ( _cpuLDS ),
	.UDSn       ( _cpuUDS ),
	.E          ( ),
	.E_div      ( status_turbo ),
	.E_PosClkEn ( E_falling ),
	.E_NegClkEn ( E_rising ),
	.VMAn       ( _cpuVMA ),
	.FC0        ( cpuFC[0] ),
	.FC1        ( cpuFC[1] ),
	.FC2        ( cpuFC[2] ),
	.BGn        ( ),
	.oRESETn    ( _cpuReset_o ),
	.oHALTEDn   ( cpu_halted ),
	.DTACKn     ( _cpuDTACK ),
	.VPAn       ( _cpuVPA ),
	.HALTn      ( 1'b1 ),
	.BERRn      ( 1'b1 ),
	.BRn        ( 1'b1 ),
	.BGACKn     ( 1'b1 ),
	.IPL0n      ( _cpuIPL[0] ),
	.IPL1n      ( _cpuIPL[1] ),
	.IPL2n      ( _cpuIPL[2] ),
	.iEdb       ( dataControllerDataOut ),
	.oEdb       ( cpuDataOut ),
	.eab        ( cpuAddr[23:1] )
);

addrController_top ac0
(
	.clk(clk_sys),
	.clk8(clk8),
	.clk8_en_p(clk8_en_p),
	.clk8_en_n(clk8_en_n),
	.clk16_en_p(clk16_en_p),
	.clk16_en_n(clk16_en_n),
	.cpuAddr(cpuAddr),
	._cpuUDS(_cpuUDS),
	._cpuLDS(_cpuLDS),
	._cpuRW(_cpuRW),
	._cpuAS(_cpuAS),
	.turbo(status_turbo),
	.configROMSize(configROMSize),
	.scsiPresent(scsiPresent),
	.configRAMSize(configRAMSize),
	.memoryAddr(memoryAddr),
	.memoryLatch(memoryLatch),
	._memoryUDS(_memoryUDS),
	._memoryLDS(_memoryLDS),
	._romOE(_romOE),
	._ramOE(_ramOE),
	._ramWE(_ramWE),
	.videoBusControl(videoBusControl),
	.dioBusControl(dioBusControl),
	.cpuBusControl(cpuBusControl),
	.selectSCSI(selectSCSI),
	.selectSCC(selectSCC),
	.selectIWM(selectIWM),
	.selectVIA(selectVIA),
	.selectRAM(selectRAM),
	.selectROM(selectROM),
	.selectSEOverlay(selectSEOverlay),
	.hsync(hsync),
	.vsync(vsync),
	._hblank(_hblank),
	._vblank(_vblank),
	.loadPixels(loadPixels),
	.vid_alt(vid_alt),
	.memoryOverlayOn(memoryOverlayOn),

	.snd_alt(snd_alt),
	.loadSound(loadSound),
	.snd_advance(snd_advance),

	.dskReadAddrInt(dskReadAddrInt),
	.dskReadAckInt(dskReadAckInt),
	.dskReadAddrExt(dskReadAddrExt),
	.dskReadAckExt(dskReadAckExt),

	.dskLoadAddrInt(22'd0),
	.dskLoadReqInt(1'b0),
	.dskLoadAckInt(),
	.dskLoadAddrExt(22'd0),
	.dskLoadReqExt(1'b0),
	.dskLoadAckExt(),
	.dskLoadWrEn(),
	.dskLoadSelExt(),

	.dskFetchAddrInt(22'd0),
	.dskFetchReqInt(1'b0),
	.dskFetchAckInt(),
	.dskFetchAddrExt(22'd0),
	.dskFetchReqExt(1'b0),
	.dskFetchAckExt(),
	.dskLoadRdEn()
);

dataController_top #(.SCSI_DEVS(SCSI_DEVS), .SCSI_CD_DEV(SCSI_CD_DEV), .KEY_STREAM(KEY_STREAM)) dc0
(
 .cache_ready(cache_ready), .cache_track(cache_track),
	.clk32(clk_sys),
	.clk8_en_p(clk8_en_p),
	.clk8_en_n(clk8_en_n),
	.clk16_en_n(clk16_en_n),
	.E_rising(E_rising),
	.E_falling(E_falling),
	.machineType(machineType),
	.turbo(status_turbo),
	._systemReset(n_reset),
	._cpuReset(_cpuReset),
	._cpuIPL(_cpuIPL),
	._cpuUDS(_cpuUDS),
	._cpuLDS(_cpuLDS),
	._cpuRW(_cpuRW),
	._cpuVMA(_cpuVMA),
	.cpuDataIn(cpuDataOut),
	.cpuDataOut(dataControllerDataOut),
	.scsi_bus_hold(scsi_bus_hold),
	.cpuAddrRegHi(cpuAddr[12:9]),
	.cpuAddrRegMid(cpuAddr[6:4]),  // for SCSI
	.cpuAddrRegLo(cpuAddr[2:1]),
	.selectSCSI(selectSCSI),
	.selectSCC(selectSCC),
	.selectIWM(selectIWM),
	.selectVIA(selectVIA),
	.selectSEOverlay(selectSEOverlay),
	.cpuBusControl(cpuBusControl),
	.videoBusControl(videoBusControl),
	.memoryDataOut(memoryDataOut),
	.memoryDataIn(sdram_do),
	.memoryLatch(memoryLatch),

	// peripherals
	.ps2_key(ps2_key),
 .key_valid(key_valid),.key_ready(key_ready),
	.capslock(),
	.ps2_mouse(ps2_mouse),
	// serial uart
	.serialIn(1'b1),
	.serialOut(),
	.serialCTS(1'b1),
	.serialRTS(),

	// rtc unix ticks
	.timestamp(33'd0),

	// video
	._hblank(_hblank),
	._vblank(_vblank),
	.pixelOut(pixelOut),
	.loadPixels(loadPixels),
	.vid_alt(vid_alt),

	.memoryOverlayOn(memoryOverlayOn),

	.audioOut(audio),
	.snd_alt(snd_alt),
	.loadSound(loadSound),
	.snd_advance(snd_advance),

	// floppy disk interface
	.insertDisk({1'b0, disk_inserted}),
	.img800k(2'b0),
	// the drive mechanism, from mac_model
	.drive800k(1'b0),
	// medium sidedness from each floppy_loader
	.mediaSides(2'b0),
	.diskEject(diskEject),
	.dskReadAddrInt(dskReadAddrInt),
	.dskReadAckInt(dskReadAckInt),
	.dskReadAddrExt(dskReadAddrExt),
	.dskReadAckExt(dskReadAckExt),
	.diskMotor(diskMotor),
	.diskAct(diskAct),

	.writeProtect({1'b1,write_protect}),
	.dskWriteAddrInt(disk_wr_addr),
	.dskWriteDataInt(disk_wr_data),
	.dskWriteReqInt(disk_wr_req),
	.dskWriteAckInt(disk_wr_ack),
	.dskWriteAddrExt(),
	.dskWriteDataExt(),
	.dskWriteReqExt(),
	.dskWriteAckExt(1'b0),

	.dskCommitDoneInt(),
	.dskCommitAddrInt(),
	.dskCommitDoneExt(),
	.dskCommitAddrExt(),

	// block device interface for scsi disk
	.img_mounted(2'b0),
	.img_size(32'b0),
	.cd_enable(1'b0),
	.io_lba(),
	.io_rd(),
	.io_wr(),
	.io_ack(2'b0),

	.sd_buff_addr(8'b0),
	.sd_buff_addr_hi(5'b0),   // CD whole-frame bursts
	.sd_buff_dout(16'b0),
	.sd_buff_din(),
	.sd_buff_wr(1'b0),

	// CD-DA pair, summed into the Mac's audio by cd_mix above (DC-blocked first)
	.cd_snd_l(),
	.cd_snd_r(),

	// block device interface for the HD20 (slot 5)
	.dcd_sd_lba(),
	.dcd_sd_rd(),
	.dcd_sd_wr(),
	.dcd_sd_ack(1'b0),
	.dcd_sd_buff_addr(8'b0),
	.dcd_sd_buff_dout(16'b0),
	.dcd_sd_buff_din(),
	.dcd_sd_buff_wr(1'b0),
	.dcd_img_mounted(1'b0),
	.dcd_img_size(64'b0),
	.dcd_img_readonly(1'b1)
);


endmodule
