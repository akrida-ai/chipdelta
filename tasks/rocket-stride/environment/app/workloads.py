"""Actual fixed record layout and a mathematical, independent host oracle.
Each image is a set of four disjoint immutable linked lists. Distinct lines,
so every record's first word really must be fetched by the cold L1.
"""

from random import Random
from struct import pack_into


def chain(rng, n, pattern):
    # Independent extents, no target 64B line reused. Joins do not repeat.
    result = [0]
    while len(result) < n:
        if isinstance(pattern, str):
            if pattern == "scatter":
                result += rng.sample(range(500, 16120), n - len(result))
                break
            raise ValueError(pattern)
        typ = pattern[0]
        if typ == "cycle":
            seq = pattern[1:]
            count = n - 1
        elif typ in ("runs", "jagged"):
            count = rng.randint(*pattern[1])
            seq = [rng.choice(pattern[2])] if typ == "runs" else rng.choice(pattern[2])
        elif typ == "chunks":
            count, seq = pattern[1:]
        else:
            raise ValueError(pattern)
        count = min(n - len(result), count)
        x = (
            1024
            if len(result) == 1 and seq[0] < 0
            else 1
            if len(result) == 1
            else max(result) + rng.randint(18, 36) + max(0, -min(seq)) * count
        )
        chunk = [x]
        for j in range(count - 1):
            chunk.append(chunk[-1] + seq[j % len(seq)])
        result += chunk
    if not (len(result) == len(set(result)) == n and min(result) == 0 and max(result) < 16384):
        raise RuntimeError(f"Invalid bank: {pattern}, {n} records")
    return result


def image(case):
    data = bytearray(4 * 1024 * 1024)
    expected = []
    paths = []
    for h, (ln, pattern) in enumerate(case["banks"]):
        rng = Random(case["seed"] + h * 713)
        rows = chain(rng, ln, pattern)
        sig = h + 1
        for i, r in enumerate(rows):
            a = rng.getrandbits(32)
            b = rng.getrandbits(32)
            v = rng.getrandbits(32)
            link = rows[i + 1] if i + 1 < len(rows) else 0xFFFFFFFF
            pack_into("<4I", data, (h << 20) + 64 * r, link, a, v, b)
            sig = (sig * 33 + (a ^ b)) & ((1 << 64) - 1)
        expected.append(f"{sig:016x}")
        paths.append(rows)
    if len(paths) != 4:
        raise RuntimeError("Expected four banks")
    return data, expected, paths
