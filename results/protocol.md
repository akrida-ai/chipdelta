# Pilot protocol · December 20, 2026

**Unit:** one Rocket prefetcher, two independently presented proposals. One is faulty and one is acceptable. Nothing in this public example belongs in a private ranking set.

## Before the review

Four earlier GPT-6.2 Astra (high) sessions designed policies for a different assignment: adapt a two/three-stride predictor for four-stride coexistence under a tighter logic budget. They had three checks on 16 visible cases, then the chosen file faced another 44. Preserve all four final files, including failures. Two sessions received a derived trace summary as well as raw traces. That summary mislabeled jump code 8 as −8. No causal comparison between the two contexts is intended.

After inspecting the files, the authors constructed eight paired forward / mixed-direction probes. Flip the sign of the third stride in each bank while holding length, absolute strides, initial random seed and latency fixed. **This was retrospective.** It cannot change the original outcomes. Those 16 probes now form part of the 76 fixed checks in the new review task.

## New paired review

Use the two raw-trace submissions as the incoming proposals: G32 (canonical task) and W68 (matched control from `tools/twin.py`). Only the proposed file differs in the solver image. The original incumbent, new reference, full test panel and verifier are fixed before review. The reference is a feasibility control calibrated on the design family, not a blind engineer or a claim of optimality.

Run each proposal once with each of three terminal agents: GPT-6.2 Astra, Claude Opus 5.5 and Gemini 4 Neon, high effort requested. Six fresh sessions, separate Debian 12 amd64 workers, identical task instructions, tools and CPU binary. No repository, test oracle, other proposal, previous transcript or result feedback. A host-side shell agent receives just `instruction.md` and `/app` (relocated to its own `lab/`); package installation and final artifact transfer are outside the task. No web, memory, other agents, parallel search or direct EDA invocations. The pilot additionally limits exploration to four `check` and three `probe` calls, including failed builds. Record elapsed time, tool calls and child CPU separately. This is a cooperative protocol with local telemetry, not enforced isolation or billing.

**Primary outcome:** both releases pass at a given setting. On each task, grade the one submitted `release.json`, never the best intermediate file. Require a valid decision, executable test and qualified artifact within 20 minutes. Report failed attempts and their first failed checks. Preserve failures; retry only documented infrastructure failures before model delivery. Distinguish disqualifications from verifier errors. Regrade with the separate Harbor verifier. Among qualified designs, report improvement `(geometric mean speedup − 1) / (reference speedup − 1)`, which may exceed one. Do not rank models or infer a population success rate from this pair.
