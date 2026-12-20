# Running a review

`dataset.toml` pins one [Harbor](https://docs.harborframework.com/tasks/overview) task. The matched control changes **only the proposed policy** in the solver's input. Generate it in a new directory; run it in an independent session without the first transcript. Give a solver the instruction and the built image, **not** this repository, the answers or test files.

```sh
python3 -B tools/twin.py .build/control
harbor run -p .build/control -a oracle
harbor run -p .build/control -a nop
```

Each task has a 20-minute agent limit, a non-root user and no runtime network. Use an external agent harness; an agent that downloads dependencies inside the container will need adaptation. The initial image build needs network access. The [pilot protocol](results/protocol.md) specifies the additional cooperative call budget. Avoid running unreviewed RTL on a trusted host.

## Scoring

`lab.py submit` writes one [release](results/episodes/): proposal digest, decision, signed-stride test and final RTL. Harbor copies `/app/release.json` into a [separate verifier](https://docs.harborframework.com/tasks/separate-verifier). No claimed scores, tool logs or edits to the lab count.

1. Recreate the agent's test. An approval must preserve the proposal byte for byte. A block must violate **latency or traffic** on the submitted test, relative to the incumbent. The final revision must clear the same test, including the new speed target.
2. Map the exact SystemVerilog with Yosys/ABC. Compare the mapped outputs with Icarus on all 65,536 possible inputs. Run the resulting truth table in a four-bank model attached to the simulated processor. Check list order, demand counts and final signatures against a separate Python calculation.
3. Replay all 76 [declared workloads](tasks/rocket-stride/instruction.md#release-checks). Every check must pass: ≤13 four-input LUTs, ≤4 levels, ≤3% slowdown per workload, ≥1.25× speed on triads and ≤20% extra data reads per job / ≤10% pooled per panel. There is no requirement to match the reference code.

`reward.txt` contains 1 for a qualified release, otherwise 0. `metrics.json` includes the witness, failed requirements and a secondary quality index: **(S − 1) / (1.209695 − 1)**, where S is the geometric mean of incumbent / submitted cycle counts across the fixed 76 jobs. The reference factor is shown rounded. A failed gate forces quality to 0; qualifying designs can beat 1. The authored reference establishes feasibility, not human performance. Paired success requires both decisions and releases to pass.

## Build and provenance

[Build script](tasks/rocket-stride/environment/src/build.sh) verifies hashes for Verilator 5.054 and the [LiteX Rocket configuration](https://github.com/litex-hub/pythondata-cpu-rocket/tree/d641037640637471e82646e69a055475cd2abfab) (`LitexConfig_linux_4_1`). The repository does not vendor Rocket or the toolchain. See the upstream [license](https://github.com/litex-hub/pythondata-cpu-rocket/blob/d641037640637471e82646e69a055475cd2abfab/LICENSE). The [firmware](tasks/rocket-stride/environment/src/walk.c) reads immutable lists. The [memory target](tasks/rocket-stride/environment/src/bank.cc) models a single outstanding speculation per bank and a shared FIFO. These are synthetic layouts, not production traffic.

For a native replay use a disposable Debian 12 amd64 host. Match the [Dockerfile](tasks/rocket-stride/environment/Dockerfile); other versions can change LUT mappings.

```sh
apt-get update
apt-get install -y ca-certificates curl python3 g++ make perl \
  iverilog=11.0-1.1+b1 yosys=0.23-6 berkeley-abc=1.01+20221019git70cb339+dfsg-4
make test         # contract checks, no hardware build
make replay-host  # build once under .build/, then resimulate
python3 -B tools/probes.py  # optional: enumerate all 100 legal tests after building
```

To reproduce the 148-byte program in `app/firmware.hex` with Debian's RISC-V GCC 12.2 and binutils 2.40, use `make firmware` after installing `gcc-riscv64-unknown-elf` and `binutils-riscv64-unknown-elf`.

This is an intentionally public example. Its proposals, cases, answers and lineage should stay out of any future private evaluation. The release decision measures this finite contract, not the absence of all possible regressions.
