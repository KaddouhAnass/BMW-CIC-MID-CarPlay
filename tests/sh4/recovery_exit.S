/* Linux SH syscall ABI for the freestanding research test only. Not QNX. */
    .text
    .align 2
    .global r02aa_linux_exit
    .type r02aa_linux_exit,@function
r02aa_linux_exit:
    mov #1,r3
    trapa #0x1f
.Lstop:
    bra .Lstop
    nop
    .size r02aa_linux_exit,.-r02aa_linux_exit
    .section .note.GNU-stack,"",@progbits
