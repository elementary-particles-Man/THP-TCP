; PROTON platform P0: fixed-resource host substrate.
; Original implementation for this workspace.
; System V AMD64 ABI, Linux x86-64, NASM syntax.

bits 64
default rel

%include "proton_abi.inc"

global proton_platform_probe
global proton_arena_init
global proton_arena_base
global proton_arena_size
global proton_event_emit
global proton_event_count
global proton_event_copy

section .bss
alignb 64
proton_arena_ptr:   resq 1
proton_arena_len:   resq 1
proton_event_next:  resq 1
alignb 64
proton_events:      resb PROTON_EVENT_BYTES * PROTON_EVENT_SLOTS

section .text

; uint32_t proton_platform_probe(void)
; Returns capability bits: AVX2, FMA, F16C, and OS-enabled XMM/YMM state.
proton_platform_probe:
    push rbx
    xor eax, eax
    cpuid
    mov r9d, eax                 ; maximum basic leaf

    xor r8d, r8d
    cmp r9d, 1
    jb .probe_done

    mov eax, 1
    xor ecx, ecx
    cpuid
    mov r10d, ecx

    test ecx, (1 << 27)         ; OSXSAVE
    jz .no_os_ymm
    xor ecx, ecx
    xgetbv
    and eax, 0x6                 ; XMM and YMM state enabled by the OS
    cmp eax, 0x6
    jne .no_os_ymm
    or r8d, PROTON_CPU_OS_YMM
.no_os_ymm:

    test r10d, (1 << 12)        ; FMA
    jz .no_fma
    or r8d, PROTON_CPU_FMA
.no_fma:
    test r10d, (1 << 29)        ; F16C
    jz .no_f16c
    or r8d, PROTON_CPU_F16C
.no_f16c:

    cmp r9d, 7
    jb .probe_done
    mov eax, 7
    xor ecx, ecx
    cpuid
    test ebx, (1 << 5)          ; AVX2
    jz .probe_done
    or r8d, PROTON_CPU_AVX2

.probe_done:
    mov eax, r8d
    pop rbx
    ret

; void *proton_arena_init(uint64_t bytes)
; Reserves one process arena with mmap.  Passing zero selects 2 MiB.
; Returns the base address, or a negative Linux errno in RAX.
proton_arena_init:
    mov rax, [proton_arena_ptr]
    test rax, rax
    jnz .arena_existing

    test rdi, rdi
    jnz .arena_size_ok
    mov rdi, PROTON_ARENA_DEFAULT
.arena_size_ok:
    mov [proton_arena_len], rdi

    mov eax, 9                  ; SYS_mmap
    xor edi, edi                ; addr = NULL
    mov rsi, [proton_arena_len]
    mov edx, 3                  ; PROT_READ | PROT_WRITE
    mov r10d, 0x22              ; MAP_PRIVATE | MAP_ANONYMOUS
    mov r8, -1                  ; fd = -1
    xor r9d, r9d                ; offset = 0
    syscall
    cmp rax, -4095
    jae .arena_failed
    mov [proton_arena_ptr], rax
.arena_existing:
    mov rax, [proton_arena_ptr]
    ret
.arena_failed:
    mov qword [proton_arena_len], 0
    ret

proton_arena_base:
    mov rax, [proton_arena_ptr]
    ret

proton_arena_size:
    mov rax, [proton_arena_len]
    ret

; uint64_t proton_event_emit(uint32_t type, uint32_t status, uint64_t value)
; Returns the monotonically increasing event sequence number.
proton_event_emit:
    mov r9, rdx                 ; preserve value across RDTSC
    mov eax, 1
    lock xadd [proton_event_next], rax
    mov r11, rax                ; sequence number

    mov rcx, rax
    and ecx, PROTON_EVENT_SLOTS - 1
    shl rcx, 6
    lea r8, [proton_events + rcx]

    mov [r8 + 0], r11
    rdtsc
    shl rdx, 32
    or rax, rdx
    mov [r8 + 8], rax
    mov [r8 + 16], edi
    mov [r8 + 20], esi
    mov [r8 + 24], r9
    mov qword [r8 + 32], 0
    mov qword [r8 + 40], 0
    mov qword [r8 + 48], 0
    mov qword [r8 + 56], 0

    mov rax, r11
    ret

proton_event_count:
    mov rax, [proton_event_next]
    ret

; int proton_event_copy(uint64_t sequence, void *destination)
; Copies a still-resident 64-byte event record. Returns 0 or 1 if overwritten.
proton_event_copy:
    mov rax, rdi
    and eax, PROTON_EVENT_SLOTS - 1
    shl rax, 6
    lea r8, [proton_events + rax]
    cmp [r8], rdi
    jne .event_miss

    mov rcx, 8
    mov rdi, rsi
    mov rsi, r8
    rep movsq
    xor eax, eax
    ret
.event_miss:
    mov eax, 1
    ret

