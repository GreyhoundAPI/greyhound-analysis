import pytest
from worlds import TRIPS
from worlds import timed as world

from greyhound_analysis import Race, Runner
from greyhound_analysis.times import Run, Scale, Trip, check, runs_of

NORTH, SOUTH = Trip("North", 480), Trip("South", 480)


@pytest.fixture(scope="module")
def scale():
    return Scale(world())


def test_every_trip_is_found(scale):
    for trip, time in TRIPS.items():
        worth, low, high = scale.worth(29.0, NORTH, trip)
        assert worth == pytest.approx(time, abs=0.06) and low <= worth <= high and high - low < 0.25


def test_a_track_with_good_dogs_is_not_a_fast_track(scale):
    # South takes 0.6 seconds more, and yet its usual time is as good as that of North.
    assert scale.middle[SOUTH] < scale.middle[NORTH] + 0.15
    assert scale.worth(29.0, NORTH, SOUTH)[0] > 29.5


def test_there_and_back_is_the_same_time(scale):
    there = scale.worth(29.0, NORTH, SOUTH)[0]
    assert scale.worth(there, SOUTH, NORTH)[0] == pytest.approx(29.0)
    assert scale.worth(29.0, NORTH, NORTH) == pytest.approx((29.0, 29.0, 29.0))


def test_the_ranges_hold_the_truth():
    held = [low <= TRIPS[t] <= high for seed in range(20) for s in [Scale(world(seed, 300))] for t in TRIPS if t != NORTH for _, low, high in [s.worth(29.0, NORTH, t)]]
    assert sum(held) >= 0.88 * len(held)


def test_tracks_no_dog_ties_together():
    runs = world(3, 300)
    far = [Run("x" + r.dog, r.date, Trip("Far " + r.trip.track, r.trip.metres), r.time) for r in runs]
    s = Scale([*runs, *far])
    assert s.worth(29.0, NORTH, Trip("Far North", 480)) is None
    assert s.worth(29.0, Trip("Far North", 480), Trip("Far South", 480))[0] == pytest.approx(s.worth(29.0, NORTH, SOUTH)[0])
    assert all(t.track.startswith("Far") for t in s.beside(Trip("Far North", 480), 500))


def test_odd_times_and_thin_trips_are_left_out():
    runs = world(4, 300)
    odd = [Run("0", "2025-03-01", NORTH, 40.0), Run("0", "2025-03-02", Trip("Seen once", 480), 29.0)]
    s = Scale([*runs, *odd])
    assert Trip("Seen once", 480) not in s.middle and s.left_out == Scale(runs).left_out + 2
    assert Scale([]).middle == {}


def test_it_does_better_than_the_simple_ways():
    c = check(world())
    assert c and c["moved"]["runs"] > 100
    for kind in ("moved", "same"):
        assert c[kind]["scale"] < 0.75 * min(c[kind]["speed"], c[kind]["middle"])
    assert check(world()[:3]) is None


def test_only_level_races_have_times():
    field = (Runner("a", 1, 1, 29.1), Runner("b", 2, 2, None))
    assert runs_of([Race("1", "2026-01-01T19:00", "North", 480, field), Race("2", "2026-01-01T19:15", "North", 480, field, False)]) == [Run("a", "2026-01-01", NORTH, 29.1)]
