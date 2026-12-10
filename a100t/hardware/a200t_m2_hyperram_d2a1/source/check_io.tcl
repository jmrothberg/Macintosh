create_project -in_memory -part xc7a200tfbg484-1
set_property design_mode PinPlanning [current_fileset]
open_io_design -name card_io
create_port -direction IN {SYS_CLK}
create_port -direction IN {GPIO_IN0}
create_port -direction IN {GPIO_IN1}
create_port -direction IN {GPIO_IN3}
create_port -direction IN {DIV_SEL0}
create_port -direction OUT {GPIO_OUT7}
create_port -direction IN {DIV_SEL1}
create_port -direction IN {GPIO_IN2}
create_port -direction OUT {GPIO_OUT5}
create_port -direction OUT {GPIO_OUT2}
create_port -direction OUT {GPIO_OUT1}
create_port -direction OUT {GPIO_OUT0}
create_port -direction INOUT {I2C_SDA}
create_port -direction INOUT {I2C_SCL}
create_port -direction OUT {AUD_SD}
create_port -direction IN {RESET_N}
create_port -direction OUT {VGA_R3}
create_port -direction OUT {VGA_R1}
create_port -direction OUT {VGA_R0}
create_port -direction IN {SD_MISO}
create_port -direction OUT {VGA_G2}
create_port -direction OUT {VGA_VSYNC}
create_port -direction OUT {VGA_G1}
create_port -direction OUT {VGA_B1}
create_port -direction OUT {VGA_B3}
create_port -direction OUT {VGA_B2}
create_port -direction OUT {PIXEL_CLK}
create_port -direction OUT {VIDEO_DE}
create_port -direction OUT {HR_CK_P_SRC}
create_port -direction OUT {HR_CK_N_SRC}
create_port -direction INOUT {HR_RWDS}
create_port -direction OUT {HR_CS_N}
create_port -direction OUT {HR_RESET_N}
create_port -direction INOUT {HR_DQ0}
create_port -direction INOUT {HR_DQ1}
create_port -direction INOUT {HR_DQ2}
create_port -direction INOUT {HR_DQ3}
create_port -direction INOUT {HR_DQ4}
create_port -direction INOUT {HR_DQ5}
create_port -direction INOUT {HR_DQ6}
create_port -direction INOUT {HR_DQ7}
create_port -direction OUT {VGA_G0}
create_port -direction OUT {VGA_B0}
create_port -direction OUT {VGA_HSYNC}
create_port -direction OUT {VGA_G3}
create_port -direction OUT {SD_MOSI}
create_port -direction OUT {VGA_R2}
create_port -direction OUT {SD_CS_N}
create_port -direction OUT {STAT0}
create_port -direction OUT {STAT2}
create_port -direction OUT {GPIO_OUT4}
create_port -direction OUT {GPIO_OUT6}
create_port -direction OUT {GPIO_OUT3}
create_port -direction OUT {AUD_PWM}
create_port -direction OUT {STAT1}
create_port -direction IN {UART_RX}
create_port -direction OUT {UART_TX}
create_port -direction OUT {SD_SCK}
set_property PACKAGE_PIN V4 [get_ports {SYS_CLK}]
set_property IOSTANDARD LVCMOS33 [get_ports {SYS_CLK}]
set_property PACKAGE_PIN T3 [get_ports {GPIO_IN0}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN0}]
set_property PACKAGE_PIN T1 [get_ports {GPIO_IN1}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN1}]
set_property PACKAGE_PIN U1 [get_ports {GPIO_IN3}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN3}]
set_property PACKAGE_PIN U2 [get_ports {DIV_SEL0}]
set_property IOSTANDARD LVCMOS33 [get_ports {DIV_SEL0}]
set_property PACKAGE_PIN V2 [get_ports {GPIO_OUT7}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT7}]
set_property DRIVE 8 [get_ports {GPIO_OUT7}]
set_property SLEW SLOW [get_ports {GPIO_OUT7}]
set_property PACKAGE_PIN R3 [get_ports {DIV_SEL1}]
set_property IOSTANDARD LVCMOS33 [get_ports {DIV_SEL1}]
set_property PACKAGE_PIN W2 [get_ports {GPIO_IN2}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN2}]
set_property PACKAGE_PIN Y2 [get_ports {GPIO_OUT5}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT5}]
set_property DRIVE 8 [get_ports {GPIO_OUT5}]
set_property SLEW SLOW [get_ports {GPIO_OUT5}]
set_property PACKAGE_PIN U3 [get_ports {GPIO_OUT2}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT2}]
set_property DRIVE 8 [get_ports {GPIO_OUT2}]
set_property SLEW SLOW [get_ports {GPIO_OUT2}]
set_property PACKAGE_PIN V3 [get_ports {GPIO_OUT1}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT1}]
set_property DRIVE 8 [get_ports {GPIO_OUT1}]
set_property SLEW SLOW [get_ports {GPIO_OUT1}]
set_property PACKAGE_PIN AA1 [get_ports {GPIO_OUT0}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT0}]
set_property DRIVE 8 [get_ports {GPIO_OUT0}]
set_property SLEW SLOW [get_ports {GPIO_OUT0}]
set_property PACKAGE_PIN AB1 [get_ports {I2C_SDA}]
set_property IOSTANDARD LVCMOS33 [get_ports {I2C_SDA}]
set_property DRIVE 8 [get_ports {I2C_SDA}]
set_property SLEW SLOW [get_ports {I2C_SDA}]
set_property PACKAGE_PIN AB3 [get_ports {I2C_SCL}]
set_property IOSTANDARD LVCMOS33 [get_ports {I2C_SCL}]
set_property DRIVE 8 [get_ports {I2C_SCL}]
set_property SLEW SLOW [get_ports {I2C_SCL}]
set_property PACKAGE_PIN AB2 [get_ports {AUD_SD}]
set_property IOSTANDARD LVCMOS33 [get_ports {AUD_SD}]
set_property DRIVE 8 [get_ports {AUD_SD}]
set_property SLEW SLOW [get_ports {AUD_SD}]
set_property PACKAGE_PIN AA3 [get_ports {RESET_N}]
set_property IOSTANDARD LVCMOS33 [get_ports {RESET_N}]
set_property PACKAGE_PIN R4 [get_ports {VGA_R3}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R3}]
set_property DRIVE 8 [get_ports {VGA_R3}]
set_property SLEW SLOW [get_ports {VGA_R3}]
set_property PACKAGE_PIN W6 [get_ports {VGA_R1}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R1}]
set_property DRIVE 8 [get_ports {VGA_R1}]
set_property SLEW SLOW [get_ports {VGA_R1}]
set_property PACKAGE_PIN U6 [get_ports {VGA_R0}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R0}]
set_property DRIVE 8 [get_ports {VGA_R0}]
set_property SLEW SLOW [get_ports {VGA_R0}]
set_property PACKAGE_PIN V5 [get_ports {SD_MISO}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_MISO}]
set_property PACKAGE_PIN Y6 [get_ports {VGA_G2}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G2}]
set_property DRIVE 8 [get_ports {VGA_G2}]
set_property SLEW SLOW [get_ports {VGA_G2}]
set_property PACKAGE_PIN AA6 [get_ports {VGA_VSYNC}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_VSYNC}]
set_property DRIVE 8 [get_ports {VGA_VSYNC}]
set_property SLEW SLOW [get_ports {VGA_VSYNC}]
set_property PACKAGE_PIN V7 [get_ports {VGA_G1}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G1}]
set_property DRIVE 8 [get_ports {VGA_G1}]
set_property SLEW SLOW [get_ports {VGA_G1}]
set_property PACKAGE_PIN AB6 [get_ports {VGA_B1}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B1}]
set_property DRIVE 8 [get_ports {VGA_B1}]
set_property SLEW SLOW [get_ports {VGA_B1}]
set_property PACKAGE_PIN V9 [get_ports {VGA_B3}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B3}]
set_property DRIVE 8 [get_ports {VGA_B3}]
set_property SLEW SLOW [get_ports {VGA_B3}]
set_property PACKAGE_PIN V8 [get_ports {VGA_B2}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B2}]
set_property DRIVE 8 [get_ports {VGA_B2}]
set_property SLEW SLOW [get_ports {VGA_B2}]
set_property PACKAGE_PIN AA8 [get_ports {PIXEL_CLK}]
set_property IOSTANDARD LVCMOS33 [get_ports {PIXEL_CLK}]
set_property DRIVE 8 [get_ports {PIXEL_CLK}]
set_property SLEW SLOW [get_ports {PIXEL_CLK}]
set_property PACKAGE_PIN AB8 [get_ports {VIDEO_DE}]
set_property IOSTANDARD LVCMOS33 [get_ports {VIDEO_DE}]
set_property DRIVE 8 [get_ports {VIDEO_DE}]
set_property SLEW SLOW [get_ports {VIDEO_DE}]
set_property PACKAGE_PIN Y16 [get_ports {HR_CK_P_SRC}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_CK_P_SRC}]
set_property DRIVE 8 [get_ports {HR_CK_P_SRC}]
set_property SLEW FAST [get_ports {HR_CK_P_SRC}]
set_property PACKAGE_PIN AA16 [get_ports {HR_CK_N_SRC}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_CK_N_SRC}]
set_property DRIVE 8 [get_ports {HR_CK_N_SRC}]
set_property SLEW FAST [get_ports {HR_CK_N_SRC}]
set_property PACKAGE_PIN W11 [get_ports {HR_RWDS}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_RWDS}]
set_property DRIVE 8 [get_ports {HR_RWDS}]
set_property SLEW FAST [get_ports {HR_RWDS}]
set_property PACKAGE_PIN Y17 [get_ports {HR_CS_N}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_CS_N}]
set_property DRIVE 8 [get_ports {HR_CS_N}]
set_property SLEW FAST [get_ports {HR_CS_N}]
set_property PACKAGE_PIN AB16 [get_ports {HR_RESET_N}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_RESET_N}]
set_property DRIVE 8 [get_ports {HR_RESET_N}]
set_property SLEW FAST [get_ports {HR_RESET_N}]
set_property PACKAGE_PIN AA13 [get_ports {HR_DQ0}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ0}]
set_property DRIVE 8 [get_ports {HR_DQ0}]
set_property SLEW FAST [get_ports {HR_DQ0}]
set_property PACKAGE_PIN AB13 [get_ports {HR_DQ1}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ1}]
set_property DRIVE 8 [get_ports {HR_DQ1}]
set_property SLEW FAST [get_ports {HR_DQ1}]
set_property PACKAGE_PIN AA15 [get_ports {HR_DQ2}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ2}]
set_property DRIVE 8 [get_ports {HR_DQ2}]
set_property SLEW FAST [get_ports {HR_DQ2}]
set_property PACKAGE_PIN AB15 [get_ports {HR_DQ3}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ3}]
set_property DRIVE 8 [get_ports {HR_DQ3}]
set_property SLEW FAST [get_ports {HR_DQ3}]
set_property PACKAGE_PIN Y13 [get_ports {HR_DQ4}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ4}]
set_property DRIVE 8 [get_ports {HR_DQ4}]
set_property SLEW FAST [get_ports {HR_DQ4}]
set_property PACKAGE_PIN AA14 [get_ports {HR_DQ5}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ5}]
set_property DRIVE 8 [get_ports {HR_DQ5}]
set_property SLEW FAST [get_ports {HR_DQ5}]
set_property PACKAGE_PIN W14 [get_ports {HR_DQ6}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ6}]
set_property DRIVE 8 [get_ports {HR_DQ6}]
set_property SLEW FAST [get_ports {HR_DQ6}]
set_property PACKAGE_PIN Y14 [get_ports {HR_DQ7}]
set_property IOSTANDARD LVCMOS18 [get_ports {HR_DQ7}]
set_property DRIVE 8 [get_ports {HR_DQ7}]
set_property SLEW FAST [get_ports {HR_DQ7}]
set_property PACKAGE_PIN A1 [get_ports {VGA_G0}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G0}]
set_property DRIVE 8 [get_ports {VGA_G0}]
set_property SLEW SLOW [get_ports {VGA_G0}]
set_property PACKAGE_PIN B1 [get_ports {VGA_B0}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B0}]
set_property DRIVE 8 [get_ports {VGA_B0}]
set_property SLEW SLOW [get_ports {VGA_B0}]
set_property PACKAGE_PIN D1 [get_ports {VGA_HSYNC}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_HSYNC}]
set_property DRIVE 8 [get_ports {VGA_HSYNC}]
set_property SLEW SLOW [get_ports {VGA_HSYNC}]
set_property PACKAGE_PIN E1 [get_ports {VGA_G3}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G3}]
set_property DRIVE 8 [get_ports {VGA_G3}]
set_property SLEW SLOW [get_ports {VGA_G3}]
set_property PACKAGE_PIN F1 [get_ports {SD_MOSI}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_MOSI}]
set_property DRIVE 8 [get_ports {SD_MOSI}]
set_property SLEW SLOW [get_ports {SD_MOSI}]
set_property PACKAGE_PIN G1 [get_ports {VGA_R2}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R2}]
set_property DRIVE 8 [get_ports {VGA_R2}]
set_property SLEW SLOW [get_ports {VGA_R2}]
set_property PACKAGE_PIN J1 [get_ports {SD_CS_N}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_CS_N}]
set_property DRIVE 8 [get_ports {SD_CS_N}]
set_property SLEW SLOW [get_ports {SD_CS_N}]
set_property PACKAGE_PIN K1 [get_ports {STAT0}]
set_property IOSTANDARD LVCMOS33 [get_ports {STAT0}]
set_property DRIVE 8 [get_ports {STAT0}]
set_property SLEW SLOW [get_ports {STAT0}]
set_property PACKAGE_PIN L1 [get_ports {STAT2}]
set_property IOSTANDARD LVCMOS33 [get_ports {STAT2}]
set_property DRIVE 8 [get_ports {STAT2}]
set_property SLEW SLOW [get_ports {STAT2}]
set_property PACKAGE_PIN M1 [get_ports {GPIO_OUT4}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT4}]
set_property DRIVE 8 [get_ports {GPIO_OUT4}]
set_property SLEW SLOW [get_ports {GPIO_OUT4}]
set_property PACKAGE_PIN P1 [get_ports {GPIO_OUT6}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT6}]
set_property DRIVE 8 [get_ports {GPIO_OUT6}]
set_property SLEW SLOW [get_ports {GPIO_OUT6}]
set_property PACKAGE_PIN A13 [get_ports {GPIO_OUT3}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT3}]
set_property DRIVE 8 [get_ports {GPIO_OUT3}]
set_property SLEW SLOW [get_ports {GPIO_OUT3}]
set_property PACKAGE_PIN A14 [get_ports {AUD_PWM}]
set_property IOSTANDARD LVCMOS33 [get_ports {AUD_PWM}]
set_property DRIVE 8 [get_ports {AUD_PWM}]
set_property SLEW SLOW [get_ports {AUD_PWM}]
set_property PACKAGE_PIN A15 [get_ports {STAT1}]
set_property IOSTANDARD LVCMOS33 [get_ports {STAT1}]
set_property DRIVE 8 [get_ports {STAT1}]
set_property SLEW SLOW [get_ports {STAT1}]
set_property PACKAGE_PIN A16 [get_ports {UART_RX}]
set_property IOSTANDARD LVCMOS33 [get_ports {UART_RX}]
set_property PACKAGE_PIN A18 [get_ports {UART_TX}]
set_property IOSTANDARD LVCMOS33 [get_ports {UART_TX}]
set_property DRIVE 8 [get_ports {UART_TX}]
set_property SLEW SLOW [get_ports {UART_TX}]
set_property PACKAGE_PIN A19 [get_ports {SD_SCK}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_SCK}]
set_property DRIVE 8 [get_ports {SD_SCK}]
set_property SLEW SLOW [get_ports {SD_SCK}]
create_clock -name motherboard_clk -period 40.000 [get_ports SYS_CLK]
set_property CONFIG_VOLTAGE 3.3 [current_design]
set_property CFGBVS VCCO [current_design]
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 1 [current_design]
report_io -file /home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2/evidence/vivado-io.rpt
report_drc -checks {BIVC-1 NSTD-1 UCIO-1} -file /home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2/evidence/vivado-io-drc.rpt
set errors [get_drc_violations -filter {SEVERITY == Error}]
if {[llength $errors]} {error "FPGA pin/bank check failed"}
exit
