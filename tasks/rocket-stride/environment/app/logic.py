"""Map one pure combinational policy, expand its netlist, compare RTL exhaustively.
All 2**16 rows are fed into the real-system runner by a fixed pin packing.
This is a runner for reviewed local experiments, not a security boundary.
"""

import hashlib
import json
import re
import subprocess
import sys
from array import array
from functools import lru_cache
from pathlib import Path

N = 65536
INPUT = {"hist": 6, "step": 4, "prior": 4, "match": 1, "pending": 1}
OUTPUT = {"next_hist": 6, "ahead": 4}
TEST = """module tb;
reg [15:0] a;
wire [9:0] b;
policy dut(.hist(a[5:0]),.step(a[9:6]),.prior(a[13:10]),.match(a[14]),.pending(a[15]),.next_hist(b[5:0]),.ahead(b[9:6]));
integer k;
initial begin for(k=0;k<65536;k=k+1) begin a=k;#1;$display("%h",b);end $finish;end
endmodule
"""


def command(args, cwd):
    x = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=30)
    if x.returncode:
        raise ValueError((x.stdout + x.stderr)[-1800:])
    return x.stdout


def validate(src):
    if not src.isascii() or len(src) > 16000:
        raise ValueError("ASCII only, at most 16000 bytes")
    code = re.sub(r"//[^\n]*|/\*.*?\*/", " ", src, flags=re.S)
    m = re.search(
        r'[`$"\\#@]|\(\*|\b(?:initial|final|always|always_ff|always_latch|program|primitive|interface|specify|import|export|bind|force|wait|time|fork|task|include|while|repeat|forever)\b',
        code,
    )
    if m or re.findall(r"\bmodule\s+(\w+)", code) != ["policy"]:
        raise ValueError(
            "one combinational policy with assign or always_comb only: "
            + (m.group() if m else "module")
        )


@lru_cache(maxsize=1)
def columns():
    return tuple(
        int.from_bytes(
            bytes(sum(((8 * j + k) >> b & 1) << k for k in range(8)) for j in range(N // 8)),
            "little",
        )
        for b in range(16)
    )


def expand(module):
    mask = (1 << N) - 1
    values = {"0": (0, 0), "1": (mask, 0)}
    drivers = {}
    ports = module["ports"]
    m = 0
    if ports.keys() != (INPUT | OUTPUT).keys():
        raise ValueError("Port names must match")
    for k, n in (INPUT | OUTPUT).items():
        p = ports[k]
        if (
            p["direction"] != ("input" if k in INPUT else "output")
            or len(p["bits"]) != n
            or p.get("offset", 0)
            or p.get("upto", 0)
        ):
            raise ValueError("Bad port " + k)
        if k in INPUT:
            for wire in p["bits"]:
                values[wire] = (columns()[m], 0)
                m += 1
    for cell in module["cells"].values():
        if cell["type"] != "$lut":
            raise ValueError("Must map to purely combinational logic")
        a = cell["connections"]["A"]
        (y,) = cell["connections"]["Y"]
        t = cell["parameters"]["LUT"]
        if len(a) > 4 or len(t) != (1 << len(a)) or set(t) - set("01"):
            raise ValueError("Bad LUT")
        drivers[y] = (a, int(t, 2))

    def solve(w):
        if w in values:
            return values[w]
        if w not in drivers:
            raise ValueError("Undriven output or X")
        a, lut = drivers[w]
        src = [solve(b) for b in a]
        col = 0
        for row in range(1 << len(src)):
            if not lut >> row & 1:
                continue
            b = mask
            for i, (x, _) in enumerate(src):
                b &= x if (row >> i) & 1 else ~x
            col |= b
        values[w] = (col, 1 + max([d for _, d in src], default=0))
        return values[w]

    bits = [solve(wire) for k in OUTPUT for wire in ports[k]["bits"]]
    bcols = [x.to_bytes(N // 8, "little") for x, d in bits]
    arr = array("H", [0]) * N
    for bit, column in enumerate(bcols):
        for i, val in enumerate(column):
            if val:
                for j in range(8):
                    arr[i * 8 + j] |= (val >> j & 1) << bit
    return arr, len(drivers), max(d for _, d in bits)


def parse_output(word):
    # Icarus can print an unknown nibble as '0X0'; int alone would read it as zero.
    if not re.fullmatch(r"[0-9a-fA-F]{3}", word):
        raise ValueError("Unknown or malformed simulation output: " + word[:12])
    return int(word, 16)


def synth(policy, work):
    if sys.byteorder != "little":
        raise RuntimeError("Little endian host required")
    work = Path(work)
    src = Path(policy).read_bytes().decode("ascii")
    validate(src)
    (work / "design.sv").write_text(src)
    (work / "tb.v").write_text(TEST)
    script = (
        "read_verilog -sv design.sv; hierarchy -check -top policy; proc; flatten; opt; "
        "check -assert; synth -noabc -top policy; abc -lut 4; clean; check -assert; "
        "write_json design.json"
    )
    command(["yosys", "-q", "-p", script], work)
    tab, count, depth = expand(json.loads((work / "design.json").read_text())["modules"]["policy"])
    command(["iverilog", "-g2012", "-s", "tb", "-o", "table.vvp", "design.sv", "tb.v"], work)
    text = command(["vvp", "table.vvp"], work).splitlines()
    if len(text) < N:
        raise ValueError("Incomplete enumeration")
    for i, s in enumerate(text[:N]):
        if parse_output(s) != tab[i]:
            raise ValueError("Simulation vs mapped logic mismatch at input " + str(i))
    data = tab.tobytes()
    (work / "table.bin").write_bytes(data)
    return dict(lut4=count, depth=depth, truth=hashlib.sha256(data).hexdigest())
