# Macintosh on owner-tested repaired D3/C3, XC7A100T-1CSG324C.
# Pin assignments copied from the tested BASIC CSG324 map.
# Scalar ports follow the BASIC plug-card top. CSG324 fits the
# 22 mm C3 socket. Do not load the FGG484 bit here.
#
# SYS_CLK is M.2 contact 49 (C3 CLK_VGA_IN, 25 MHz). T5 is bank 34 MRCC.
# Config balls stay dedicated Master-SPI x1. M[2:0] = 001 on the card.

# T5 IO_L12P_T1_MRCC_34  M.2 49
set_property PACKAGE_PIN T5 [get_ports {SYS_CLK}]
set_property IOSTANDARD LVCMOS33 [get_ports {SYS_CLK}]
# T11 IO_L19P_T3_A10_D26_14  M.2 51
set_property PACKAGE_PIN T11 [get_ports {RESET_N}]
set_property IOSTANDARD LVCMOS33 [get_ports {RESET_N}]
# V17 IO_L18N_T2_A11_D27_14  M.2 19
set_property PACKAGE_PIN V17 [get_ports {DIV_SEL0}]
set_property IOSTANDARD LVCMOS33 [get_ports {DIV_SEL0}]
# V16 IO_L16N_T2_A15_D31_14  M.2 21
set_property PACKAGE_PIN V16 [get_ports {DIV_SEL1}]
set_property IOSTANDARD LVCMOS33 [get_ports {DIV_SEL1}]
# U9 IO_L21P_T3_DQS_34  M.2 55
set_property PACKAGE_PIN U9 [get_ports {UART_RX}]
set_property IOSTANDARD LVCMOS33 [get_ports {UART_RX}]
# T9 IO_L24P_T3_A01_D17_14  M.2 57
set_property PACKAGE_PIN T9 [get_ports {UART_TX}]
set_property IOSTANDARD LVCMOS33 [get_ports {UART_TX}]
# T6 IO_L23N_T3_34  M.2 64
set_property PACKAGE_PIN T6 [get_ports {VGA_R0}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R0}]
# U6 IO_L22N_T3_34  M.2 62
set_property PACKAGE_PIN U6 [get_ports {VGA_R1}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R1}]
# U7 IO_L22P_T3_34  M.2 60
set_property PACKAGE_PIN U7 [get_ports {VGA_R2}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R2}]
# U8 IO_25_34  M.2 58
set_property PACKAGE_PIN U8 [get_ports {VGA_R3}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_R3}]
# V2 IO_L9N_T1_DQS_34  M.2 72
set_property PACKAGE_PIN V2 [get_ports {VGA_G0}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G0}]
# T3 IO_L11N_T1_SRCC_34  M.2 70
set_property PACKAGE_PIN T3 [get_ports {VGA_G1}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G1}]
# T4 IO_L12N_T1_MRCC_34  M.2 68
set_property PACKAGE_PIN T4 [get_ports {VGA_G2}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G2}]
# U4 IO_L8P_T1_34  M.2 66
set_property PACKAGE_PIN U4 [get_ports {VGA_G3}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_G3}]
# U2 IO_L9P_T1_DQS_34  M.2 71
set_property PACKAGE_PIN U2 [get_ports {VGA_B0}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B0}]
# U1 IO_L7P_T1_34  M.2 73
set_property PACKAGE_PIN U1 [get_ports {VGA_B1}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B1}]
# T1 IO_L17N_T2_34  M.2 75
set_property PACKAGE_PIN T1 [get_ports {VGA_B2}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B2}]
# V1 IO_L7N_T1_34  M.2 74
set_property PACKAGE_PIN V1 [get_ports {VGA_B3}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_B3}]
# V4 IO_L10N_T1_34  M.2 67
set_property PACKAGE_PIN V4 [get_ports {VGA_HSYNC}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_HSYNC}]
# U3 IO_L8N_T1_34  M.2 69
set_property PACKAGE_PIN U3 [get_ports {VGA_VSYNC}]
set_property IOSTANDARD LVCMOS33 [get_ports {VGA_VSYNC}]
# A1 IO_L9N_T1_DQS_AD7N_35  no M.2 contact (carrier pin is open)
set_property PACKAGE_PIN A1 [get_ports {PIXEL_CLK}]
set_property IOSTANDARD LVCMOS33 [get_ports {PIXEL_CLK}]
# A3 IO_L8N_T1_AD14N_35  no M.2 contact (carrier pin is open)
set_property PACKAGE_PIN A3 [get_ports {VIDEO_DE}]
set_property IOSTANDARD LVCMOS33 [get_ports {VIDEO_DE}]
# V11 IO_L21N_T3_DQS_A06_D22_14  M.2 50
set_property PACKAGE_PIN V11 [get_ports {AUD_PWM}]
set_property IOSTANDARD LVCMOS33 [get_ports {AUD_PWM}]
# U11 IO_L19N_T3_A09_D25_VREF_14  M.2 48
set_property PACKAGE_PIN U11 [get_ports {AUD_SD}]
set_property IOSTANDARD LVCMOS33 [get_ports {AUD_SD}]
# V12 IO_L20N_T3_A07_D23_14  M.2 46
set_property PACKAGE_PIN V12 [get_ports {I2C_SCL}]
set_property IOSTANDARD LVCMOS33 [get_ports {I2C_SCL}]
# U12 IO_L20P_T3_A08_D24_14  M.2 44
set_property PACKAGE_PIN U12 [get_ports {I2C_SDA}]
set_property IOSTANDARD LVCMOS33 [get_ports {I2C_SDA}]
# T13 IO_L23P_T3_A03_D19_14  M.2 42
set_property PACKAGE_PIN T13 [get_ports {GPIO_OUT0}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT0}]
# U13 IO_L23N_T3_A02_D18_14  M.2 40
set_property PACKAGE_PIN U13 [get_ports {GPIO_OUT1}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT1}]
# T14 IO_L14P_T2_SRCC_14  M.2 38
set_property PACKAGE_PIN T14 [get_ports {GPIO_OUT2}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT2}]
# V14 IO_L22N_T3_A04_D20_14  M.2 36
set_property PACKAGE_PIN V14 [get_ports {GPIO_OUT3}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT3}]
# U14 IO_L22P_T3_A05_D21_14  M.2 34
set_property PACKAGE_PIN U14 [get_ports {GPIO_OUT4}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT4}]
# T15 IO_L14N_T2_SRCC_14  M.2 32
set_property PACKAGE_PIN T15 [get_ports {GPIO_OUT5}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT5}]
# T16 IO_L15N_T2_DQS_DOUT_CSO_B_14  M.2 22
set_property PACKAGE_PIN T16 [get_ports {GPIO_OUT6}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT6}]
# U16 IO_L18P_T2_A12_D28_14  M.2 20
set_property PACKAGE_PIN U16 [get_ports {GPIO_OUT7}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_OUT7}]
# U18 IO_L17N_T2_A13_D29_14  M.2 9
set_property PACKAGE_PIN U18 [get_ports {GPIO_IN0}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN0}]
# T18 IO_L7N_T1_D10_14  M.2 11
set_property PACKAGE_PIN T18 [get_ports {GPIO_IN1}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN1}]
# V15 IO_L16P_T2_CSI_B_14  M.2 23
set_property PACKAGE_PIN V15 [get_ports {GPIO_IN2}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN2}]
# U17 IO_L17P_T2_A14_D30_14  M.2 17
set_property PACKAGE_PIN U17 [get_ports {GPIO_IN3}]
set_property IOSTANDARD LVCMOS33 [get_ports {GPIO_IN3}]
# V7 IO_L20P_T3_34  M.2 61
set_property PACKAGE_PIN V7 [get_ports {SD_SCK}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_SCK}]
# V6 IO_L20N_T3_34  M.2 63
set_property PACKAGE_PIN V6 [get_ports {SD_MOSI}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_MOSI}]
# V5 IO_L10P_T1_34  M.2 65
set_property PACKAGE_PIN V5 [get_ports {SD_MISO}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_MISO}]
# T8 IO_L24N_T3_34  M.2 59
set_property PACKAGE_PIN T8 [get_ports {SD_CS_N}]
set_property IOSTANDARD LVCMOS33 [get_ports {SD_CS_N}]
# V9 IO_L21N_T3_DQS_34  M.2 56
set_property PACKAGE_PIN V9 [get_ports {STAT0}]
set_property IOSTANDARD LVCMOS33 [get_ports {STAT0}]
# T10 IO_L24N_T3_A00_D16_14  M.2 54
set_property PACKAGE_PIN T10 [get_ports {STAT1}]
set_property IOSTANDARD LVCMOS33 [get_ports {STAT1}]
# V10 IO_L21P_T3_DQS_14  M.2 52
set_property PACKAGE_PIN V10 [get_ports {STAT2}]
set_property IOSTANDARD LVCMOS33 [get_ports {STAT2}]

create_clock -period 40.000 -name sys_clk [get_ports SYS_CLK]

# Bank 0 VCCO is 3.3 V on this card, so CFGBVS is tied to VCCO.
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]

# W25Q128, Master SPI x1. HOLD and WP are tied high on the card.
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 1 [current_design]
set_property BITSTREAM.CONFIG.CONFIGRATE 33 [current_design]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]

# Explicit related domains: 25 MHz * 26 / 20 core and *26 /13 display (50 MHz).
create_generated_clock -name mac_core_clk -source [get_ports SYS_CLK] -multiply_by 13 -divide_by 10 [get_pins core_buffer/O]
create_generated_clock -name mac_pixel_clk -source [get_ports SYS_CLK] -multiply_by 2 [get_pins pixel_buffer/O]
# Async external signals stop at first synchronizer stages only. Remaining
# stages retain normal timing; do not cut the whole keyboard/SD/I2C path.
set_false_path -from [get_ports UART_RX] -to [get_pins -hier -regexp {keyboard/sync_reg\[0\]/D}]
set_false_path -from [get_ports SD_MISO] -to [get_pins -hier -regexp {.*/miso_sync_reg\[0\]/D}]
set_false_path -from [get_ports I2C_SCL] -to [get_pins -hier -regexp {.*/scl_sync_reg\[0\]/D}]
set_false_path -from [get_ports I2C_SDA] -to [get_pins -hier -regexp {.*/sda_sync_reg\[0\]/D}]
# RESET_N only asserts resets asynchronously. Each operating domain releases
# through its own three-flop synchronizer after MMCM lock.
set_false_path -from [get_ports RESET_N]
# Screen size changes on a click. wide_sync is the pixel-clock synchronizer.
set_false_path -from [get_cells -hier -regexp {.*screen_wide_reg}] -to [get_pins -hier -regexp {.*wide_sync_reg\[[0-9]+\]/D}]
set_false_path -from [get_cells -hier -regexp {.*screen_wide_reg}] -to [get_pins -hier -regexp {.*use_wide_reg/D}]
# One-way "frame captured" level into the 50 MHz pixel clock.
set_false_path -from [get_cells -hier -regexp {.*video/completed_reg}] -to [get_pins -hier -regexp {.*completed_sync_reg\[0\]/D}]
# Routing budgets, not a claim of measured peripheral/analogue timing.
set_output_delay -clock mac_pixel_clk -max 5 [get_ports {VGA_* VIDEO_DE}]
set_output_delay -clock mac_pixel_clk -min 0 [get_ports {VGA_* VIDEO_DE}]
set_output_delay -clock mac_core_clk -max 10 [get_ports {SD_SCK SD_MOSI SD_CS_N I2C_SCL I2C_SDA}]
set_output_delay -clock mac_core_clk -min 0 [get_ports {SD_SCK SD_MOSI SD_CS_N I2C_SCL I2C_SDA}]
# LEDs, unused GPIO and pulse-density audio have no external sampling clock.
set_false_path -to [get_ports {STAT* GPIO_OUT* AUD_PWM AUD_SD UART_TX}]
