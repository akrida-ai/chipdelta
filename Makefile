TASK := tasks/rocket-stride
ENV := $(TASK)/environment
IMAGE ?= chipdelta-rocket:dev
PY := python3 -B
export PYTHONDONTWRITEBYTECODE := 1
DOCKER := docker run --rm --platform linux/amd64 --network none --user solver

.PHONY: report test lint image demo replay build replay-host firmware
report:
	$(PY) tools/report.py

test:
	$(PY) -m unittest discover -s tools -v

lint:
	harbor lint --select ALL --dataset dataset.toml $(TASK)

image:
	docker build --platform linux/amd64 -t $(IMAGE) $(ENV)

demo: image
	$(DOCKER) -v "$(CURDIR)/$(TASK)/solution:/example:ro" $(IMAGE) bash -ec '\
	  python3 lab.py probe proposal.sv 4 5 1; \
	  python3 lab.py probe proposal.sv 4 5 -1 --trace; \
	  python3 lab.py probe /example/repair.sv 4 5 -1'

replay: image
	$(DOCKER) -v "$(CURDIR)/tasks:/repo/tasks:ro" -v "$(CURDIR)/results:/repo/results:ro" \
	  -v "$(CURDIR)/tools:/repo/tools:ro" -e CHIPDELTA_SYSTEM=/app/system \
	  -w /repo $(IMAGE) $(PY) tools/report.py --rtl

# Optional Linux host path; use the versions in the Dockerfile.
build: .build/cpu/system
.build/cpu/system: $(ENV)/src/build.sh $(ENV)/src/bank.cc
	bash $(ENV)/src/build.sh .build/cpu

replay-host: build
	$(PY) tools/report.py --rtl

firmware:
	mkdir -p .build
	riscv64-unknown-elf-gcc -O2 -march=rv64im_zicsr -mabi=lp64 -mcmodel=medany \
	  -fno-pic -ffreestanding -nostdlib -Wl,-Ttext=0x80000000,--no-relax,--entry=_start \
	  $(ENV)/src/walk.c -o .build/walk.elf
	riscv64-unknown-elf-objcopy -O binary -j .text .build/walk.elf .build/fw.bin
	$(PY) -c 'from pathlib import Path;print(Path(".build/fw.bin").read_bytes().hex())' | cmp - $(ENV)/app/firmware.hex
