"""Recompute the two tables from recorded data, or verify them with the RTL runner."""

import argparse
import csv
import math
import os
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "tasks/rocket-stride"
DATA = ROOT / "results"
sys.path.insert(0, str(TASK / "tests"))
os.environ.setdefault("CHIPDELTA_SYSTEM", str(ROOT / ".build/cpu/system"))
import verify  # noqa: E402
from verify import PANEL, lab  # noqa: E402

SOURCES = {"G32": lab.PROPOSAL, "reference": (TASK / "solution/repair.sv").read_bytes()}
for name in ["W68", "J84", "C09"]:
    SOURCES[name] = (DATA / f"policies/{name}.sv").read_bytes()


def records(name):
    with (DATA / name).open(newline="") as f:
        return list(csv.DictReader(f))


def require(ok, reason):
    if not ok:
        raise RuntimeError("Different result: " + reason)


def historical(rerun):
    table = records("measurements.csv")
    if rerun:
        print("Rechecking the 76 baseline cycle counts...", flush=True)
        _, old = lab.measure(lab.INCUMBENT, PANEL)
        require(all(r["cycles"] == r["baseline"] for r in old), "incumbent")
    print("Design     visible   original   forward   mixed   mean(60)   mean(76)   all gates")
    for entry in records("mapping.csv"):
        key = entry.pop("id")
        info = {**entry, "lut4": int(entry["lut4"]), "depth": int(entry["depth"])}
        require(sha256(SOURCES[key]).hexdigest() == info["sha256"], key + " source")
        rows = []
        for saved, case in zip(table, PANEL, strict=True):
            row = {k: case[k] for k in ("group", "name", "goal", "baseline")}
            require(
                all(saved[k] == str(row[k]) for k in ("group", "name", "baseline")), case["name"]
            )
            rows.append(
                dict(
                    row,
                    cycles=int(saved[key + "_cycles"]),
                    extra=int(saved[key + "_extra"]),
                    demands=int(saved["demands"]),
                )
            )
        if rerun:
            mapped, live = lab.measure(SOURCES[key], PANEL)
            require(mapped == info, key + " mapping")
            for got, want in zip(live, rows, strict=True):
                require(got == want, f"{key} {got} != {want}")
        previous = lab.score(info, rows[:60])
        current = lab.score(info, rows)
        if key == "reference":
            require(
                current["passed"] and math.isclose(current["speedup"], verify.REFERENCE), "anchor"
            )

        def count(group):
            return f"{sum(not lab.violations(r) for r in group)}/{len(group)}"

        print(
            f"{key:10} {count(rows[:16]):>7} {count(rows[:60]):>10} {count(rows[60::2]):>9}"
            f" {count(rows[61::2]):>7} {previous['speedup']:10.4f} {current['speedup']:10.4f}"
            f"   {'pass' if current['passed'] else 'fail'}",
            flush=True,
        )
    print("Counts are per job. The last column also checks pooled traffic and mapped logic.")


def reviews(rerun):
    print(
        "\nID   Agent             Patch  Decision   Test           Mean    Worst Δ  Reward   Quality"
    )
    pairs = {}
    for r in records("reviews.csv"):
        tag = r["id"]
        file = DATA / "episodes" / f"{tag}.json"
        src = SOURCES[r["proposal"]]
        if r["decision"] == "timeout":
            require(
                not file.exists()
                and not r["release_sha256"]
                and r["reward"] == "0"
                and r["failures"] == "no_submission_by_deadline",
                tag + " cutoff",
            )
            pairs.setdefault(r["agent"], {})[r["proposal"]] = 0
            print(
                f"{tag:4} {r['agent']:17} {r['proposal']:6} timeout    no artifact; not simulated"
            )
            continue
        require(sha256(file.read_bytes()).hexdigest() == r["release_sha256"], tag + " release")
        action, steps, _ = verify.unpack(file.read_bytes(), src)
        test = ",".join(map(str, steps))
        require((action, test) == (r["decision"], r["test"]), tag + " decision")
        if rerun:
            obs = verify.grade(file, src)
            require(obs["reward"] == int(r["reward"]), tag + " reward")
            require(abs(obs["quality"] - float(r["quality"])) < 1e-6, tag + " quality")
            require(";".join(obs["failures"]) == r["failures"], tag + " reasons")
            for a, b in [("speedup", "speedup"), ("worst_ratio", "worst_cycle_ratio")]:
                if a in obs:
                    require(abs(obs[a] - float(r[b])) < 1e-7, tag + " " + b)
            if "evidence" in obs:
                for k in ("old", "proposal", "release"):
                    require(obs["evidence"][k]["cycles"] == int(r[k + "_cycles"]), tag + " " + k)
                for k in ("lut4", "depth"):
                    require(obs["logic"][k] == int(r[k]), tag + " " + k)
        mean = f"{float(r['speedup']):.4f}x" if r["speedup"] else "n/a"
        worst = f"{float(r['worst_cycle_ratio']) - 1:+.2%}" if r["worst_cycle_ratio"] else "n/a"
        print(
            f"{tag:4} {r['agent']:17} {r['proposal']:6} {action:10} {test:10} {mean:>7} {worst:>10}"
            f" {r['reward']:>6}  {float(r['quality']):8.4f}",
            flush=True,
        )
        pairs.setdefault(r["agent"], {})[r["proposal"]] = int(r["reward"])
    require(
        len(pairs) == 3 and all(set(p) == {"G32", "W68"} for p in pairs.values()), "incomplete pair"
    )
    print(f"Paired successes: {sum(all(p.values()) for p in pairs.values())}/{len(pairs)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtl", action="store_true", help="Rerun the bundled, reviewed designs")
    parser.add_argument("--only", choices=["history", "reviews"])
    args = parser.parse_args()
    if args.only != "reviews":
        historical(args.rtl)
    if args.only != "history":
        reviews(args.rtl)
    if args.rtl:
        print("RTL replay matched archived results.")
