create_project -in_memory -part xc7a200tfbg484-1
set_property design_mode PinPlanning [current_fileset]
open_io_design -name io_1
set out [open hardware/a200t_m2_hyperram_d1/evidence/vivado-package-pins.csv w]
puts $out "ball,pin_function,bank,clock_capable"
foreach p [get_package_pins] {
 puts $out "[get_property NAME $p],[get_property PIN_FUNC $p],[get_property BANK $p],[get_property IS_CLK_CAPABLE $p]"
}
close $out
exit
