#!/bin/bash
set -euo pipefail
cd /app
python3 -I -B /tests/verify.py /app/release.json --out /logs/verifier
