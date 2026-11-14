/* First bytes of CODE 1, after the 4-byte segment header the packer prepends.
   The ROM enters that header (ORI.B #1,D0) and falls through to here.
   jbsr is PC-relative, so this stays valid wherever LoadSeg places the image.
   A5 is already the Toolbox base; nothing here touches it. */
.section .text.start,"ax",@progbits
.globl start
start:
    jbsr main
    .short 0xA9F4

/* Debian's m68k libgcc leaves 32-bit PC branches (61 FF plus a long
   displacement). The 68000 executes that prefix as a one-byte branch and
   then hits an F-line opcode. These five helpers are the only ones the
   game needs, and every branch below is a 16-bit PC-relative jbsr. */
.text
.globl __mulsi3
__mulsi3:
    movew %sp@(4), %d0
    muluw %sp@(10), %d0
    movew %sp@(6), %d1
    muluw %sp@(8), %d1
    addw %d1, %d0
    swap %d0
    clrw %d0
    movew %sp@(6), %d1
    muluw %sp@(10), %d1
    addl %d1, %d0
    rts

.globl __udivsi3
__udivsi3:
    movel %d2, %sp@-
    movel %sp@(12), %d1
    movel %sp@(8), %d0
    cmpil #65536, %d1
    bccs 1f
    movel %d0, %d2
    clrw %d2
    swap %d2
    divuw %d1, %d2
    movew %d2, %d0
    swap %d0
    movew %sp@(10), %d2
    divuw %d1, %d2
    movew %d2, %d0
    bras 3f
1:
    movel %d1, %d2
2:
    lsrl #1, %d1
    lsrl #1, %d0
    cmpil #65536, %d1
    bccs 2b
    divuw %d1, %d0
    andil #65535, %d0
    movel %d2, %d1
    muluw %d0, %d1
    swap %d2
    muluw %d0, %d2
    swap %d2
    tstw %d2
    bnes 4f
    addl %d2, %d1
    bcss 4f
    cmpl %sp@(8), %d1
    blss 3f
4:
    subql #1, %d0
3:
    movel %sp@+, %d2
    rts

.globl __divsi3
__divsi3:
    movel %d2, %sp@-
    moveq #1, %d2
    movel %sp@(12), %d1
    bpls 1f
    negl %d1
    negb %d2
1:
    movel %sp@(8), %d0
    bpls 2f
    negl %d0
    negb %d2
2:
    movel %d1, %sp@-
    movel %d0, %sp@-
    jbsr __udivsi3
    addql #8, %sp
    tstb %d2
    bpls 3f
    negl %d0
3:
    movel %sp@+, %d2
    rts

.globl __umodsi3
__umodsi3:
    movel %d2, %sp@-
    movel %d3, %sp@-
    movel %sp@(12), %d2
    movel %sp@(16), %d3
    movel %d3, %sp@-
    movel %d2, %sp@-
    jbsr __udivsi3
    addql #8, %sp
    movel %d3, %sp@-
    movel %d0, %sp@-
    jbsr __mulsi3
    addql #8, %sp
    subl %d0, %d2
    movel %d2, %d0
    movel %sp@+, %d3
    movel %sp@+, %d2
    rts

.globl __modsi3
__modsi3:
    movel %d2, %sp@-
    movel %d3, %sp@-
    movel %sp@(12), %d2
    movel %sp@(16), %d3
    movel %d3, %sp@-
    movel %d2, %sp@-
    jbsr __divsi3
    addql #8, %sp
    movel %d3, %sp@-
    movel %d0, %sp@-
    jbsr __mulsi3
    addql #8, %sp
    subl %d0, %d2
    movel %d2, %d0
    movel %sp@+, %d3
    movel %sp@+, %d2
    rts
