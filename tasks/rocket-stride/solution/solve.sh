#!/bin/bash
set -euo pipefail
cd /app
python3 lab.py probe proposal.sv 4 5 -1 --trace
python3 lab.py check /solution/repair.sv
python3 lab.py submit block /solution/repair.sv 4 5 -1
