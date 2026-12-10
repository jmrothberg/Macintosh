set root [file normalize [file join [file dirname [info script]] ..]]
set mode [lindex $argv 0]
if {$mode ni {stock parameter37 badsetup}} {error "Use stock, parameter37 or badsetup"}
create_project -force a200t_ram50 /tmp/a200t_ram50_$mode -part xc7a200tfbg484-1
if {$mode eq "stock"} {
  add_files -fileset sim_1 $root/evidence/infineon-sep2026/s80ks5122.v
} else {
  add_files -fileset sim_1 $root/verification/s80ks5122_address37.v
}
add_files -fileset sim_1 $root/verification/hbram_ctrl_a200t_fixture.v
add_files -fileset sim_1 $root/verification/a200t_ram50_tb.sv
if {$mode eq "parameter37"} {set_property verilog_define QUALIFIED_ADDRESS_PARAMETER [get_filesets sim_1]}
if {$mode eq "badsetup"} {set_property verilog_define NEGATIVE_SETUP_TEST [get_filesets sim_1]}
set_property top a200t_ram50_tb [get_filesets sim_1]
set_property xsim.simulate.runtime 1ms [get_filesets sim_1]
launch_simulation -simset sim_1 -mode behavioral
close_sim
close_project
