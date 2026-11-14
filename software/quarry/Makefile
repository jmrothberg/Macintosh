# Quarry is C compiled to position-independent 68000.
# m68k-linux-gnu-gcc with -mpcrel emits PC-relative code and leaves A5 for the
# 64K ROM Toolbox. Retro68's own startup is not used: it can reference traps
# this ROM does not have. The container supplies the cross compiler.
ROOT := $(abspath $(CURDIR)/../..)
CFLAGS68 := -m68000 -Os -ffreestanding -fno-pic -mpcrel -ffixed-a5 -fno-builtin \
	-fno-asynchronous-unwind-tables -fno-unwind-tables -fno-jump-tables \
	-Wall -Wextra -Wno-unused-parameter -msoft-float -fno-store-merging \
	-Werror=frame-larger-than=2048
SRCS68 := start.s main.c world.c player.c play.c render.c support.c

.PHONY: all host disk elf image clean

all: host disk

host: hostmain
	./hostmain

hostmain: hostmain.c world.c player.c play.c render.c game.h
	gcc -DHOST -O2 -Wall -Wextra -Wno-unused-parameter -o hostmain hostmain.c world.c player.c play.c render.c

image:
	docker build -t quarry-m68k .

ifeq ($(IN_DOCKER),1)
quarry.elf: $(SRCS68) quarry.ld traps.h game.h
	m68k-linux-gnu-gcc $(CFLAGS68) -nostdlib -T quarry.ld -Wl,--emit-relocs -o quarry.elf $(SRCS68)
	m68k-linux-gnu-nm quarry.elf | awk '$$3=="start" && $$1!="00000000" { exit 1 }'
endif

disk: image
	docker run --rm -e IN_DOCKER=1 -v $(ROOT):/src -w /src/software/quarry quarry-m68k make quarry.elf
	python3 pack.py
	python3 build_disk.py

clean:
	rm -f hostmain quarry.elf Quarry.bin
