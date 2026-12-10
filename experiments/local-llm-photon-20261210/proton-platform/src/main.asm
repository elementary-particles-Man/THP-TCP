; PROTON platform P0 executable: no libc, no dynamic loader.

bits 64
default rel

%include "proton_abi.inc"

global _start
extern proton_platform_probe
extern proton_arena_init
extern proton_event_emit

section .rodata
msg_pass:    db "PROTON ASM platform P0 PASS", 10
msg_pass_n equ $ - msg_pass
msg_blocked: db "PROTON ASM platform P0 BLOCKED: CPU AVX2/FMA/F16C/OS state required", 10
msg_blocked_n equ $ - msg_blocked
msg_arena:   db "PROTON ASM platform P0 BLOCKED: arena mmap failed", 10
msg_arena_n equ $ - msg_arena

section .text

_start:
    call proton_platform_probe
    mov ebx, eax
    and eax, PROTON_CPU_REQUIRED
    cmp eax, PROTON_CPU_REQUIRED
    jne .blocked

    xor edi, edi
    call proton_arena_init
    test rax, rax
    js .arena_failed

    mov edi, PROTON_EVENT_BOOT
    xor esi, esi
    mov rdx, rax
    call proton_event_emit
    mov edi, 1
    mov rsi, msg_pass
    mov edx, msg_pass_n
    call .write
    xor edi, edi
    jmp .exit

.blocked:
    mov edi, 1
    mov rsi, msg_blocked
    mov edx, msg_blocked_n
    call .write
    mov edi, 2
    jmp .exit

.arena_failed:
    mov edi, 1
    mov rsi, msg_arena
    mov edx, msg_arena_n
    call .write
    mov edi, 3

.exit:
    mov eax, 60
    syscall

.write:
    mov eax, 1
    syscall
    ret

