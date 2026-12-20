"""Materialize the same task with the other submitted patch, in a new directory."""

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "tasks/rocket-stride"


def build(dest):
    shutil.copytree(TASK, dest, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(ROOT / "results/policies/W68.sv", dest / "environment/app/proposal.sv")
    (dest / "solution/repair.sv").unlink()
    (dest / "solution/solve.sh").write_text("""#!/bin/bash
set -euo pipefail
cd /app
python3 lab.py probe proposal.sv 4 5 -1 --trace
python3 lab.py check proposal.sv
python3 lab.py submit approve proposal.sv 4 5 -1
""")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest", type=Path)
    build(p.parse_args().dest)
