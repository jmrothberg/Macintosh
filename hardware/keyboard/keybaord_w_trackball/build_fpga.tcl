# Normalize compilation-unit default net type without editing pinned upstream.
proc read_mac_verilog {path} {
 file mkdir staged
 set in [open $path r];set content [read $in];close $in
 set target [file join staged [file tail $path]]
 set out [open $target w];puts $out "`default_nettype wire";puts $out $content;close $out
 read_verilog -sv $target
}
set root $::env(MAC_ROOT)
set src $root/source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl
create_project -in_memory -part xc7a100tcsg324-1
set_property target_language Verilog [current_project]
set_property include_dirs [list $src $root/rtl/board] [current_fileset]
foreach name {mac128_top.sv mac_media_guard.sv mac_disk_write_mux.sv track_cache.sv fat32_image.sv sd_spi_master.sv scc.v scc_tx.sv dataController_top.sv iwm.v floppy.v ps2_kbd.sv fx68k.sv} {
 read_mac_verilog $root/rtl/$name
}
foreach name {addrController_top.v addrDecoder.v videoTimer.v videoShifter.v ps2_mouse.v rtc.v uart/txuart.v uart/rxuart.v floppy_track_encoder.v floppy_track_decoder.v floppy_write_committer.v disk_pwm_duty.v fx68k/fx68kAlu.sv fx68k/uaddrPla.sv} {
 read_mac_verilog $src/$name
}
read_vhdl -vhdl2008 $src/via6522.vhd
foreach name {mac_disk_menu.sv mac_keyboard.sv mac_joystick.sv jmr_i2c_master.sv jmr_joystick_engine.sv mac_vga.sv mac_audio.sv} {
 read_mac_verilog $root/rtl/board/$name
}
set target a100t
if {$::env(MAC_BOARD) eq "nexys"} {
 set target nexys
 read_mac_verilog $root/rtl/board/mac_ps2_keyboard.sv
}
read_mac_verilog $::env(TRACKBALL_DIR)/mac_keyboard_trackball.sv
read_mac_verilog $::env(TRACKBALL_DIR)/top_macintosh_a100t.sv
read_xdc $root/constraints/macintosh_${target}.xdc
# Default build stays 128K. --ram512 sets the top generic for the separate image.
if {$::env(MAC_RAM512) eq "1"} {
 synth_design -top top_macintosh_${target} -part xc7a100tcsg324-1 -generic RAM512=1
} else {
 synth_design -top top_macintosh_${target} -part xc7a100tcsg324-1
}
report_utilization -file utilization-synth.rpt
report_drc -file drc-synth.rpt
write_checkpoint -force synthesized.dcp
if {$::env(MAC_IMPLEMENT)} {
 opt_design
 place_design
 phys_opt_design
 route_design
 report_utilization -file utilization-route.rpt
 report_timing_summary -delay_type min_max -report_unconstrained -file timing.rpt
 report_drc -file drc-route.rpt
 report_cdc -file cdc.rpt
 check_timing -verbose -file check-timing.rpt
 write_checkpoint -force routed.dcp
 set bad [get_timing_paths -quiet -delay_type max -slack_lesser_than 0 -max_paths 1]
 set hold [get_timing_paths -quiet -delay_type min -slack_lesser_than 0 -max_paths 1]
 if {[llength $bad] || [llength $hold]} {error "Negative setup/hold slack; bitstream blocked"}
 set errors [get_drc_violations -quiet -filter {SEVERITY == Error}]
 if {[llength $errors]} {error "Implementation DRC errors; bitstream blocked"}
 if {$::env(MAC_BITSTREAM)} {write_bitstream -force Macintosh-JMR-A100T-D3-Trackball.bit}
}

set marker [open build-success.txt w]
puts $marker "Completed requested build stage"
close $marker
