.section .rodata.mac_media,"a",@progbits
.balign 4
.global mac_rom
mac_rom:
.incbin "../roms/Macintosh-128K-28BA61CE.rom"
.balign 4
.global sector_map
sector_map:
.incbin ".pio/catalog/map.bin"
.balign 4
.global packed_chunks
packed_chunks:
.incbin ".pio/catalog/chunks.bin"
