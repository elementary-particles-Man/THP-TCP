# PROTON Platform P0

ASM-first host substrate for the PROTON runtime.

This is the first executable vertical slice of the platform, not the complete
PHOTON/HIP/Vulkan model backend. It deliberately keeps the control substrate
small and deterministic so that the later harness and backend adapters have a
stable boundary.

## P0 responsibilities

- x86-64 CPU capability probe for AVX2, FMA, F16C, and OS-enabled XMM/YMM state.
- One fixed process arena obtained directly through the Linux `mmap` syscall.
- 64-byte event records in a 64-slot cache-line-aligned ring.
- Monotonic event sequence numbers and a small copy/verification API.
- Static Linux ELF binaries with no libc, no dynamic loader, and no runtime dependency.

## Layering

```text
proton-harness       workspace, approval, tools, conversation
        |
proton-control       model registry, resource plan, scheduler, audit
        |
PROTON ASM P0        CPU probe, arena, event ring, ABI substrate
        |
runtime adapters      PHOTON / llama.cpp / Vulkan / HIP / CPU
```

The ASM substrate is not allowed to infer model-specific policy. PHOTON and
GPU backends will be connected through an explicit ABI in a later phase.

## Build and verify

```sh
make
make check
```

Expected output:

```text
PROTON ASM ABI smoke PASS
PROTON ASM P0 checks PASS
```

The current contract uses the System V AMD64 calling convention. The next
phase adds a backend descriptor and a harness-facing request/response ring;
that phase must preserve the fixed-resource and fail-closed behavior here.

