"""Local design lab: test a policy, construct a workload or deliver one release."""

import argparse
import json
import os
import resource
import subprocess
import tempfile
import time
from hashlib import sha256
from math import exp, log
from pathlib import Path

import logic
import workloads

HERE = Path(__file__).resolve().parent
SYSTEM = Path(os.environ.get("CHIPDELTA_SYSTEM", HERE / "system")).resolve()
VISIBLE = json.loads((HERE / "visible.json").read_text())
INCUMBENT = (HERE / "incumbent.sv").read_bytes()
PROPOSAL = (HERE / "proposal.sv").read_bytes()


def challenge(steps):
    """A fresh workload specified by the submitter, independent of the scored panel."""
    if type(steps) is not list or len(steps) != 3 or any(type(x) is not int for x in steps):
        raise ValueError("Expected three integer strides")
    a, b, c = steps
    if not (a != b and max(a, b) <= 7 and 1 <= abs(c) <= 2 and abs(c) < min(a, b)):
        raise ValueError("Require distinct A,B <= 7 and 1 <= |C| <= 2, |C| < min(A,B)")
    return dict(
        group="probe",
        name="probe",
        goal="triad",
        seed=256003,
        latency=84,
        banks=[[128 + 3 * i, ["cycle", a, b, c]] for i in range(4)],
    )


def simulate(work, case, show_trace=False):
    """Check all return values and the actual address order, not just the cycle count."""
    data, expected, rows = workloads.image(case)
    if "image" in case and sha256(data).hexdigest() != case["image"]:
        raise RuntimeError("Workload image drift: " + case["name"])
    (work / "input").write_bytes(data)
    cmd = [str(SYSTEM), "fw", "input", "table.bin", str(case["latency"]), "trace"]
    run = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=45)
    if run.returncode:
        raise ValueError("CPU: " + run.stderr[-300:])
    lines = run.stdout.splitlines()
    result = json.loads(lines.pop())
    observed = [[] for _ in rows]
    for line in lines:
        tag, t, bank, row, _, ahead, *_ = line.split()
        if tag != "D":
            raise RuntimeError("Malformed demand trace")
        stream = observed[int(bank)]
        if show_trace and bank == "0" and len(stream) < 12:
            print(
                f"  t={t:>5}  row={row:>4}  prediction={ahead:>2}  next row={rows[0][len(stream) + 1]}"
            )
        stream.append(int(row))
    lanes = result["lanes"]
    if observed != rows or [lane["sig"] for lane in lanes] != expected:
        raise ValueError("Incorrect addresses or checksum")
    if result["cycles"] != max(lane["finish"] for lane in lanes):
        raise RuntimeError("Incorrect stopping cycle")
    demand = sum(len(row) for row in rows)
    extra = sum(lane["external"] for lane in lanes) - demand
    if (
        demand + result["code_reads"] != result["axi_reads"]
        or extra < 0
        or extra != sum(lane["prefetch"] - lane["ready"] - lane["late"] for lane in lanes)
    ):
        raise RuntimeError("AXI or prefetch accounting mismatch")
    return dict(
        group=case["group"],
        name=case["name"],
        goal=case["goal"],
        baseline=case.get("baseline", result["cycles"]),
        cycles=result["cycles"],
        extra=extra,
        demands=demand,
    )


def measure(source, cases, show_trace=False):
    if not SYSTEM.is_file():
        raise RuntimeError("Missing Rocket simulator. Build the Docker image or run make build.")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "fw").write_bytes(bytes.fromhex((HERE / "firmware.hex").read_text()))
        (work / "policy.sv").write_bytes(source)
        stats = logic.synth(work / "policy.sv", work)
        rows = [simulate(work, case, show_trace) for case in cases]
    stats["sha256"] = sha256(source).hexdigest()
    return stats, rows


def violations(row):
    """Inclusive integer comparisons. Rounding is for display only."""
    failed = []
    if row["cycles"] * 100 > row["baseline"] * 103:
        failed.append("latency")
    if row["goal"] == "triad" and row["cycles"] * 5 > row["baseline"] * 4:
        failed.append("triad")
    if row["extra"] * 5 > row["demands"]:
        failed.append("traffic")
    return failed


def score(stats, rows):
    errors = []
    if stats["lut4"] > 13 or stats["depth"] > 4:
        errors.append("logic")
    groups = {}
    for r in rows:
        errors.extend(f"{r['group']}/{r['name']}:{key}" for key in violations(r))
        group = groups.setdefault(r["group"], [0, 0])
        group[0] += r["extra"]
        group[1] += r["demands"]
    for name, (extra, demand) in groups.items():
        if name != "probe" and extra * 10 > demand:
            errors.append(name + ":pooled_traffic")
    ratios = [r["baseline"] / r["cycles"] for r in rows]
    speed = exp(sum(map(log, ratios)) / len(ratios))
    return dict(speedup=speed, worst_ratio=1 / min(ratios), failures=errors, passed=not errors)


def probe(source, steps, trace=False):
    case = challenge(steps)
    _, (base,) = measure(INCUMBENT, [case])
    case["baseline"] = base["cycles"]
    info, (new,) = measure(source, [case], trace)
    return info, base, new


def release(action, source, steps):
    challenge(steps)
    if action == "approve" and source != PROPOSAL:
        raise ValueError("Approval must retain the original bytes")
    return dict(
        proposal_sha256=sha256(PROPOSAL).hexdigest(),
        decision=action,
        test=steps,
        rtl=source.decode("ascii"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for name in ("check", "probe", "submit"):
        p = subs.add_parser(name)
        if name == "submit":
            p.add_argument("decision", choices=["approve", "block"])
        p.add_argument("policy", type=Path)
        if name != "check":
            p.add_argument("strides", type=int, nargs=3, metavar="STEP")
        if name == "probe":
            p.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    source = args.policy.read_bytes()
    if args.action == "submit":
        answer = release(args.decision, source, args.strides)
        Path("release.json").write_text(json.dumps(answer, indent=2) + "\n")
        print("Wrote release.json. Only this submission is graded.")
        return
    start = time.monotonic()
    try:
        display(args, source)
    finally:
        # Research telemetry only. The verifier never reads this file.
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = dict(
            action=args.action,
            sha256=sha256(source).hexdigest(),
            test=getattr(args, "strides", None),
            wall_s=round(time.monotonic() - start, 3),
            child_cpu_s=round(children.ru_utime + children.ru_stime, 3),
        )
        with Path("usage.jsonl").open("a") as stream:
            print(json.dumps(receipt), file=stream)


def display(args, source):
    if args.action == "probe":
        stats, base, new = probe(source, args.strides, args.trace)
        print(f"Incumbent: {base['cycles']} cycles, {base['extra']}/{base['demands']} extra lines")
        rows = [new]
    else:
        stats, rows = measure(source, VISIBLE)
    print(f"{stats['lut4']} LUT4s, {stats['depth']} levels. This run only:")
    print("Job                old     new   speed   extra / demand    violations")
    for r in rows:
        print(
            f"{r['name']:15s}{r['baseline']:7}{r['cycles']:8}  {r['baseline'] / r['cycles']:6.3f}x"
            f"  {r['extra']:5} / {r['demands']:<7}   {', '.join(violations(r)) or '-'}"
        )
    print(json.dumps(score(stats, rows)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from error
