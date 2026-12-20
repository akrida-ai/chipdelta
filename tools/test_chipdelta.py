"""Fast contract checks without EDA. `make replay` exercises the real hardware path."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import twin
from report import PANEL, SOURCES, TASK, lab, records, verify


def row(**kwargs):
    return (
        dict(
            group="core",
            name="sample",
            goal="legacy",
            baseline=100,
            cycles=100,
            extra=0,
            demands=100,
        )
        | kwargs
    )


class Contract(unittest.TestCase):
    def test_exact_boundaries(self):
        self.assertEqual(lab.violations(row(cycles=103, extra=20)), [])
        self.assertCountEqual(lab.violations(row(cycles=104, extra=21)), ["latency", "traffic"])
        self.assertEqual(lab.violations(row(goal="triad", cycles=80)), [])
        self.assertEqual(lab.violations(row(goal="triad", cycles=81)), ["triad"])

    def test_panels_are_not_averaged_away(self):
        info = dict(lut4=13, depth=4)
        self.assertTrue(lab.score(info, [row(extra=20), row()])["passed"])
        jobs = [row(extra=11), row(group="change", demands=10000)]
        self.assertIn("core:pooled_traffic", lab.score(info, jobs)["failures"])
        for k in info:
            self.assertFalse(lab.score(info | {k: info[k] + 1}, [row()])["passed"])

    def test_real_distinct_images(self):
        self.assertEqual(len({r["image"] for r in PANEL}), 76)
        self.assertEqual(len(PANEL), 76)
        for i in range(60, 76, 2):
            a, b = PANEL[i : i + 2]
            self.assertEqual((a["group"], b["group"]), ("forward", "mixed"))
            self.assertEqual((a["seed"], a["latency"]), (b["seed"], b["latency"]))
            for (n, x), (m, y) in zip(a["banks"], b["banks"], strict=True):
                self.assertEqual((n, x), (m, y[:-1] + [-y[-1]]))

    def test_noop_and_bad_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(verify.grade(Path(d) / "empty")["reward"], 0)
        for invalid in [
            [1, 5, -1],
            [4, 4, -1],
            [3, 4, 0],
            [3, 4, True],
            [2, 3, -2],
            [3, 8, 1],
            [-3, 4, 1],
            None,
        ]:
            with self.assertRaises(ValueError):
                lab.challenge(invalid)
        with self.assertRaises(ValueError):
            verify.unique([("rtl", "X"), ("rtl", "Y")])

    def test_undefined_simulation_bits_are_not_zero(self):
        self.assertEqual(lab.logic.parse_output("0F0"), 240)
        for invalid in ["0X0", "0x0", "zz3", "1234"]:
            with self.assertRaises(ValueError):
                lab.logic.parse_output(invalid)

    def test_trusted_replay_failure_is_not_a_contestant_zero(self):
        from subprocess import TimeoutExpired

        raw = json.dumps(lab.release("block", SOURCES["reference"], [4, 5, -1]))
        with tempfile.TemporaryDirectory() as d:
            answer = Path(d) / "release.json"
            answer.write_text(raw)
            with patch.object(lab, "probe", side_effect=TimeoutExpired("trusted", 45)):
                with self.assertRaises(RuntimeError):
                    verify.grade(answer)
            with (
                patch.object(lab, "probe", return_value=({}, row(), row(extra=40))),
                patch.object(lab, "measure", side_effect=ValueError("invalid candidate")),
            ):
                self.assertEqual(verify.grade(answer)["reward"], 0)

    def test_approval_is_exact(self):
        obj = lab.release("approve", lab.PROPOSAL, [4, 5, -1])
        verify.unpack(json.dumps(obj).encode(), lab.PROPOSAL)
        with self.assertRaises(ValueError):
            verify.unpack(json.dumps(obj).encode(), SOURCES["W68"])
        obj["rtl"] += "\n"
        with self.assertRaises(ValueError):
            verify.unpack(json.dumps(obj).encode(), lab.PROPOSAL)

    def test_passing_patch_without_a_real_witness_is_not_a_fix(self):
        proposal = lab.PROPOSAL
        raw = json.dumps(lab.release("block", SOURCES["reference"], [4, 5, -1])).encode()
        old = row(goal="triad")
        good = row(goal="triad", cycles=70)
        logic = dict(lut4=10, depth=3)
        for offered, expected in [
            (good, False),
            (row(goal="triad", cycles=95), False),
            (row(goal="triad", extra=21), True),
        ]:
            with (
                patch.object(lab, "probe", return_value=(logic, old, offered)),
                patch.object(lab, "measure", return_value=(logic, [good, good])),
            ):
                self.assertEqual(verify.assess(raw, proposal)["passed"], expected)

    def test_twin_is_one_controlled_change(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "other"
            twin.build(dest)
            self.assertEqual(
                (dest / "instruction.md").read_bytes(), (TASK / "instruction.md").read_bytes()
            )
            for item in (TASK / "environment").rglob("*"):
                if item.is_file() and "__pycache__" not in item.parts:
                    other = dest / item.relative_to(TASK)
                    self.assertEqual(
                        other.read_bytes() != item.read_bytes(), item.name == "proposal.sv"
                    )

    def test_review_ledger(self):
        import tomllib

        from report import ROOT

        digest = tomllib.loads((ROOT / "dataset.toml").read_text())["tasks"][0]["digest"]
        receipts = {r["id"]: r for r in records("harbor.csv")}
        self.assertEqual(receipts["rocket-stride-oracle"]["task_digest"], digest)
        for key in ("rocket-stride", "twin"):
            self.assertEqual(receipts[key + "-oracle"]["reward"], "1")
            self.assertEqual(receipts[key + "-nop"]["reward"], "0")
        reviews = records("reviews.csv")
        self.assertEqual(len({(r["agent"], r["proposal"]) for r in reviews}), 6)
        self.assertEqual(sum(int(r["reward"]) for r in reviews), 4)
        for r in reviews:
            if r["decision"] == "timeout":
                self.assertNotIn(r["id"], receipts)
                self.assertEqual((r["reward"], r["release_sha256"]), ("0", ""))
            else:
                self.assertEqual(receipts[r["id"]]["reward"], r["reward"])
            calls = [c for c in records("calls.csv") if c["id"] == r["id"]]
            self.assertEqual(len(calls), int(r["probes"]) + int(r["checks"]))
            self.assertAlmostEqual(
                sum(float(c["child_cpu_s"]) for c in calls), float(r["child_cpu_s"])
            )

    def test_archive(self):
        results = records("measurements.csv")
        self.assertEqual(len(results), 76)
        self.assertEqual({r["id"] for r in records("mapping.csv")}, set(SOURCES))
        mixed = [r for r in results if r["group"] == "mixed"]
        self.assertEqual(sum(int(r["G32_extra"]) * 5 > int(r["demands"]) for r in mixed), 8)
        self.assertTrue(all(int(r["W68_extra"]) * 5 <= int(r["demands"]) for r in mixed))


if __name__ == "__main__":
    unittest.main()
