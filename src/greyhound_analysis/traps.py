"""What each trap is worth at a track over a distance, beside an even draw.

A race of six gives each dog one win in six, and one of five one in five. So every race adds its own share to what a trap was
due, and a trap is set beside that and not beside a flat sixth.
"""

from __future__ import annotations

import math
from collections import defaultdict
from statistics import NormalDist
from typing import Any, Iterable, Optional

from .races import Race
from .times import Trip

LEAST = 300
"""Races a track and distance needs before anything is said about its traps."""


def table(races: Iterable[Race]) -> list[dict[str, Any]]:
    """Each trap of these races: how often it won, how often it was due to, and the range the true figure probably lies in."""
    won: dict[int, float] = defaultdict(float)
    due: dict[int, float] = defaultdict(float)
    doubt: dict[int, float] = defaultdict(float)
    runs: dict[int, int] = defaultdict(int)
    for r in races:
        first = [x.trap for x in r.runners if x.place == 1]
        n = len(r.runners)
        if not first or any(not x.trap for x in r.runners):
            continue
        for x in r.runners:
            runs[x.trap] += 1
            due[x.trap] += 1 / n
            doubt[x.trap] += (1 - 1 / n) / n
        for t in first:
            won[t] += 1 / len(first)
    out = []
    for t in sorted(runs):
        gap, off = won[t] - due[t], math.sqrt(doubt[t])
        out.append({"trap": t, "runs": runs[t], "won": round(100 * won[t] / runs[t], 1), "due": round(100 * due[t] / runs[t], 1), "more": round(100 * gap / runs[t], 1),
                    "low": round(100 * (gap - 1.96 * off) / runs[t], 1), "high": round(100 * (gap + 1.96 * off) / runs[t], 1), "z": round(gap / off, 2) if off else 0.0})
    return out


def report(races: Iterable[Race], track: Optional[str] = None, metres: Optional[int] = None) -> dict[str, Any]:
    """Every track and distance with enough races, those whose traps differ most first.

    ``clear`` stands only where the gap is more than luck gives anywhere in the whole list, and points the same way in the
    earlier and the later half of the races."""
    trips: dict[Trip, list[Race]] = defaultdict(list)
    for r in races:
        if r.level and (track is None or r.track.casefold() == track.casefold()) and (metres is None or r.metres == metres):
            trips[Trip(r.track, r.metres)].append(r)
    kept = {t: sorted(v, key=lambda r: r.when) for t, v in trips.items() if len(v) >= LEAST}
    tables = {t: table(v) for t, v in kept.items()}
    looked = sum(len(v) for v in tables.values())
    sure = NormalDist().inv_cdf(1 - 0.025 / max(1, looked))
    out: list[dict[str, Any]] = []
    for t, rows in tables.items():
        half = len(kept[t]) // 2
        early, late = ({r["trap"]: r["more"] for r in table(part)} for part in (kept[t][:half], kept[t][half:]))
        for x in rows:
            a, b = early.get(x["trap"], 0.0), late.get(x["trap"], 0.0)
            x.update(first_half=a, second_half=b, clear=abs(x["z"]) > sure and a * b > 0)
        out.append({"track": t.track, "metres": t.metres, "races": len(kept[t]), "traps": rows, "apart": max(abs(x["z"]) for x in rows) if rows else 0.0})
    out.sort(key=lambda d: (-d["apart"], d["track"], d["metres"]))
    return {"trips": out, "looked_at": looked, "too_few": len(trips) - len(kept)}
