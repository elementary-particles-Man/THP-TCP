; P0 smoke test for the exported ASM platform contract.

bits 64
default rel

%include "proton_abi.inc"

global _start
extern proton_platform_probe
extern proton_arena_init
extern proton_event_count
extern proton_event_emit
extern proton_event_copy

section .rodata
ok_msg: db "PROTON ASM ABI smoke PASS", 10
ok_n equ $ - ok_msg

section .bss
alignb 64
event_copy: resb PROTON_EVENT_BYTES

section .text

_start:
    call proton_platform_probe
    and eax, PROTON_CPU_REQUIRED
    cmp eax, PROTON_CPU_REQUIRED
    jne .fail_cpu

    xor edi, edi
    call proton_arena_init
    test rax, rax
    js .fail_arena
    mov r12, rax

    mov edi, PROTON_EVENT_BACKEND
    xor esi, esi
    mov rdx, r12
    call proton_event_emit
    mov r13, rax

    call proton_event_count
    cmp rax, 1
    jne .fail_event

    mov rdi, r13
    mov rsi, event_copy
    call proton_event_copy
    test eax, eax
    jnz .fail_event
    cmp qword [event_copy + 0], r13
    jne .fail_event
    cmp dword [event_copy + 16], PROTON_EVENT_BACKEND
    jne .fail_event
    cmp qword [event_copy + 24], r12
    jne .fail_event

    mov edi, 1
    mov rsi, ok_msg
    mov edx, ok_n
    mov eax, 1
    syscall
    xor edi, edi
    jmp .exit

.fail_cpu:   mov edi, 10; jmp .exit
.fail_arena: mov edi, 11; jmp .exit
.fail_event: mov edi, 12
.exit:
    mov eax, 60
    syscall

