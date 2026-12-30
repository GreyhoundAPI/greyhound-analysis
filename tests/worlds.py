"""Made-up greyhounds, tracks and traps. What is true of them is known, so the tests can see whether it is found."""
import math
import random
from datetime import date, timedelta

from greyhound_analysis import Race, Runner
from greyhound_analysis.distance import Run as Move
from greyhound_analysis.times import Run, Trip

TRIPS = {Trip("North", 480): 29.0, Trip("North", 640): 39.6, Trip("South", 480): 29.6, Trip("East", 400): 24.2, Trip("West", 500): 30.4}


def moves(seed=1, dogs=900, effect=None, luck_moves=False, new=0.0):
    """``effect`` is what each kind of move adds to the share beaten. With ``luck_moves`` a dog is moved after bad runs."""
    luck, effect, out = random.Random(seed), effect or {}, []
    for n in range(dogs):
        level, at, last = 0.5 + luck.gauss(0, 0.12), luck.choice((400, 480)), 0.5
        day, seen, track = date(2025, 1, 1) + timedelta(days=luck.randrange(60)), {at}, str(n % 9)
        for k in range(luck.randint(6, 30)):
            step = 0
            if k and luck.random() < ((0.45 if last < 0.3 else 0.04) if luck_moves else 0.15):
                step = luck.choice([s for s in (-150, -80, 80, 150) if 250 <= at + s <= 700])
            at += step
            kind = "Much longer" if step >= 100 else "Longer" if step > 0 else "Much shorter" if step <= -100 else "Shorter" if step else ""
            mean = level + effect.get(kind, 0) + (new if step and all(abs(at - x) >= 25 for x in seen) else 0)
            seen.add(at)
            last = min(1.0, max(0.0, round(5 * (mean + luck.gauss(0, 0.27))) / 5))
            out.append(Move(str(n), day.isoformat(), track, at, last, last == 1))
            day += timedelta(days=luck.choice((5, 7, 7, 9, 14)))
    return out


def timed(seed=1, dogs=700, move=0.12, days=300):
    """The better dogs live at South, which is the slower track, so the plain times there look good."""
    luck, out = random.Random(seed), []
    going = {(t.track, n): luck.gauss(0, 0.006) for t in TRIPS for n in range(days)}
    for n in range(dogs):
        home = luck.choice(list(TRIPS))
        level = luck.gauss(-0.02 if home.track == "South" else 0.0, 0.012)
        day = luck.randrange(60)
        while day < days:
            trip = luck.choice(list(TRIPS)) if luck.random() < move else home
            slow = 0.09 if luck.random() < 0.01 else 0.0
            time = TRIPS[trip] * math.exp(level + going[trip.track, day] + luck.gauss(0, 0.009) + slow)
            out.append(Run(str(n), (date(2025, 1, 1) + timedelta(days=day)).isoformat(), trip, round(time, 2)))
            day += luck.choice((5, 7, 7, 9, 14))
    return out


def raced(seed=1, days=200, races=8, spread=0.8, trap=0.4, graded=True):
    """Six dogs a race. Graded racing puts dogs of a kind together. Trap 1 is the best and trap 6 the worst, by ``trap`` in all."""
    luck, out, dogs = random.Random(seed), [], {}
    pool = []
    for d in range(days):
        while len(pool) < 40 * races // 2:
            name = f"d{len(dogs)}"
            dogs[name] = [luck.gauss(0, spread), d + luck.randrange(60, 260)]
            pool.append(name)
        pool = [p for p in pool if dogs[p][1] > d]
        today = luck.sample(pool, min(len(pool) // 6 * 6, 6 * races))
        if graded:
            today.sort(key=lambda p: dogs[p][0] + luck.gauss(0, 0.5))
        for k in range(len(today) // 6):
            field = today[6 * k:6 * k + 6]
            luck.shuffle(field)
            # The first is drawn by strength, then the second from the rest, and so on.
            left, order = list(range(6)), []
            while left:
                e = [2.718281828 ** (dogs[field[t]][0] + trap * (2.5 - t) / 5) for t in left]
                order.append(luck.choices(left, e)[0])
                left.remove(order[-1])
            runners = tuple(Runner(field[t], t + 1, order.index(t) + 1, round(29.5 - 0.25 * dogs[field[t]][0] + luck.gauss(0, 0.25), 2)) for t in range(6))
            out.append(Race(f"{d}-{k}", f"{date(2025, 1, 1) + timedelta(days=d)}T{12 + k:02}:00", "Northfield", 480, runners))
    return out, {k: v[0] for k, v in dogs.items()}
