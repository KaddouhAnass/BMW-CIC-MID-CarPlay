/* Linux SH syscall ABI; stdout only. Not native QNX. */
    .text
    .align 2
    .global r02e_linux_write
    .type r02e_linux_write,@function
r02e_linux_write:
    mov #4,r3
    trapa #0x13
    rts
    nop
    .size r02e_linux_write,.-r02e_linux_write
    .section .note.GNU-stack,"",@progbits
