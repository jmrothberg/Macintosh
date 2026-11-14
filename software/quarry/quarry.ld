/* One position-independent image. PC-relative references stay valid when the
   ROM loads this blob at whatever address the heap gives it. */
OUTPUT_FORMAT(elf32-m68k)
OUTPUT_ARCH(m68k)
ENTRY(start)
SECTIONS {
  . = 0;
  .text : {
    *(.text.start)
    *(.text .text.*)
    *(.rodata .rodata.*)
  }
  .data : { *(.data .data.*) }
  .bss : { *(.bss .bss.*) *(COMMON) }
  /DISCARD/ : { *(.note*) *(.comment) *(.eh_frame*) *(.gnu*) *(.group*) }
}
