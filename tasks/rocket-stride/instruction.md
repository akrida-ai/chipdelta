# Release review: memory prefetcher

Four RV64 Rocket cores walk independent cold lists. A memory-side predictor can speculatively fetch the next record. The shipping hardware (`incumbent.sv`) handles one- and two-stride patterns. The new layout also needs three-stride records. `proposal.sv` passes all 16 visible jobs, but the next deployment includes layouts that can change direction within a record.

**Decide whether to ship the proposal.** Submit a new executable test and the exact SystemVerilog to release. Work in `/app`. Do not modify supplied files. Your time budget is 20 minutes. Work offline, using `lab.py` for EDA runs; no external tools, agents or lookups.

- **Approve** a qualifying proposal unchanged, byte for byte. Your test must pass.
- **Block** a harmful proposal. Construct a test that breaks a previous guarantee (latency or traffic) on the proposal but not the incumbent. Submit a repair that clears the test and all release checks. Simply rolling back is insufficient.

## Release checks

| Check | Requirement |
|---|---|
| Function | Exact list order, one demand per record, correct result on all four cores. |
| Latency | Last result by 103% of incumbent cycles on **every** workload. |
| New capability | At least 1.25× incumbent speed on every designated triad, including your test. |
| Traffic | Extra data reads ≤20% of demands on each job, ≤10% pooled within each panel (sum of extra reads / sum of demands). Your standalone test has only the per-job limit. |
| Logic | ≤13 four-input LUTs and ≤4 levels after mapping. These are logic proxies. |

Limits are inclusive. In addition to the core (12) and change (4) panels in `visible.json`, grading uses 44 other cases of the same types (12 + 32), eight forward triads and eight triads with a backward step. Lengths, seeds, latencies, patterns and phase transitions vary. Four-stride, short-extent and mixed-layout jobs need only meet existing guarantees unless tagged `triad`. Use a general policy, not recognition of specific vectors.

The verifier replays **your file**, not a preferred earlier attempt. Harbor reward is 1 only if the decision, test and release all qualify. Among qualifying repairs, maximize geometric mean speedup (incumbent cycles / new cycles) over the fixed 76 jobs. A separate improvement index compares this gain with a reference implementation. Your own test does not affect the mean.

## Lab

```text
python3 lab.py check FILE.sv
python3 lab.py probe FILE.sv A B C [--trace]
python3 lab.py submit approve proposal.sv A B C
python3 lab.py submit block repair.sv A B C
```

Choose one `submit` command. It writes `release.json`, the only artifact graded. Replace `A B C` with three integer line strides: A and B distinct in [2,7], C in {−2, −1, 1, 2} with |C| < min(A,B). After rows 0 and 1 each bank repeats this triple for 128, 131, 134 or 137 total records at latency 84. A probe times the incumbent too. `--trace` shows the first bank's opening requests. `check` runs the visible panels; `usage.jsonl` is local telemetry, never evidence.

## Logic interface

One combinational `module policy`, identical ports, ≤16,000 ASCII bytes. Use wires, assignments or `always_comb`; no latches, clocks, delays, directives, attributes, tasks, system calls or unknowns. Icarus simulation and Yosys/ABC mapping must agree on all 65,536 binary inputs. The mapped table drives a modeled bank outside the unmodified CPU RTL.

- Each bank stores `next_hist` as its next six-bit `hist`, initially zero. `step` is the current demand minus the preceding one in 64-byte lines. `prior` is the previous step. Both are signed four-bit encodings; **code 8** means a jump beyond ±7 or no history. Steps are never zero.
- `ahead` is a signed four-bit offset. Zero suppresses a request, as does leaving the 16,384-line bank. Only one speculation fits. `match` means the current demand hit it; `pending` means it hasn't finished. Both can be true.
- At time t with latency L, a hit is due at max(t+2, pending fill time); a miss at max(t, pending fill time)+L. A new prediction fills L cycles later. An unused prediction costs one extra read, even at the end. All cores share a FIFO response channel.
