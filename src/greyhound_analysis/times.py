"""What a time over one track and distance is worth over another. Plain sums, with no API.

A trip is one track at one distance. Every time is taken to be a product, which makes its logarithm a sum:

    log(time) = the trip + the dog + how fast the track was that day

A dog that ran two trips says how the two compare, whatever its class, because its own part is the same in both. So only
what a dog did beside its own other races counts, and a track where good dogs race is not mistaken for a fast one.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from statistics import median
from typing import Any, Iterable, NamedTuple, Optional

from .races import Race


class Trip(NamedTuple):
    track: str
    metres: int

    def __str__(self) -> str:
        return f"{self.track} {self.metres}"


class Run(NamedTuple):
    """One dog in one race, and its own time in seconds."""

    dog: str
    date: str
    trip: Trip
    time: float


LEAST = 50
"""Runs a trip needs."""
ASTRAY = 0.06
"""A time further than this from the trip's middle one was checked, fell or was misread."""
DAY = 5.0
"""How many runs of doubt a day starts with. A day with few runs stays close to an ordinary one."""


UNSEEN = 0.6
"""How much of a day's own speed may have gone unseen. With this the ranges hold the truth about 95 times in a hundred on made-up racing."""


def runs_of(races: Iterable[Race]) -> list[Run]:
    """Every dog that has a time of its own, but not in hurdles and handicaps."""
    return [Run(x.dog, r.day, Trip(r.track, r.metres), x.time) for r in races if r.level for x in r.runners if x.time]


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """The answer to a small set of equations, by elimination."""
    n = len(b)
    m = [row[:] + [v] for row, v in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(i + 1, n):
            f = m[r][i] / m[i][i]
            if f:
                m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    out = [0.0] * n
    for i in reversed(range(n)):
        out[i] = (m[i][n] - sum(m[i][k] * out[k] for k in range(i + 1, n))) / m[i][i]
    return out


class Scale:
    """The trips of many runs, set beside each other."""

    def __init__(self, runs: Iterable[Run], *, least: int = LEAST, rounds: int = 6) -> None:
        given = [r for r in runs if r.time > 0]
        times: dict[Trip, list[float]] = defaultdict(list)
        for r in given:
            times[r.trip].append(r.time)
        self.middle = {t: median(v) for t, v in times.items() if len(v) >= least}
        """The middle time of each trip, whichever dogs ran there."""
        kept = [r for r in given if r.trip in self.middle and abs(r.time / self.middle[r.trip] - 1) <= ASTRAY]
        self.left_out = len(given) - len(kept)
        self.runs = Counter(r.trip for r in kept)
        self._dogs: dict[str, list[tuple[Trip, tuple[Trip, str], float]]] = defaultdict(list)
        for r in kept:
            self._dogs[r.dog].append((r.trip, (r.trip, r.date), math.log(r.time)))
        self._join()
        self._days: dict[tuple[Trip, str], float] = {}
        self._parts: dict[Trip, float] = {}
        for _ in range(rounds):
            self._fit()
            self._fit_days()
        self._fit()

    def _join(self) -> None:
        """Which trips are tied together by dogs, straight or over others. ``both`` counts the dogs that ran two of them."""
        self.both: Counter[tuple[Trip, Trip]] = Counter()
        lead = {t: t for t in self.middle}

        def top(t: Trip) -> Trip:
            while lead[t] != t:
                t = lead[t]
            return t

        for rows in self._dogs.values():
            seen = sorted({t for t, _, _ in rows})
            for i, a in enumerate(seen):
                for b in seen[i + 1:]:
                    self.both[a, b] += 1
                    lead[top(b)] = top(a)
        self._group = {t: top(t) for t in lead}

    def _fit(self) -> None:
        """The trips, with each dog's own level taken out of its times, so that every dog is only set beside itself."""
        names = sorted(self._group)
        at = {t: i for i, t in enumerate(names)}
        n = len(names)
        a = [[0.0] * n for _ in names]
        b = [0.0] * n
        self._own: list[list[tuple[int, float, tuple[Trip, str]]]] = []
        for rows in self._dogs.values():
            count = Counter(at[t] for t, _, _ in rows)
            if len(count) < 2:
                continue
            left = [(at[t], y - self._days.get(day, 0.0), day) for t, day, y in rows]
            level = sum(y for _, y, _ in left) / len(left)
            for i, y, _ in left:
                b[i] += y - level
            for i, c in count.items():
                a[i][i] += c
                for j, d in count.items():
                    a[i][j] -= c * d / len(rows)
            self._own.append(left)
        # One trip of every group is the one the others are measured from.
        for t, i in at.items():
            if self._group[t] == t:
                a[i] = [float(i == j) for j in range(n)]
                b[i] = 0.0
        self._at, self._a = at, a
        found = _solve(a, b)
        self._parts = {t: found[i] for t, i in at.items()}

    def _levels(self) -> dict[str, float]:
        return {dog: sum(y - self._parts[t] - self._days.get(day, 0.0) for t, day, y in rows) / len(rows) for dog, rows in self._dogs.items()}

    def _fit_days(self) -> None:
        """How fast each track was on each day, as far as its runs can tell. Over all its days a trip's average is nought."""
        levels, sums = self._levels(), defaultdict(list)
        for dog, rows in self._dogs.items():
            # A dog with a single run says nothing about the day.
            if len(rows) > 1:
                for t, day, y in rows:
                    sums[day].append(y - self._parts[t] - levels[dog])
        total: dict[Trip, list[float]] = defaultdict(lambda: [0.0, 0.0])
        self._days = {}
        for day, v in sums.items():
            self._days[day] = sum(v) / (len(v) + DAY)
            total[day[0]][0] += self._days[day] * len(v)
            total[day[0]][1] += len(v)
        self._days = {day: v - total[day[0]][0] / total[day[0]][1] for day, v in self._days.items()}

    def tied(self, a: Trip, b: Trip) -> bool:
        return a in self._group and b in self._group and self._group[a] == self._group[b]

    def worth(self, time: float, a: Trip, b: Trip) -> Optional[tuple[float, float, float]]:
        """What a time over ``a`` is worth over ``b``, and the range the true figure for the average dog probably lies in.
        None when no dogs tie the two together."""
        if not self.tied(a, b):
            return None
        d = self._parts[b] - self._parts[a]
        off = 1.96 * self._doubt(a, b)
        return time * math.exp(d), time * math.exp(d - off), time * math.exp(d + off)

    def _doubt(self, a: Trip, b: Trip) -> float:
        """How far the difference of two trips may be off. Every dog is one witness, however often it ran,
        and the dogs of one day share how fast the track was."""
        if a == b:
            return 0.0
        n = len(self._at)
        want = [0.0] * n
        want[self._at[b]] += 1.0
        want[self._at[a]] -= 1.0
        # Turned round: what each run's surprise would move the difference by.
        pull = _solve([[self._a[j][i] for j in range(n)] for i in range(n)], want)
        for t, i in self._at.items():
            if self._group[t] == t:
                pull[i] = 0.0
        parts = [self._parts[t] for t in sorted(self._at)]
        by_dog = 0.0
        by_day: dict[tuple[Trip, str], float] = defaultdict(float)
        for left in self._own:
            over = [(pull[i], y - parts[i], day) for i, y, day in left]
            mean, level = sum(p for p, _, _ in over) / len(over), sum(v for _, v, _ in over) / len(over)
            by_dog += sum((p - mean) * (v - level) for p, v, _ in over) ** 2
            for p, v, day in over:
                by_day[day] += (p - mean) * (v - level + UNSEEN * self._days.get(day, 0.0))
        return math.sqrt(by_dog + sum(v * v for v in by_day.values()))

    def level(self, runs: Iterable[Run]) -> Optional[float]:
        """A dog's own part, from some of its runs."""
        v = [math.log(r.time) - self._parts[r.trip] - self._days.get((r.trip, r.date), 0.0) for r in runs if r.trip in self._parts]
        return sum(v) / len(v) if v else None

    def time(self, level: float, trip: Trip) -> float:
        """The time a dog of that level is worth over a trip."""
        return math.exp(level + self._parts[trip])

    def beside(self, a: Trip, reach: int) -> list[Trip]:
        """The trips tied to one, of about its length, the fastest for a metre first."""
        found = [t for t in self._group if self.tied(a, t) and abs(t.metres - a.metres) <= reach]
        return sorted(found, key=lambda t: self._parts[t] - math.log(t.metres))


def check(runs: Iterable[Run], *, share: float = 0.2, least: int = 3) -> Optional[dict[str, Any]]:
    """Builds the scale on the earlier days, then looks at dogs that ran a trip for the first time in the later ones.

    How many seconds off is the time it said? Beside it stand two simple ways: the dog's own metres a second, and the
    middle time of that trip. ``moved`` holds the runs at another track, ``same`` those at a new distance only."""
    runs = sorted(runs, key=lambda r: r.date)
    days = sorted({r.date for r in runs})
    if len(days) < 10:
        return None
    cut = days[int(len(days) * (1 - share))]
    scale = Scale(r for r in runs if r.date < cut)
    before: dict[str, list[Run]] = defaultdict(list)
    firsts: dict[tuple[str, Trip], Run] = {}
    for r in runs:
        if r.trip not in scale.middle or abs(r.time / scale.middle[r.trip] - 1) > ASTRAY:
            continue
        if r.date < cut:
            before[r.dog].append(r)
        else:
            firsts.setdefault((r.dog, r.trip), r)
    off: dict[str, list[tuple[float, float, float]]] = {"moved": [], "same": []}
    for r in firsts.values():
        known = before.get(r.dog, [])
        if len(known) < least or any(k.trip == r.trip for k in known) or not all(scale.tied(k.trip, r.trip) for k in known):
            continue
        level = scale.level(known)
        assert level is not None
        speed = sum(k.trip.metres / k.time for k in known) / len(known)
        kind = "same" if any(k.trip.track == r.trip.track for k in known) else "moved"
        off[kind].append((abs(scale.time(level, r.trip) - r.time), abs(r.trip.metres / speed - r.time), abs(scale.middle[r.trip] - r.time)))
    return {"from": cut, **{kind: {"runs": len(v), **{name: round(sum(x[i] for x in v) / len(v), 3) if v else None for i, name in enumerate(("scale", "speed", "middle"))}} for kind, v in off.items()}}
