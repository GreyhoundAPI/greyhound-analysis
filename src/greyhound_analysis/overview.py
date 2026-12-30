"""The plain figures: what was run where, and one dog's record."""

from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Any, Iterable, Sequence

from .races import Race
from .times import Trip


def tracks(races: Iterable[Race]) -> list[dict[str, Any]]:
    """Every track and distance: races, dogs, and the usual and the best time. The busiest first."""
    trips: dict[Trip, list[Race]] = defaultdict(list)
    for r in races:
        if r.level:
            trips[Trip(r.track, r.metres)].append(r)
    out = []
    for t, v in trips.items():
        first = [x.time for r in v for x in r.runners if x.place == 1 and x.time]
        middle = median(first) if first else None
        # A time far under the usual one was misread.
        best = min((x for x in first if middle and x > 0.94 * middle), default=None)
        out.append({"track": t.track, "metres": t.metres, "races": len(v), "dogs": len({x.dog for r in v for x in r.runners}), "winner_usual": round(middle, 2) if middle else None, "winner_best": best, "last": max(r.day for r in v)})
    return sorted(out, key=lambda d: (-d["races"], d["track"], d["metres"]))


def record(races: Sequence[Race], dog: str) -> dict[str, Any]:
    """One dog's races: how many, how many won, its best time at each track and distance, and its last ten."""
    runs = [(r, x) for r in races for x in r.runners if x.dog == dog]
    best: dict[Trip, float] = {}
    for r, x in runs:
        if x.time and r.level:
            t = Trip(r.track, r.metres)
            best[t] = min(x.time, best.get(t, x.time))
    return {"races": len(runs), "won": sum(x.place == 1 for _, x in runs), "in_first_three": sum((x.place or 99) <= 3 for _, x in runs),
            "best": [{"track": t.track, "metres": t.metres, "time": v} for t, v in sorted(best.items())],
            "last": [{"date": r.day, "track": r.track, "metres": r.metres, "trap": x.trap, "place": x.place, "of": len(r.runners), "time": x.time} for r, x in runs[-10:][::-1]]}
