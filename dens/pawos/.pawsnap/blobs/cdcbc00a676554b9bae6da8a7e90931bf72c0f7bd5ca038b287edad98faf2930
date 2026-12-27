; PawOS QEMU boot pilot - stage 1 experiment, slice 1.
; Original Antler & Paw bootstrap. This is the ONLY assembly in PawOS and
; it exists for one reason: firmware hands control to a 512 byte sector
; before any PawLang code can run. It contains no kernel logic. The boot
; phases it prints are defined in boot/kernel-stub.paw and kernel/*.paw;
; when pawc can target bare metal this sector loads PawLang code instead
; of printing the phase list itself.
; Legacy BIOS boot sector (QEMU SeaBIOS) - an experiment harness, not the
; final UEFI path from ROADMAP.md. Prints to VGA text (int 10h) and to
; COM1 serial (0x3f8) so QEMU can capture a boot log headlessly.
; Assembled by boot/build.py (our own tiny assembler, no GNU toolchain).

org 0x7c00

start:
    cli
    xor ax, ax
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov sp, 0x7c00
    sti

    ; COM1 init: interrupts off, divisor 1 (115200), 8n1, DTR+RTS.
    mov dx, 0x3f9
    mov al, 0x00
    out dx, al
    mov dx, 0x3fb
    mov al, 0x80
    out dx, al
    mov dx, 0x3f8
    mov al, 0x01
    out dx, al
    mov dx, 0x3f9
    mov al, 0x00
    out dx, al
    mov dx, 0x3fb
    mov al, 0x03
    out dx, al
    mov dx, 0x3fc
    mov al, 0x03
    out dx, al

    mov si, msg
print_loop:
    lodsb
    test al, al
    jz halt
    mov bl, al
    mov ah, 0x0e
    mov bh, 0x00
    int 0x10
serial_wait:
    mov dx, 0x3fd
    in al, dx
    test al, 0x20
    jz serial_wait
    mov dx, 0x3f8
    mov al, bl
    out dx, al
    jmp print_loop

halt:
    cli
    hlt
    jmp halt

msg:
    db "PawOS 0.1.0-pilot - cold start", 13, 10
    db "[boot] ColdStart", 13, 10
    db "[boot] ConsoleUp", 13, 10
    db "[boot] MemoryMapped", 13, 10
    db "[boot] SchedulerArmed", 13, 10
    db "[boot] SyscallsLive", 13, 10
    db "[boot] Idle", 13, 10
    db "PawOS boot stub: OK - halted, PawLang kernel not loaded yet", 13, 10, 0

    times 510-($-$$) db 0
    dw 0xaa55
