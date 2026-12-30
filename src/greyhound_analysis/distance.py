"""What a move to a longer or shorter race does to a greyhound, with every dog set beside itself.

A plain look at before and after misleads. Dogs are often moved because they have run badly, and a dog that ran badly by bad
luck does better next time wherever it runs. So a race is never set beside the ones before it, but beside the same dog's
**later** ones, which had no part in the choice, and how it had been running counts by itself.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Optional, Sequence

from .races import Race

SAME = 25
"""Distances closer than this many metres count as the same."""
FAR = 100
"""A move of this many metres or more is a big one."""
KINDS = ("Much longer", "Longer", "Shorter", "Much shorter")
FEATURES = (*KINDS, "First time at the distance", "Second race after a move", "Another track", "Last race", "The three before", "Away 40 days or more", "Races 5 to 8", "Races 9 to 16", "Races 17 and on")
OPEN = 7
"""The first so many features are what is asked about. The others are only there so that nothing is blamed on a move that belongs to them."""
LEAST = 5
SURE = 2.69
"""Seven things are looked at, so each has to stand out by more than 1.96 to count as clear."""


@dataclass(frozen=True)
class Run:
    """One dog in one race. ``beaten`` is the share of its rivals it finished in front of, from 0 to 1."""

    dog: str
    date: str
    track: str
    metres: int
    beaten: float
    won: bool = False


def runs_of(races: Iterable[Race]) -> list[Run]:
    """What each dog did in every race: the share of its rivals it finished in front of. Dogs that did not get round are level at the back."""
    out = []
    for r in races:
        place = {x.dog: x.place or 99 for x in r.runners}
        out += [Run(d, r.day, r.track, r.metres, round(sum((p < q) + 0.5 * (p == q) for e, q in place.items() if e != d) / (len(place) - 1), 3), p == 1) for d, p in place.items()]
    return out


def kind(before: int, now: int) -> Optional[str]:
    """What kind of move it is, or None when the distance is the same."""
    step = now - before
    if abs(step) < SAME:
        return None
    return KINDS[(0 if step >= FAR else 1) if step > 0 else (3 if step <= -FAR else 2)]


def careers(runs: Iterable[Run]) -> list[list[Run]]:
    """Each dog's races in their order. A dog runs once a day, and one with few races says nothing about itself."""
    by_dog: dict[str, dict[str, Run]] = defaultdict(dict)
    for r in runs:
        by_dog[r.dog][r.date] = r
    return [[c[d] for d in sorted(c)] for _, c in sorted(by_dog.items()) if len(c) >= LEAST]


def _day(text: str) -> int:
    y, m, d = int(text[:4]), int(text[5:7]), int(text[8:10])
    return 365 * y + y // 4 + (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)[m - 1] + d


def known(c: Sequence[Run], n: int) -> list[float]:
    """What was known of a dog's n-th race before it was run, in the order of ``FEATURES``."""
    now, last = c[n], c[n - 1]
    move, before = kind(last.metres, now.metres), c[max(0, n - 4):n - 1]
    moved = n > 1 and kind(c[n - 2].metres, last.metres) is not None
    return [*(float(move == k) for k in KINDS), float(move is not None and all(abs(x.metres - now.metres) >= SAME for x in c[:n])), float(moved and move is None), float(now.track != last.track),
            last.beaten, sum(x.beaten for x in before) / len(before) if before else last.beaten, float(_day(now.date) - _day(last.date) >= 40), float(4 <= n < 8), float(8 <= n < 16), float(n >= 16)]


def _solve(a: list[list[float]]) -> Optional[list[list[float]]]:
    """The inverse of a square table, or None when it has none."""
    n = len(a)
    m = [list(row) + [float(i == k) for k in range(n)] for i, row in enumerate(a)]
    for c in range(n):
        top = max(range(c, n), key=lambda i: abs(m[i][c]))
        if abs(m[top][c]) < 1e-9:
            return None
        m[c], m[top] = m[top], m[c]
        m[c] = [v / m[c][c] for v in m[c]]
        for i in range(n):
            if i != c and m[i][c]:
                m[i] = [v - m[i][c] * w for v, w in zip(m[i], m[c])]
    return [row[n:] for row in m]


@dataclass(frozen=True)
class Worth:
    """What a feature is worth, in rivals beaten of a hundred, with the range the true figure probably lies in."""

    points: float
    low: float
    high: float
    clear: bool


def beside_itself(dogs: Sequence[Sequence[Run]]) -> dict[str, Worth]:
    """Every feature's worth for the same dog. Empty when there are too few dogs."""
    size = len(FEATURES)
    per_dog, total, count = [], [0.0] * size, 0
    for c in dogs:
        after, points, races, rows = [0.0] * size, 0.0, 0, []
        for n in range(len(c) - 1, 0, -1):
            x = known(c, n)
            if races:
                # A race beside the mean of the later ones. With more of them that mean is surer, and counts for more.
                w = math.sqrt(races / (races + 1))
                rows.append((x, [w * (u - v / races) for u, v in zip(x, after)], w * (c[n].beaten - points / races)))
                total = [u + v for u, v in zip(total, x)]
                count += 1
            after = [u + v for u, v in zip(after, x)]
            points, races = points + c[n].beaten, races + 1
        if rows:
            per_dog.append(rows)
    if len(per_dog) < 50:
        return {}
    use = [k for k in range(size) if k in (7, 8) or total[k] >= 30]
    mean = [t / count for t in total]
    left, right = [[0.0] * len(use) for _ in use], [0.0] * len(use)
    for rows in per_dog:
        for x, d, y in rows:
            z = [x[k] - mean[k] for k in use]
            diff = [d[k] for k in use]
            for i, zi in enumerate(z):
                right[i] += zi * y
                left[i] = [u + zi * v for u, v in zip(left[i], diff)]
    turned = _solve(left)
    if turned is None:
        return {}
    worth = [sum(u * v for u, v in zip(row, right)) for row in turned]
    # The races of one dog belong together, so what counts for the sureness is dogs and not races.
    var = [0.0] * len(use)
    for rows in per_dog:
        pull = [0.0] * len(use)
        for x, d, y in rows:
            miss = y - sum(w * d[k] for w, k in zip(worth, use))
            pull = [p + (x[k] - mean[k]) * miss for p, k in zip(pull, use)]
        var = [v + sum(u * p for u, p in zip(row, pull)) ** 2 for v, row in zip(var, turned)]
    out = {}
    for w, v, k in zip(worth, var, use):
        e = 100 * math.sqrt(v)
        out[FEATURES[k]] = Worth(round(100 * w, 1), round(100 * w - 1.96 * e, 1), round(100 * w + 1.96 * e, 1), abs(100 * w) > SURE * e)
    return out


def _mean(values: Sequence[float]) -> Optional[float]:
    return round(100 * sum(values) / len(values), 1) if values else None


def report(runs: Iterable[Run]) -> dict[str, Any]:
    """Before and after for every kind of move, and what the move is worth to the same dog."""
    dogs = careers(runs)
    worth = beside_itself(dogs)
    rows = []
    for k in KINDS:
        at = [(c, n) for c in dogs for n in range(3, len(c)) if kind(c[n - 1].metres, c[n].metres) == k]
        w = worth.get(k)
        rows.append({"move": k, "times": sum(kind(c[n - 1].metres, c[n].metres) == k for c in dogs for n in range(1, len(c))),
                     "before": _mean([x.beaten for c, n in at for x in c[n - 3:n]]), "first": _mean([c[n].beaten for c, n in at]), "won": _mean([float(c[n].won) for c, n in at]),
                     "stayed": _mean([float(kind(c[n].metres, c[n + 1].metres) is None) for c, n in at if n + 1 < len(c)]), "worth": w.__dict__ if w else None})
    others = [{"what": f, "times": round(sum(known(c, n)[k] for c in dogs for n in range(1, len(c)))), "worth": worth[f].__dict__ if f in worth else None} for k, f in enumerate(FEATURES) if len(KINDS) <= k < OPEN]
    every = [r for c in dogs for r in c]
    return {"dogs": len(dogs), "races": len(every), "from": min((r.date for r in every), default=None), "to": max((r.date for r in every), default=None),
            "moves": rows, "others": others, "level": _mean([r.beaten for r in every])}


def verdict(d: dict[str, Any]) -> list[str]:
    if not any(r["worth"] for r in d["moves"]):
        return ["Too few dogs to set each beside itself. It takes some hundreds."]
    out = []
    for r in d["moves"]:
        w = r["worth"]
        if w and w["clear"]:
            out.append(f"The first race after a move to a {r['move'].lower()} one goes {'better' if w['points'] > 0 else 'worse'} than the same dog's other races, by {abs(w['points'])} rivals of a hundred (probably {w['low']:+} to {w['high']:+}).")
    quiet = [r for r in d["moves"] if r["worth"] and not r["worth"]["clear"]]
    if quiet:
        out.append(f"No clear difference for {' or '.join(r['move'].lower() for r in quiet)}: at most some {math.ceil(max(max(abs(r['worth']['low']), abs(r['worth']['high'])) for r in quiet))} rivals of a hundred either way.")
    new = next((o for o in d["others"] if o["what"] == "First time at the distance"), None)
    if new and new["worth"] and new["worth"]["clear"]:
        w = new["worth"]
        out.append(f"A distance the dog has not run in these races costs it {'nothing more: it adds' if w['points'] > 0 else ''} {abs(w['points'])} on top of that.".replace("  ", " "))
    return out
