; PROTON platform P0 ABI constants.
; System V AMD64 calling convention.  No libc or runtime dependency.

%define PROTON_ABI_VERSION       100

%define PROTON_CPU_AVX2          0x00000001
%define PROTON_CPU_FMA           0x00000002
%define PROTON_CPU_F16C          0x00000004
%define PROTON_CPU_OS_YMM        0x00000008
%define PROTON_CPU_REQUIRED      0x0000000f

%define PROTON_ARENA_DEFAULT     0x00200000
%define PROTON_EVENT_BYTES       64
%define PROTON_EVENT_SLOTS       64

%define PROTON_EVENT_BOOT        1
%define PROTON_EVENT_BACKEND     2
%define PROTON_EVENT_ERROR       3

%define PROTON_STATUS_OK         0
%define PROTON_STATUS_BLOCKED    1

