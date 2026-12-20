# ChipDelta

**Can an AI agent improve a working chip design without breaking what already works?**

ChipDelta starts at code review. An agent inherits working RTL, a proposed change and a passing regression suite. It must **approve** a good change untouched, or **block** a bad one with a runnable counterexample and a repair. A fresh verifier reruns the submitted hardware. A faster average cannot cancel a broken guarantee.

## A patch that looked fast

A prefetcher predicts which memory line the CPU will need next. Both agent-written policies in the review pair passed the same 60 checks. The faster one, G32, averaged **1.159×** the incumbent's speed. Then we reversed one stride in each of eight layouts.

![G32 met the 1.25× speed target on eight forward layouts and on none of the eight matched, mixed-direction layouts.](results/stride.svg)

On a repeating `+4, +5, −1` stride, G32 predicts `+7` instead of `−1`. At line 18 it requests line 25, not 17. The result is still correct, but the four cores finish **8.4% later** than before.

| Same test, 530 demands | Cycles ↓ | Wasted reads ↓ | Decision |
|---|---:|---:|---|
| [Incumbent](tasks/rocket-stride/environment/app/incumbent.sv) | 18,625 | 0 | Baseline; misses the new speed target |
| [G32 proposal](tasks/rocket-stride/environment/app/proposal.sv) | 20,192 | 344 | Block |
| [Reference repair](tasks/rocket-stride/solution/repair.sv) | 12,796 | 8 | Qualifies |
| [W68 proposal](results/policies/W68.sv) | 12,757 | 4 | Approve unchanged |

We designed the direction test **after** reading those submissions, then froze it before a new paired review. **All three agents approved W68. One delivered a qualifying fix for G32.** One repair failed the deadline on a workload (+6.36% cycles, limit +3%) despite a **1.209×** mean speedup. The **1.207×** repair passed. The third agent timed out.

[Preliminary results and all submissions](results/README.md) · [Agent instructions](tasks/rocket-stride/instruction.md) · [Verifier](tasks/rocket-stride/tests/verify.py)

## Reproduce

```sh
make report   # Recompute tables from saved counters. Python 3.11+, no model or EDA tools.
make demo     # Build Rocket and reproduce the sign flip. Docker, Linux amd64.
make replay   # Recheck the archived policies and regrade each submitted release.
```

The public task follows the [Kaggle Harbor starter](https://github.com/Kaggle/kaggle-benchmark-harbor-starter-template). With Docker Compose and `uv`:

```sh
uv tool install --python 3.12 'harbor==0.30.0'
harbor lint --select ALL tasks/rocket-stride
harbor run -p tasks/rocket-stride -a nop       # expected reward: 0
harbor run -p tasks/rocket-stride -a oracle    # expected reward: 1
```

**Scope:** one public development family, not a leaderboard. Verilator runs four RV64 Rocket cores; only the external prediction policy changes. Memory timing is modeled. LUT counts are logic proxies, not silicon area or signoff. [Build, scoring and matched control](METHOD.md)
