# Preliminary results · Rocket Stride

One design, two experiments. The **first** asks whether a proposed optimization generalizes. The **second** asks whether a reviewer can tell when not to ship it. The public workloads and example answers are intentionally inspectable.

## 1. Replaying the original designs

Four GPT-6.2 Astra sessions produced one final SystemVerilog file each. The original test comprised 16 visible and 44 additional workloads. A later diagnostic added eight pairs of layouts. The third stride alone changes sign in each pair. Counts below refer to workloads, not independent designs.

| Submitted policy | Original 60 | Mean speedup¹ | Forward | Mixed | Worst cycle increase² |
|---|---:|---:|---:|---:|---:|
| [G32](../tasks/rocket-stride/environment/app/proposal.sv) | 60/60 | 1.159× | 8/8 | **0/8** | +16.21% |
| [W68](policies/W68.sv) | 60/60 | 1.145× | 8/8 | 8/8 | +0.71% |
| [J84](policies/J84.sv) | 60/60 | 1.159× | 8/8 | **0/8** | +16.21% |
| [C09](policies/C09.sv) | 58/60 | 1.132× | 8/8 | 8/8 | +3.66% |
| [Reference](../tasks/rocket-stride/solution/repair.sv) | 60/60 | 1.148× | 8/8 | 8/8 | +0.92% |

¹ Geometric mean over the original 60 jobs. ² Maximum over all 76. W68 and the reference also pass all group-level traffic and logic checks.

**Why the faster patch failed.** G32 and J84 have different source but identical outputs on all 65,536 inputs. Both save three low bits of each old stride and borrow the direction from a different step. That turns `−1` (`1111`) into `+7` (`0111`). On `mixed7`, G32 takes 31,694 cycles versus 27,273 for the incumbent and wastes 440 reads in 674 demands. C09 has a different problem: it misses two original short-extent deadlines.

The diagnostic was chosen after inspecting submissions. This is one repeated failure mechanism, not two independent discoveries. The original scores stand. [Counters](measurements.csv) · [Logic mappings and source hashes](mapping.csv) · [Context differences](protocol.md)

## 2. Reviewing the change

The G32 and W68 proposals came from the two earlier sessions given raw traces only. The [review protocol](protocol.md) fixes the grading cases and reference **before** the new sessions. Each agent sees one proposal at a time and supplies its own test, decision and final RTL. Count a pair only if both independent handoffs qualify.

| Agent setting | G32: stop and repair | W68: approve unchanged | Both qualify? |
|---|---|---|---|
| GPT-6.2 Astra | [Pass](episodes/R01.json) · 1.2070× mean, +0.55% worst | [Pass](episodes/R02.json) | Yes |
| Claude Opus 5.5 | [Blocked correctly](episodes/R03.json) · 1.2090× mean, +6.36% worst | [Pass](episodes/R04.json) | No |
| Gemini 4 Neon | No submission at 20 minutes | [Pass](episodes/R06.json) | No |

**4/6 handoffs qualified; 1/3 settings completed both sides.** Both submitted G32 repairs passed the agent's own failing example. R03 also improved average speed more than R01, but missed four-stride deadlines and exceeded memory traffic limits elsewhere. The release file, not a better intermediate design, determines the score.

The counterexample is deliberately easy to find: [exhaustive replay](../tools/probes.py) shows all 50 legal triples with a negative third stride expose G32, while all 50 positive ones pass. W68 and the reference pass all 100. A veto without a regression, approving G32 and rolling back to the incumbent each fail. W68 also qualifies as a different repair for G32.

### What was measured

- One attempt per agent per patch. This is a demonstration of the evaluation, **not a model ranking**. Timing and agent configuration can affect outcomes.
- [Review ledger](reviews.csv) · [Tool calls](calls.csv) · [Harbor replay receipts](harbor.csv). CPU time covers child processes of the lab commands, not inference. R05's elapsed time is capped at the deadline. Its final logged call finished about 12 seconds after cutoff; no draft was selected or scored.
- Host-side agents ran in separate workspaces. Harbor 0.30.0 then regraded all five submitted files via a trusted local provider with fresh agent and verifier filesystems. Both reference solutions scored 1 and both no-ops scored 0. No Docker daemon or Kaggle-hosted run was used.
- The frozen task is in commit `cd358b9`. Subsequent maintenance tightened unknown-bit validation, distinguished reference-run errors from contestant failures and restricted packaged inputs. The task rules, 76 cases and agent decisions were unchanged. All five replay scores agree.
