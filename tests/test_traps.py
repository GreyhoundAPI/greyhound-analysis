import random

from greyhound_analysis import Race, Runner
from greyhound_analysis.traps import report, table


def races(good=0.0, n=3000, seed=1, track="North", size=6, late=None):
    """Trap 1 wins that much more often than an even draw. With ``late``, that much in the second half."""
    luck, out = random.Random(seed), []
    for k in range(n):
        more = good if late is None or k < n // 2 else late
        first = 1 if luck.random() < 1 / size + more else luck.randint(2, size)
        rest = [t for t in range(1, size + 1) if t != first]
        luck.shuffle(rest)
        place = {t: p for p, t in enumerate([first, *rest], 1)}
        out.append(Race(f"{track}{k}", f"2026-{1 + k * 12 // n:02}-01T12:00", track, 480, tuple(Runner(f"{k}-{t}", t, place[t]) for t in range(1, size + 1))))
    return out


def test_a_good_trap_is_found():
    d = report(races(0.05))["trips"][0]
    one = d["traps"][0]
    assert one["trap"] == 1 and one["clear"] and one["low"] < 5 < one["high"] and one["due"] == 16.7


def test_an_even_draw_shows_nothing():
    # Not in more than one list of twenty, give or take.
    false = sum(any(r["clear"] for r in report(races(0.0, n=600, seed=seed))["trips"][0]["traps"]) for seed in range(150))
    assert false <= 13


def test_what_does_not_last_is_not_clear():
    one = report(races(0.12, late=-0.02))["trips"][0]["traps"][0]
    assert one["z"] > 4 and one["first_half"] > 0 > one["second_half"] and not one["clear"]


def test_small_fields_are_due_more():
    rows = table([*races(n=100), *races(n=100, size=5, seed=2)])
    assert rows[0]["due"] == 18.3 and rows[5]["due"] == 16.7 and rows[5]["runs"] == 100


def test_dead_heats_unknown_traps_and_thin_trips():
    both = Race("1", "2026-01-01T12:00", "North", 480, (Runner("a", 1, 1), Runner("b", 2, 1), Runner("c", 3, 3), Runner("d", 4, None)))
    rows = table([both, both._replace(runners=(Runner("a", 0, 1), *both.runners[1:]))])
    assert [r["won"] for r in rows] == [50, 50, 0, 0]
    d = report([*races(n=299), *races(n=300, track="South"), *(r._replace(level=False) for r in races(n=500, track="Over hurdles"))])
    assert [t["track"] for t in d["trips"]] == ["South"] and d["too_few"] == 1 and d["looked_at"] == 6
    assert report(races(n=300, track="South"), "south", 480)["trips"] and not report(races(n=300), "South")["trips"]
