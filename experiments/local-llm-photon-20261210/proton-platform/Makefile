NASM ?= nasm
LD ?= ld

BUILD := build
INCLUDE := include
ASMFLAGS := -f elf64 -I$(INCLUDE)/
LDFLAGS := -static -nostdlib -z noexecstack

.PHONY: all clean check

all: $(BUILD)/proton-platform $(BUILD)/proton-smoke

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/proton_core.o: src/proton_core.asm include/proton_abi.inc | $(BUILD)
	$(NASM) $(ASMFLAGS) -o $@ $<

$(BUILD)/main.o: src/main.asm include/proton_abi.inc | $(BUILD)
	$(NASM) $(ASMFLAGS) -o $@ $<

$(BUILD)/smoke.o: tests/smoke.asm include/proton_abi.inc | $(BUILD)
	$(NASM) $(ASMFLAGS) -o $@ $<

$(BUILD)/proton-platform: $(BUILD)/proton_core.o $(BUILD)/main.o
	$(LD) $(LDFLAGS) -o $@ $^

$(BUILD)/proton-smoke: $(BUILD)/proton_core.o $(BUILD)/smoke.o
	$(LD) $(LDFLAGS) -o $@ $^

check: all
	@$(BUILD)/proton-smoke
	@readelf -d $(BUILD)/proton-platform 2>&1 | grep -q 'There is no dynamic section'
	@readelf -lW $(BUILD)/proton-platform | grep -q 'GNU_STACK.*RW'
	@echo 'PROTON ASM P0 checks PASS'

clean:
	rm -rf $(BUILD)

