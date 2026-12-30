"""The greyhound-analysis command: ``read`` fetches races once, and everything else works on the file."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from datetime import date, timedelta
from typing import Any, Callable, Optional, Sequence

from . import distance, overview, ratings, store, times, traps
from ._version import __version__
from .api import BASE_URL, Api, ApiError
from .races import Race
from .store import Held

SITE = "https://greyhoundapi.com"
Answer = dict[str, Any]


class Stop(Exception):
    """Ends the run with a message for the person."""


def parser() -> argparse.ArgumentParser:
    both = argparse.ArgumentParser(add_help=False)
    both.add_argument("--region", default="GB", type=str.upper, choices=("GB", "AU", "IE"), help="GB, AU or IE. GB when left out")
    both.add_argument("--file", default="", help="where the races are kept. greyhounds-GB.jsonl in this folder when left out")
    both.add_argument("--json", action="store_true", help="the answer as JSON")
    p = argparse.ArgumentParser(prog="greyhound-analysis", description="Greyhound racing analysis. Read the races once, then ask as often as you like.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="what", required=True, metavar="command")

    def add(name: str, text: str) -> argparse.ArgumentParser:
        return sub.add_parser(name, parents=[both], help=text, description=text)

    c = add("read", "read races into the file, or bring it up to date. The only command that calls the API")
    c.add_argument("--from", dest="first", metavar="DATE", help="the first day. A year back when left out")
    c.add_argument("--to", dest="last", metavar="DATE", help="the last day. Yesterday when left out")
    c = add("tracks", "every track and distance: races, dogs, and the usual and best winning time")
    c.add_argument("track", nargs="?", help="only this track")
    c = add("dog", "one dog: its rating, record, best times and last races")
    c.add_argument("name")
    c = add("ratings", "the highest rated dogs, by which dogs they beat")
    c.add_argument("--track", help="list only dogs that last ran there. The ratings still come from all races")
    c.add_argument("--top", type=int, default=20, help="how many dogs. 20 when left out")
    c.add_argument("--test", action="store_true", help="judge the ratings on the last quarter of the days")
    c = add("times", "what a time at one track is worth at the others")
    c.add_argument("time", nargs="?", type=float, help="a time in seconds, such as 28.90. The usual one there when left out")
    c.add_argument("at", nargs="?", metavar="track and distance", help='where it was run, such as "Monmore 480". The busiest one when left out')
    c.add_argument("to", nargs="?", metavar="another", help='only what it is worth there, such as "Nottingham 500"')
    c.add_argument("--reach", type=int, default=60, help="list races up to so many metres longer or shorter. 60 when left out")
    c.add_argument("--test", action="store_true", help="test it on the last fifth of the days")
    c = add("traps", "what each trap is worth, beside an even draw")
    c.add_argument("where", nargs="?", metavar="track", help='a track, or a track and distance such as "Romford 400". The most uneven ones when left out')
    c.add_argument("--top", type=int, default=5, help="how many tracks and distances. 5 when left out")
    c = add("distance", "what a move to a longer or shorter race does to the same dog")
    c.add_argument("--track", help="only races at this track")
    return p


def _tell(text: str) -> None:
    if sys.stderr.isatty():
        print(f"\r  {text}   ", end="", file=sys.stderr, flush=True)


def _day(text: Optional[str]) -> Optional[date]:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        raise Stop("--from and --to are days, such as 2026-01-31.") from None


def _read(a: argparse.Namespace) -> Answer:
    first, last = _day(a.first), _day(a.last) or date.today() - timedelta(days=1)
    if first and first > last:
        raise Stop("--from is after --to.")
    key = os.environ.get("GREYHOUNDAPI_KEY", "").strip()
    if not key and sys.stdin.isatty() and not a.json:
        key = getpass.getpass(f"GreyhoundAPI key ({SITE}/account): ").strip()
    if not key:
        raise Stop(f"No key. Set GREYHOUNDAPI_KEY. Get one at {SITE}/account")
    api = Api(key, base_url=os.environ.get("GREYHOUNDAPI_BASE_URL", BASE_URL))
    held = store.read(api, a.file, a.region, first, last, _tell)
    return {"file": a.file, "races": len(held.races), "dogs": len({x.dog for r in held.races for x in r.runners}), "from": held.begin.isoformat(), "to": (held.next - timedelta(days=1)).isoformat(), "calls": api.calls}


def _show_read(d: Answer) -> None:
    print(f"{d['races']:,} races of {d['dogs']:,} greyhounds, {d['from']} to {d['to']}, in {d['file']}. It took {d['calls']:,} calls.")


def _track(races: Sequence[Race], name: str) -> str:
    """The track as the API writes it."""
    there = {r.track.casefold(): r.track for r in races}
    if name.strip().casefold() not in there:
        raise Stop(f"No races at {name}. Tracks: {', '.join(sorted(there.values()))}.")
    return there[name.strip().casefold()]


def _where(races: Sequence[Race], text: str) -> tuple[str, Optional[int]]:
    """"romford 400" as a track and its metres, and "romford" as a track alone."""
    name, _, metres = text.strip().rpartition(" ")
    if name and metres.lower().rstrip("m").isdigit():
        track, m = _track(races, name), int(metres.lower().rstrip("m"))
        there = sorted({r.metres for r in races if r.track == track})
        if m not in there:
            raise Stop(f"No races over {m} metres at {track}. There are: {', '.join(map(str, there))}.")
        return track, m
    return _track(races, text), None


def _tracks(a: argparse.Namespace, held: Held) -> Answer:
    track = _track(held.races, a.track) if a.track else None
    return {"tracks": [t for t in overview.tracks(held.races) if track in (None, t["track"])]}


def _show_tracks(d: Answer) -> None:
    print(f"  {'':<28} {'Races':>7} {'Dogs':>7} {'Usually won in':>15} {'Best':>7}   Last held")
    for t in d["tracks"]:
        usual, best = (f"{x:.2f}" if x else "." for x in (t["winner_usual"], t["winner_best"]))
        print(f"  {t['track'] + ' ' + str(t['metres']):<28} {t['races']:>7,} {t['dogs']:>7,} {usual:>15} {best:>7}   {t['last']}")


def _rated(races: Sequence[Race]) -> tuple[list[Race], list[str]]:
    """The races that count for ratings: on the flat, from level traps, with one winner."""
    kept = [r for r in races if r.level and sum(x.place == 1 for x in r.runners) == 1]
    days = sorted({r.when[:10] for r in kept})
    if len(kept) < 200 or len(days) < 20:
        raise Stop(f"Only {len(kept)} races on {len(days)} days. Ratings take 200 races on 20 days. Read more with --from.")
    return kept, days


def _steps(races: list[Race]) -> ratings.Settings:
    return ratings.learn(races, lambda n: _tell(f"choosing the steps, {n} tried"))


def _ratings(a: argparse.Namespace, held: Held) -> Answer:
    races, days = _rated(held.races)
    track = _track(races, a.track) if a.track else None
    cut = days[int(0.75 * len(days))]
    steps = _steps([r for r in races if r.when[:10] < cut] if a.test else races)
    found = ratings.walk(races, steps)
    where = {x.dog: r.track for r in races for x in r.runners}
    since = (date.fromisoformat(days[-1]) - timedelta(days=30)).isoformat()
    table = found.table(since, 5, len(found.value) if track else a.top)
    return {"races": len(races), "dogs": len(found.value), "from": days[0], "to": days[-1], "steps": {k: round(v * ratings.POINTS) if k in ("first", "last") else v for k, v in steps._asdict().items()},
            "table": [{"name": held.names.get(i, i), "id": i, "rating": points, "races": n, "last_track": where[i]} for i, points, n in table if track in (None, where[i])][:a.top],
            "test": ratings.judge(races, steps, cut) if a.test else None}


def _show_ratings(d: Answer) -> None:
    print(f"{d['races']:,} races, {d['dogs']:,} greyhounds, {d['from']} to {d['to']}\n")
    for n, g in enumerate(d["table"], 1):
        print(f"  {n:>3}  {g['name']:<28} {g['rating']:>5}   {g['races']:>3} races   {g['last_track']}")
    if not d["table"]:
        print("  No dog with five races ran there in the last 30 days.")
    print("\n1500 is the average dog. 100 points more is in front 64 times in a hundred, and 200 points 76 times.")
    t = d["test"]
    if not t:
        return
    print(f"\nTested on {t['days']} days from {t['from']}, which had no part in choosing the steps. Of two dogs that met, how often was the higher one in front?\n")
    for title, rows in (("All pairs", t["ways"]), ("Pairs that had both run there before, over that distance", t["times"])):
        print(f"  {title}, {rows[0]['pairs']:,}")
        for r in rows:
            right = "." if r["right"] is None else f"{r['right']:.1f}%"
            print(f"    {r['way']:<22} {right:>6}" + (f"   the ratings are ahead by {r['ahead'][0]:.1f} to {r['ahead'][1]:.1f}" if r["ahead"] else ""))
    if t["races"]:
        print(f"\n  The highest rated dog won {t['top won']:.1f}% of {t['races']:,} races. A name from a hat wins {t['hat']:.1f}%.")
    if t["chances"]:
        print("\n  Do the chances come true? " + ", ".join(f"said {c['said']}%: {c['came']:.0f}%" for c in t["chances"]))


def _dog(a: argparse.Namespace, held: Held) -> Answer:
    ran = {x.dog: r.when for r in held.races for x in r.runners}
    found = [d for d, n in held.names.items() if n.casefold() == a.name.strip().casefold() and d in ran]
    if not found:
        raise Stop(f"No greyhound called {a.name} ran in these races.")
    # When two share the name, the one that ran last, and the answer says so.
    dog = max(found, key=lambda d: ran[d])
    try:
        races, _ = _rated(held.races)
        rating = ratings.walk(races, _steps(races)).points(dog)
    except Stop:
        rating = None
    return {"name": held.names[dog], "id": dog, "rating": rating, "others_of_that_name": len(found) - 1, **overview.record(held.races, dog)}


def _show_dog(d: Answer) -> None:
    print(f"{d['name']}: {d['races']} races, {d['won']} won, {d['in_first_three']} in the first three" + (f". Rated {d['rating']}, where 1500 is the average dog" if d["rating"] else "") + ".")
    if d["others_of_that_name"]:
        print(f"{d['others_of_that_name']} more go by that name. This one ran last.")
    if d["best"]:
        print("\n  Best times: " + ", ".join(f"{b['track']} {b['metres']} in {b['time']:.2f}" for b in d["best"]))
    print()
    for r in d["last"]:
        print(f"  {r['date']}  {r['track'] + ' ' + str(r['metres']):<28} {'trap ' + str(r['trap']) if r['trap'] else '':<7} " + (f"{r['place']} of {r['of']}" if r["place"] else "did not get round") + (f"   {r['time']:.2f}" if r["time"] else ""))


def _trip(scale: times.Scale, text: str) -> times.Trip:
    """"monmore 480" as one of the trips held. What is there instead is said when it is none."""
    name, _, metres = text.strip().rpartition(" ")
    there = [t for t in scale.middle if t.track.casefold() == name.strip().casefold()]
    for t in there:
        if metres.lower().rstrip("m") == str(t.metres):
            return t
    if there:
        raise Stop(f"Not enough races of {metres} metres at {there[0].track}. There are: {', '.join(str(t.metres) for t in sorted(there))}.")
    raise Stop(f'No track "{name or text}". Write a track and a distance, such as "{max(scale.runs, key=lambda t: scale.runs[t])}". Tracks: {", ".join(sorted({t.track for t in scale.middle}))}.')


def _times(a: argparse.Namespace, held: Held) -> Answer:
    runs = times.runs_of(held.races)
    scale = times.Scale(runs)
    if not scale.middle:
        raise Stop("No track has 50 times there. Read more days with --from.")
    at = _trip(scale, a.at) if a.at else max(scale.runs, key=lambda t: (scale.runs[t], t))
    to = _trip(scale, a.to) if a.to else None
    time = a.time or scale.middle[at]
    if abs(time / scale.middle[at] - 1) > 0.12:
        raise Stop(f"{time:.2f} seconds is no time for {at}. The usual one there is {scale.middle[at]:.2f}.")
    rows = []
    for t in [to] if to else scale.beside(at, a.reach):
        found = scale.worth(time, at, t)
        if found is None:
            raise Stop(f"No dogs tie {at} to {t}, so nothing can be said. More days may help.")
        rows.append({"track": t.track, "metres": t.metres, "worth": round(found[0], 2), "low": round(found[1], 2), "high": round(found[2], 2), "usual": round(scale.middle[t], 2), "runs": scale.runs[t], "dogs_at_both": scale.both[min(at, t), max(at, t)] if t != at else None})
    return {"time": time, "track": at.track, "metres": at.metres, "worth": rows, "test": times.check(runs) if a.test else None}


def _show_times(d: Answer) -> None:
    print(f"{d['time']:.2f} seconds at {d['track']} over {d['metres']} metres is worth\n")
    print(f"  {'':<28} {'Seconds':>8}   {'Probably':<16} {'Usual there':>11} {'Dogs at both':>13}")
    for r in d["worth"]:
        same = r["dogs_at_both"] is None
        where, probably, dogs = f"{r['track']} {r['metres']}", "" if same else f"{r['low']:.2f} to {r['high']:.2f}", "" if same else f"{r['dogs_at_both']:,}"
        print(f"  {where:<28} {r['worth']:>8.2f}   {probably:<16} {r['usual']:>11.2f} {dogs:>13}")
    print("\nThe fastest for a metre stands first. The range is about the average dog. One dog may like a track or a distance more than another does.")
    t = d["test"]
    if t:
        print(f"\nTested on the days from {t['from']}, with a scale built on the days before. How far off, in seconds, for a dog's first race\n")
        print(f"  {'':<32} {'Races':>7} {'This scale':>11} {'Its own speed':>14} {'Usual time':>11}")
        for kind, name in (("moved", "at a track new to it"), ("same", "at a distance new to it")):
            v = t[kind]
            print(f"  {name:<32} {v['runs']:>7,} " + (f"{v['scale']:>11.2f} {v['speed']:>14.2f} {v['middle']:>11.2f}" if v["runs"] else f"{'.':>11} {'.':>14} {'.':>11}"))


def _traps(a: argparse.Namespace, held: Held) -> Answer:
    # The whole country is looked at whatever was asked, so that "clear" means the same for one track as for all.
    d = traps.report(held.races)
    if a.where:
        track, metres = _where(held.races, a.where)
        d["trips"] = [t for t in d["trips"] if t["track"] == track and metres in (None, t["metres"])]
        if not d["trips"]:
            raise Stop(f"Fewer than {traps.LEAST} races there, which is too few to say anything about the traps. Read more days with --from.")
    elif not d["trips"]:
        raise Stop(f"No track and distance has {traps.LEAST} races there. Read more days with --from.")
    else:
        d["of"], d["trips"] = len(d["trips"]), d["trips"][:a.top]
    return d


def _show_traps(d: Answer) -> None:
    if d.get("of", 0) > len(d["trips"]):
        print(f"The {len(d['trips'])} most uneven of {d['of']} tracks and distances with {traps.LEAST} races or more\n")
    for t in d["trips"]:
        print(f"{t['track']} {t['metres']}, {t['races']:,} races\n")
        print(f"  {'Trap':>4} {'Runs':>7} {'Won':>7} {'Due':>7} {'More':>7}   {'Probably':<15} Earlier and later half")
        for r in t["traps"]:
            print(f"  {r['trap']:>4} {r['runs']:>7,} {r['won']:>6.1f}% {r['due']:>6.1f}% {r['more']:>+7.1f}   {format(r['low'], '+.1f') + ' to ' + format(r['high'], '+.1f'):<15} {r['first_half']:+.1f} and {r['second_half']:+.1f}{'   clear' if r['clear'] else ''}")
        print()
    print(f"Due is what an even draw gives. Clear stands where luck is a poor explanation, with {d['looked_at']} traps looked at, and both halves point the same way.")
    print("Dogs are not drawn at random everywhere: in Great Britain a dog that runs wide is given an outside trap. So a trap's figure is the trap and the dogs put in it.")


def _distance(a: argparse.Namespace, held: Held) -> Answer:
    track = _track(held.races, a.track) if a.track else None
    d = distance.report(distance.runs_of(r for r in held.races if track in (None, r.track)))
    if not d["races"]:
        raise Stop("No greyhound has five races there. Read more days with --from.")
    d["says"] = distance.verdict(d)
    return d


def _worth(w: Optional[Answer]) -> str:
    return "too few to say" if w is None else f"{w['points']:>+6}   {w['low']:+} to {w['high']:+}" + ("   clear" if w["clear"] else "")


def _share(v: Optional[float]) -> str:
    return "." if v is None else f"{v:.1f}%"


def _show_distance(d: Answer) -> None:
    print(f"{d['races']:,} runs of {d['dogs']:,} greyhounds with five or more, {d['from']} to {d['to']}\n")
    print("Before and after, for all dogs that moved. The share of rivals beaten\n")
    print(f"  {'The next race is':<18} {'Times':>7} {'Three before':>13} {'First after':>12} {'Won it':>8} {'Stayed there':>13}")
    for r in d["moves"]:
        print(f"  {r['move']:<18} {r['times']:>7,} {_share(r['before']):>13} {_share(r['first']):>12} {_share(r['won']):>8} {_share(r['stayed']):>13}")
    print("\nThe same dog beside its own later races. Rivals beaten of a hundred, more or fewer\n")
    for r in d["moves"]:
        print(f"  {r['move']:<28} {_worth(r['worth'])}")
    print("\nAnd on top of that\n")
    for o in d["others"]:
        print(f"  {o['what']:<28} {_worth(o['worth'])}   ({o['times']:,} times)")
    print()
    for line in d["says"]:
        print("  " + line)
    print("\nLonger and shorter are moves of 25 to 99 metres, much longer and much shorter of 100 and more.")


ASK: dict[str, tuple[Callable[[argparse.Namespace, Held], Answer], Callable[[Answer], None]]] = {
    "tracks": (_tracks, _show_tracks), "dog": (_dog, _show_dog), "ratings": (_ratings, _show_ratings),
    "times": (_times, _show_times), "traps": (_traps, _show_traps), "distance": (_distance, _show_distance),
}


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    a = parser().parse_args(argv)
    a.file = a.file or f"greyhounds-{a.region}.jsonl"
    show: Callable[[Answer], None] = _show_read
    try:
        if a.what == "read":
            d = _read(a)
        else:
            if not os.path.isfile(a.file):
                raise Stop(f"No races yet. Read them first: greyhound-analysis read --region {a.region}" + (f" --file {a.file}" if a.file != f"greyhounds-{a.region}.jsonl" else ""))
            ask, show = ASK[a.what]
            held = store.load(a.file)
            if not held.races:
                raise Stop(f"{a.file} holds no races. Read more days with --from, in another --file.")
            d = ask(a, held)
    except ApiError as e:
        print(f"{e}" + (f" Past results need a paid plan: {SITE}/pricing" if e.status == 403 else "") + (" What was read so far is in the file, and the same command goes on from there." if os.path.isfile(a.file) else ""), file=sys.stderr)
        return 1
    except (Stop, store.BadFile, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        return 130
    if sys.stderr.isatty():
        print(file=sys.stderr)
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=2))
    else:
        show(d)
    return 0
