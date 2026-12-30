import pytest
from worlds import raced as world

from greyhound_analysis import Race, Runner
from greyhound_analysis.ratings import Ratings, Settings, judge, learn, walk


@pytest.fixture(scope="module")
def tested():
    races, true = world(1)
    cut = races[int(0.6 * len(races))].when[:10]
    settings = learn([r for r in races if r.when < cut])
    return races, true, settings, judge(races, settings, cut)


def race(*places, dogs="abcdef"):
    return Race("r", "2026-01-01T12:00", "Northfield", 480, tuple(Runner(d, n, p) for n, (d, p) in enumerate(zip(dogs, places), 1)))


def test_beating_dogs_moves_a_rating_and_nothing_is_made_or_lost():
    r = Ratings()
    r.add(race(1, 2, 3, 4, 5, 6))
    v = [r.value[d] for d in "abcdef"]
    assert v == sorted(v, reverse=True) and sum(v) == pytest.approx(0)


def test_beating_good_dogs_is_worth_more():
    good, poor = Ratings(), Ratings()
    for r, v in ((good, 1.0), (poor, -1.0)):
        r.value.update(dict.fromkeys("bcdef", v), a=0.0)
        r.add(race(1, 2, 3, 4, 5, 6))
    assert good.value["a"] > poor.value["a"] > 0


def test_a_new_dog_begins_where_the_company_stands():
    r = Ratings()
    r.value.update(dict.fromkeys("bcdef", 0.8))
    assert r.before(race(1, 2, 3, 4, 5, 6))[0] == pytest.approx(0.8)


def test_dogs_that_fell_are_behind_and_level():
    r = Ratings()
    r.add(race(1, 2, 3, 4, None, None))
    assert r.value["d"] > r.value["e"] == pytest.approx(r.value["f"], abs=0.01)


def test_the_traps_are_found(tested):
    races, _, settings, _ = tested
    t = walk(races, settings).traps
    assert t["Northfield", 480, 1] > 0.08 and t["Northfield", 480, 6] < -0.05


def test_the_good_dogs_come_first(tested):
    races, true, settings, _ = tested
    r = walk(races, settings)
    best = r.table("2025-07-01", 10, 10)
    assert len(best) == 10 and sum(true[d] for d, _, _ in best) / 10 > 0.6
    assert all(r.last[d] >= "2025-07-01" and n >= 10 for d, _, n in best) and best[0][1] == r.points(best[0][0]) > 1600


def test_it_does_better_than_the_simple_ways(tested):
    t = tested[3]
    assert t["ways"][0]["right"] > 57
    for way in [*t["ways"][1:], t["times"][1]]:
        assert way["ahead"][0] > 0, way
    assert t["top won"] > t["hat"] + 3
    assert all(abs(c["said"] - c["came"]) < 8 for c in t["chances"] if c["pairs"] > 500)


def test_with_equal_dogs_nothing_is_found():
    races, _ = world(2, spread=0.0, trap=0.0)
    t = judge(races, Settings(), "2025-04-01")
    assert abs(t["ways"][0]["right"] - 50) < 2.5


def test_chances_add_up():
    r = Ratings()
    r.value["a"] = 1.0
    c = r.chances(race(1, 2, 3, 4, 5, 6))
    assert sum(c) == pytest.approx(1) and len(c) == 6
