"""Audit every legal witness, independently of the fixed scored panel."""

from itertools import permutations

from report import SOURCES, lab, require


def audit():
    triples = [
        (a, b, c)
        for a, b in permutations(range(2, 8), 2)
        for c in (1, 2, -1, -2)
        if abs(c) < min(a, b)
    ]
    cases = [lab.challenge(list(x)) for x in triples]
    _, old = lab.measure(lab.INCUMBENT, cases)
    for case, row in zip(cases, old, strict=True):
        require(row["extra"] == 0, "unexpected incumbent speculation")
        case["baseline"] = row["cycles"]
    for name in ["G32", "W68", "reference"]:
        _, rows = lab.measure(SOURCES[name], cases)
        losses = []
        for (a, b, c), r in zip(triples, rows, strict=True):
            errors = set(lab.violations(r))
            expected = {"traffic", "latency", "triad"} if c < 0 and name == "G32" else set()
            require(errors == expected, f"{name} on {(a, b, c)}")
            if errors:
                losses.append((a, b, c))
        print(f"{name}: {len(losses)}/{len(cases)} tests demonstrate a regression.", flush=True)


if __name__ == "__main__":
    audit()
