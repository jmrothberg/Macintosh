set root [file normalize [file join [file dirname [info script]] ..]]
create_project -force a200t_io50 /tmp/a200t_io50 -part xc7a200tfbg484-1
read_verilog $root/verification/a200t_io50_probe.v
read_xdc $root/verification/a200t_io50_probe.xdc
synth_design -top a200t_io50_probe -part xc7a200tfbg484-1
opt_design
place_design
route_design
report_timing_summary -delay_type min_max -report_unconstrained -file $root/review/a200t-io50-timing.rpt
report_drc -file $root/review/a200t-io50-drc.rpt
report_io -file $root/review/a200t-io50-io.rpt
write_checkpoint -force $root/review/a200t-io50-routed.dcp
set paths [get_timing_paths -delay_type max -max_paths 1]
puts "A200T_SETUP_SLACK [get_property SLACK $paths]"
set paths [get_timing_paths -delay_type min -max_paths 1]
puts "A200T_HOLD_SLACK [get_property SLACK $paths]"
close_project
