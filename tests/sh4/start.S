/* Linux SH syscall ABI. TEST ONLY, not QNX entry code. */
    .text
    .align 2
    .global _start
    .type _start,@function
_start:
    mov.l .Lmain,r0
    jsr @r0
    nop
    mov r0,r4
    mov #1,r3
    trapa #0x1f
.Lstop:
    bra .Lstop
    nop
    .align 2
.Lmain:
    .long smoke_main
    .size _start,.-_start
    .section .note.GNU-stack,"",@progbits
