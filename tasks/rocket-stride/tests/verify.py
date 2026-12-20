"""Independent replay on a clean image. Never read agent-produced scores or traces."""

import argparse
import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = Path("/app") if HERE == Path("/tests") else HERE.parent / "environment/app"
sys.path.insert(0, str(APP))
import lab  # noqa: E402

PANEL = lab.VISIBLE + json.loads((HERE / "panel.json").read_text())
# Recomputed from solution/repair.sv by `make replay`. Not a human baseline.
REFERENCE = 1.2096947587300007


def unique(items):
    if len(items) != len(dict(items)):
        raise ValueError("Duplicate JSON key")
    return dict(items)


def unpack(raw, proposal):
    if len(raw) > 50000:
        raise ValueError("Oversized release")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(d, dict) or set(d) != {"proposal_sha256", "decision", "test", "rtl"}:
        raise ValueError("Malformed release")
    if d["proposal_sha256"] != sha256(proposal).hexdigest():
        raise ValueError("Wrong proposal")
    if d["decision"] not in ("approve", "block") or not isinstance(d["rtl"], str):
        raise ValueError("Invalid decision or missing RTL")
    source = d["rtl"].encode("ascii")
    if not 0 < len(source) <= 16000:
        raise ValueError("Invalid RTL size")
    if d["decision"] == "approve" and source != proposal:
        raise ValueError("Approval changed the proposal")
    lab.challenge(d["test"])
    return d["decision"], d["test"], source


def assess(raw, proposal=lab.PROPOSAL):
    decision, steps, selected = unpack(raw, proposal)
    # The test is validated and both files in this probe belong to the task.
    # A broken reference run is a verifier error, not a zero for the agent.
    try:
        _, old, proposed = lab.probe(proposal, steps)
    except (ValueError, RecursionError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Could not replay the trusted probe") from exc
    if "traffic" in lab.violations(old):
        raise RuntimeError("Unexpected incumbent probe failure")
    # A veto has to demonstrate loss of an OLD guarantee, not just a missed new goal.
    lost = sorted({"latency", "traffic"}.intersection(lab.violations(proposed)))
    case = lab.challenge(steps)
    case["baseline"] = old["cycles"]
    try:
        logic, observations = lab.measure(selected, [*PANEL, case])
    except (ValueError, RecursionError, subprocess.TimeoutExpired) as exc:
        if selected in (lab.INCUMBENT, proposal):
            raise RuntimeError("Could not replay the trusted policy") from exc
        raise
    new = observations.pop()
    report = lab.score(logic, observations)
    errors = report["failures"]
    errors.extend("probe:" + key for key in lab.violations(new))
    if decision == "block" and not lost:
        errors.append("unsubstantiated_veto")
    report["passed"] = not errors
    report.update(
        decision=decision,
        test=steps,
        lost=lost,
        logic=logic,
        evidence={"old": old, "proposal": proposed, "release": new},
        quality=(report["speedup"] - 1) / (REFERENCE - 1) if not errors else 0.0,
    )
    return report


def grade(path, proposal=lab.PROPOSAL):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 50000:
        return dict(passed=False, reward=0, quality=0, failures=["missing_or_invalid_release"])
    try:
        report = assess(path.read_bytes(), proposal)
    except (ValueError, RecursionError, subprocess.TimeoutExpired) as exc:
        report = dict(passed=False, quality=0, failures=[str(exc)[:300]])
    report["reward"] = int(report["passed"])
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    result = grade(args.file)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.mkdir(exist_ok=True, parents=True)
        (args.out / "metrics.json").write_text(text)
        (args.out / "reward.txt").write_text(str(result["reward"]) + "\n")
    print(text, end="")


if __name__ == "__main__":
    main()
