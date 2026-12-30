"""Results from the GreyhoundAPI, turned into races, and the file they are kept in.

One file holds one country. Its first line says which, then come races and names, and after each stretch of days a line that
says where to go on. So a run that is cut off has kept everything up to its last such line.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable, Optional

from .api import Api
from .races import Race, Runner

STEP = 31  # Days asked for at a time.
RAN = ("runner", "did_not_finish", "disqualified")
OTHER_RACES = re.compile(r"H[PC]?\d*")  # Hurdles and handicaps: the dogs jump, or do not start level.


class BadFile(Exception):
    """A file this tool did not write, or not one for this."""


@dataclass
class Held:
    """What a file holds."""

    region: str
    begin: date
    next: date
    """The first day that has not been read."""
    races: list[Race] = field(default_factory=list)
    names: dict[str, str] = field(default_factory=dict)


def race_of(row: dict[str, Any], names: dict[str, str]) -> Optional[Race]:
    """One race with everyone that ran, or None when it was not run or is not held in full."""
    placed = {str(p["dog_id"]): p for p in (row.get("result") or {}).get("positions") or [] if p.get("dog_id")}
    # Dogs that did not get round have no place. They stand on the card only.
    ran = [r for r in row.get("runners") or [] if r.get("dog_id") and (r.get("runner_status") in RAN or str(r["dog_id"]) in placed)]
    card = {str(r["dog_id"]): r for r in ran}
    start, track, metres = row.get("scheduled_start") or {}, (row.get("track") or {}).get("name"), row.get("distance_m")
    when, local = str(start.get("utc") or start.get("local") or "")[:16], str(start.get("local") or "")[:10]
    if row.get("status") != "complete" or not row.get("race_id") or not track or not when or type(metres) is not int or not 150 <= metres <= 1500 or len(card) < len(ran):
        return None
    runners = []
    for dog in card or placed:
        p = placed.get(dog, {})
        trap, place, time = (card.get(dog) or p).get("trap"), p.get("position"), p.get("run_time_s")
        # Greyhounds run between 12 and 20 metres a second.
        good = isinstance(time, (int, float)) and 12 < metres / max(time, 0.1) < 20
        runners.append(Runner(dog, trap if type(trap) is int else 0, place if type(place) is int and place > 0 else None, float(time) if good else None))
    if len(runners) < 4 or not any(r.place == 1 for r in runners):
        return None
    for dog in card or placed:
        names[dog] = str((card.get(dog) or {}).get("dog_name") or placed.get(dog, {}).get("dog_name") or dog)
    # By trap, since the order the API gives them in tells who won.
    return Race(str(row["race_id"]), when, str(track), metres, tuple(sorted(runners, key=lambda r: (r.trap, r.dog))), not OTHER_RACES.fullmatch(str(row.get("grade") or "")), local if local != when[:10] else "")


def load(path: str) -> Held:
    """What a file holds. Whatever came after its last whole stretch of days is taken out, and is read again."""
    with open(path, "rb") as f:
        lines = f.read().splitlines(keepends=True)
    whole = max((n for n, x in enumerate(lines) if x.startswith(b'{"next"') and x.endswith(b"\n")), default=0)
    try:
        head = json.loads(lines[0])
        held = Held(head["region"], date.fromisoformat(head["from"]), date.fromisoformat(head["from"]))
        for line in lines[1:whole + 1]:
            x = json.loads(line)
            if isinstance(x, list):
                i, when, track, metres, runners, level, local = x
                held.races.append(Race(i, when, track, metres, tuple(Runner(*r) for r in runners), bool(level), local))
            else:
                held.names.update(x.get("names", {}))
                held.next = date.fromisoformat(x["next"])
    except (ValueError, KeyError, TypeError, IndexError):
        raise BadFile(f"{path} was not written by this tool.") from None
    if whole + 1 < len(lines):
        os.truncate(path, sum(map(len, lines[:whole + 1])))
    return held


def read(api: Api, path: str, region: str, first: Optional[date], last: date, tell: Callable[[str], None] = lambda text: None) -> Held:
    """Brings a file up to a day, or begins it. Only the days it does not hold are asked for."""
    if os.path.isfile(path):
        held = load(path)
        if held.region != region:
            raise BadFile(f"{path} holds {held.region}. Use another --file for {region}.")
        if first and first < held.begin:
            raise BadFile(f"{path} begins on {held.begin}. Use another --file to go further back.")
    else:
        first = first or last - timedelta(days=364)
        held = Held(region, first, first)
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"region": region, "from": held.next.isoformat()}) + "\n")
    while held.next <= last:
        until = min(last, held.next + timedelta(days=STEP - 1))
        found: dict[str, Race] = {}
        names: dict[str, str] = {}
        for row in api.rows("/results", region=region, date_from=held.next.isoformat(), date_to=until.isoformat()):
            race = race_of(row, names)
            if race:
                found[race.id] = race
        new = sorted(found.values(), key=lambda r: (r.when, r.id))
        fresh = {d: n for d, n in names.items() if held.names.get(d) != n}
        held.next = until + timedelta(days=1)
        # One write for the whole stretch, with the line that closes it at the end.
        with open(path, "a", encoding="utf-8") as f:
            f.write("".join(json.dumps([r.id, r.when, r.track, r.metres, r.runners, int(r.level), r.local], ensure_ascii=False) + "\n" for r in new) + json.dumps({"next": held.next.isoformat(), "names": fresh}, ensure_ascii=False) + "\n")
        held.races += new
        held.names.update(fresh)
        tell(f"{until}: {len(held.races):,} races, {api.calls:,} calls")
    return held
