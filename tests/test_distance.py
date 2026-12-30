import pytest
from worlds import moves as world

from greyhound_analysis import Race, Runner
from greyhound_analysis.distance import FEATURES, Run, kind, known, report, runs_of, verdict


def worth(d):
    return {r["move"]: r["worth"] for r in d["moves"]}


def test_kinds():
    assert [kind(480, m) for m in (480, 460, 500, 505, 575, 580, 455, 390, 380, 240)] == [None, None, None, "Longer", "Longer", "Much longer", "Shorter", "Shorter", "Much shorter", "Much shorter"]


def test_what_is_known_before_a_race():
    c = [Run("a", "2026-01-01", "1", 480, 0.2), Run("a", "2026-01-08", "1", 480, 0.4), Run("a", "2026-01-15", "2", 640, 1.0, True), Run("a", "2026-03-20", "2", 640, 0.6), Run("a", "2026-03-27", "2", 480, 0.0)]
    second, move, after, back = (dict(zip(FEATURES, known(c, n))) for n in (1, 2, 3, 4))
    assert second["Last race"] == 0.2 and not any(second[k] for k in FEATURES[:7])
    assert move["Much longer"] and move["First time at the distance"] and move["Another track"] and move["The three before"] == pytest.approx(0.2)
    assert after["Second race after a move"] and after["Away 40 days or more"] and not after["Another track"]
    assert back["Much shorter"] and not back["First time at the distance"]


def test_a_move_that_does_nothing_is_found_to_do_nothing():
    for seed in (1, 2, 3):
        d = report(world(seed, luck_moves=True))
        # Before and after look like a success, since the dogs were moved after bad runs.
        assert all(r["first"] - r["before"] > 4 for r in d["moves"])
        assert all(w["low"] - 2 < 0 < w["high"] + 2 for w in worth(d).values())
        assert not any(w["clear"] for w in worth(d).values())


def test_what_was_put_in_is_found():
    put = {"Much longer": -0.10, "Longer": 0.0, "Shorter": 0.05, "Much shorter": 0.10}
    w = worth(report(world(4, dogs=2500, effect=put, luck_moves=True)))
    for k, v in put.items():
        assert w[k]["points"] == pytest.approx(100 * v, abs=3)
    assert w["Much longer"]["clear"] and w["Much shorter"]["clear"] and not w["Longer"]["clear"]


def test_a_new_distance_is_told_apart_from_the_move():
    d = report(world(5, dogs=2500, new=-0.1))
    new = next(o for o in d["others"] if o["what"] == "First time at the distance")
    assert new["worth"]["points"] == pytest.approx(-10, abs=3) and new["worth"]["clear"]
    assert not any(w["clear"] for w in worth(d).values())
    assert any("not run in these races costs it" in s for s in verdict(d))


def test_too_few_and_any_order():
    assert report([])["races"] == 0
    d = report(world(dogs=20))
    assert "Too few" in verdict(d)[0] and d["moves"][0]["worth"] is None
    runs = world(dogs=200)
    assert report(runs[::-1]) == report(runs)


def test_the_share_of_rivals_beaten():
    field = tuple(Runner(d, n, p) for n, (d, p) in enumerate((("a", 1), ("b", 2), ("c", 3), ("d", None), ("e", None)), 1))
    runs = {r.dog: r for r in runs_of([Race("1", "2026-01-01T23:30", "North", 480, field, False, "2026-01-02")])}
    assert {d: r.beaten for d, r in runs.items()} == {"a": 1, "b": 0.75, "c": 0.5, "d": 0.125, "e": 0.125} and runs["a"].won and runs["a"].date == "2026-01-02"
