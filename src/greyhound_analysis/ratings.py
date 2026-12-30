"""The ratings, how their steps are chosen, and the test on later races. Plain sums, with no API.

Greyhounds race for two or three years, and new ones turn up at every meeting. So two things matter more here than in other
sports: where a new dog begins, and how fast its rating settles. Races are graded, which means that a dog meets its equals. A
new one therefore begins at the average of the dogs it is put in with, and not at the average of all.

Ratings are kept in log-odds. A trap has a part of its own at every track and distance, learned along the way.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict, deque
from itertools import combinations
from typing import Any, Callable, NamedTuple, Optional

from .races import Race, Runner

POINTS = 400 / math.log(10)
"""One unit of log-odds in the points people know from chess: 100 points more is in front 64 times in a hundred."""


class Settings(NamedTuple):
    first: float = 0.9
    """How far the first races move a dog."""
    last: float = 0.25
    """How far a race moves a dog that has run often."""
    settle: float = 4.0
    """After so many races the step is half way from the one to the other."""
    trap: float = 0.01
    """How far one race moves what a trap is worth."""


def front(a: Runner, b: Runner) -> float:
    """1 when a finished in front of b, 0 when behind, a half when level."""
    x, y = a.place or 99, b.place or 99
    return 1.0 if x < y else 0.0 if x > y else 0.5


def _odds(x: float) -> float:
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, x))))


class Ratings:
    def __init__(self, settings: Settings = Settings()) -> None:
        self.settings = settings
        self.value: dict[str, float] = {}
        self.runs: dict[str, int] = defaultdict(int)
        self.traps: dict[tuple[str, int, int], float] = defaultdict(float)
        self.last: dict[str, str] = {}
        """The day each dog last ran."""

    def before(self, race: Race) -> list[float]:
        """What each runner takes into the race. A dog nobody has seen begins where the company stands."""
        known = [self.value[r.dog] for r in race.runners if r.dog in self.value]
        company = sum(known) / len(known) if known else 0.0
        return [self.value.get(r.dog, company) for r in race.runners]

    def allowed(self, race: Race) -> list[float]:
        """The same with the traps in it, which is what the race is run with."""
        return [v + self.traps.get((race.track, race.metres, r.trap), 0.0) for v, r in zip(self.before(race), race.runners)]

    def chances(self, race: Race) -> list[float]:
        """The chance of each runner to win. They add up to 1."""
        e = [math.exp(v) for v in self.allowed(race)]
        return [x / sum(e) for x in e]

    def add(self, race: Race) -> None:
        """Moves every runner by how much more or less often it finished in front than was to be expected."""
        old, went = self.before(race), self.allowed(race)
        n = len(race.runners)
        moved = [0.0] * n
        for i, j in combinations(range(n), 2):
            surprise = front(race.runners[i], race.runners[j]) - _odds(went[i] - went[j])
            moved[i] += surprise
            moved[j] -= surprise
        s = self.settings
        for r, v, m in zip(race.runners, old, moved):
            m /= n - 1
            self.value[r.dog] = v + (s.last + (s.first - s.last) * s.settle / (s.settle + self.runs[r.dog])) * m
            self.runs[r.dog] += 1
            self.last[r.dog] = race.when[:10]
            self.traps[race.track, race.metres, r.trap] += s.trap * m

    def points(self, dog: str) -> Optional[int]:
        """The rating as a round number, 1500 for the average of the dogs held."""
        return round(1500 + POINTS * (self.value[dog] - self._middle())) if dog in self.value else None

    def _middle(self) -> float:
        return sum(self.value.values()) / max(1, len(self.value))

    def table(self, since: str, least: int, top: int) -> list[tuple[str, int, int]]:
        """The highest rated dogs that ran since a day, with their points and races."""
        middle = self._middle()
        found = sorted((d for d, day in self.last.items() if day >= since and self.runs[d] >= least), key=lambda d: (-self.value[d], d))
        return [(d, round(1500 + POINTS * (self.value[d] - middle)), self.runs[d]) for d in found[:top]]


def walk(races: list[Race], settings: Settings) -> Ratings:
    """The ratings after all these races."""
    r = Ratings(settings)
    for race in races:
        r.add(race)
    return r


def _loss(races: list[Race], settings: Settings, skip: int) -> float:
    """How bad the chances of all pairs were, after the first races, which only serve to know the dogs."""
    r, total, pairs = Ratings(settings), 0.0, 0
    for k, race in enumerate(races):
        if k >= skip:
            went = r.allowed(race)
            for i, j in combinations(range(len(went)), 2):
                f = front(race.runners[i], race.runners[j])
                if f != 0.5:
                    total -= math.log(max(1e-9, _odds((went[i] - went[j]) * (1 if f else -1))))
                    pairs += 1
        r.add(race)
    return total / max(1, pairs)


CHOICES: dict[str, tuple[float, ...]] = {"last": (0.05, 0.1, 0.17, 0.25, 0.35, 0.5, 0.75), "first": (0.2, 0.4, 0.6, 0.9, 1.3, 1.9), "settle": (1.0, 2.0, 4.0, 8.0, 16.0), "trap": (0.0, 0.003, 0.01, 0.03)}
LEARN = 8000
"""The latest so many races are enough to choose the steps. More say no more and take longer."""


def learn(races: list[Race], tell: Callable[[int], None] = lambda n: None) -> Settings:
    """The steps that gave the best chances. One at a time, until none can be bettered by its neighbour."""
    races = races[-LEARN:]
    best, skip, tried = Settings(), len(races) // 3, {}

    def loss(s: Settings) -> float:
        if s not in tried:
            tried[s] = _loss(races, s, skip)
            tell(len(tried))
        return tried[s]

    while True:
        was = best
        for name, options in CHOICES.items():
            while True:
                at = options.index(getattr(best, name))
                near = [best._replace(**{name: options[k]}) for k in (at - 1, at + 1) if 0 <= k < len(options)]
                better = min(near, key=loss)
                if loss(better) >= loss(best):
                    break
                best = better
        if best == was:
            return best


WAYS = ("ratings", "last race", "last five", "all races")
SEEN = 3
"""A pair counts when both dogs had run so often before, so that every way can answer."""


def judge(races: list[Race], settings: Settings, start: str, draws: int = 200) -> dict[str, Any]:
    """Races from a day on that had no part in the choice of steps. The higher of two dogs that met: how often was it in front?

    Every day is one witness for the ranges, since dogs of one meeting share its luck."""
    r = Ratings(settings)
    beaten: dict[str, list[float]] = defaultdict(list)
    times: dict[tuple[str, str, int], deque[float]] = defaultdict(lambda: deque(maxlen=3))
    by_day: dict[str, list[list[float]]] = defaultdict(lambda: [[0.0, 0.0] for _ in range(len(WAYS) + 2)])
    bins = [[0.0, 0.0, 0.0] for _ in range(5)]
    won, hat, held = 0.0, 0.0, 0
    for race in races:
        run = race.runners
        if race.when >= start:
            went, day = r.allowed(race), by_day[race.when[:10]]
            says = [(went[k], *((beaten[x.dog][-1], sum(beaten[x.dog][-5:]) / len(beaten[x.dog][-5:]), sum(beaten[x.dog]) / len(beaten[x.dog])) if beaten[x.dog] else (0.0,) * 3)) for k, x in enumerate(run)]
            best = [min(t) if (t := times.get((x.dog, race.track, race.metres))) else None for x in run]
            for i, j in combinations(range(len(run)), 2):
                f = front(run[i], run[j])
                if f == 0.5 or min(len(beaten[run[i].dog]), len(beaten[run[j].dog])) < SEEN:
                    continue
                for w in range(len(WAYS)):
                    a, b = says[i][w], says[j][w]
                    day[w][0] += 0.5 if a == b else float((a > b) == (f == 1))
                    day[w][1] += 1
                p = _odds(went[i] - went[j])
                p, f = (p, f) if p >= 0.5 else (1 - p, 1 - f)
                cell = bins[min(4, int((p - 0.5) * 10))]
                cell[0] += p
                cell[1] += f
                cell[2] += 1
                fast, other = best[i], best[j]
                if fast is not None and other is not None:
                    f = front(run[i], run[j])
                    day[-2][0] += 0.5 if fast == other else float((fast < other) == (f == 1))
                    day[-2][1] += 1
                    day[-1][0] += float((went[i] > went[j]) == (f == 1))
                    day[-1][1] += 1
            if all(len(beaten[x.dog]) >= SEEN for x in run) and [x.place for x in run].count(1) == 1:
                held += 1
                won += run[max(range(len(run)), key=lambda k: went[k])].place == 1
                hat += 1 / len(run)
        for k, x in enumerate(run):
            beaten[x.dog].append(sum(front(x, y) for m, y in enumerate(run) if m != k) / (len(run) - 1))
            if x.time:
                times[x.dog, race.track, race.metres].append(x.time)
        r.add(race)
    days = list(by_day.values())

    def share(some: list[list[list[float]]], w: int) -> Optional[float]:
        n = sum(d[w][1] for d in some)
        return sum(d[w][0] for d in some) / n if n else None

    luck = random.Random(1)
    drawn = [[luck.choice(days) for _ in days] for _ in range(draws)] if days else []

    def row(name: str, w: int, beside: int) -> dict[str, Any]:
        """One way, and how far the ratings are ahead of it on the same pairs."""
        mine = share(days, w)
        ahead = sorted(a - b for some in drawn if (a := share(some, beside)) is not None and (b := share(some, w)) is not None)
        edge = [round(100 * ahead[int(q * (len(ahead) - 1))], 1) for q in (0.025, 0.975)] if ahead and w != beside else None
        return {"way": name, "right": None if mine is None else round(100 * mine, 1), "pairs": int(sum(d[w][1] for d in days)), "ahead": edge}

    return {"from": start, "days": len(days), "ways": [row(name, w, 0) for w, name in enumerate(WAYS)], "times": [row("ratings", len(WAYS) + 1, len(WAYS) + 1), row("best of three times", len(WAYS), len(WAYS) + 1)],
            "races": held, "top won": round(100 * won / held, 1) if held else None, "hat": round(100 * hat / held, 1) if held else None,
            "chances": [{"said": round(100 * c[0] / c[2]), "came": round(100 * c[1] / c[2], 1), "pairs": int(c[2])} for c in bins if c[2] >= 50]}
