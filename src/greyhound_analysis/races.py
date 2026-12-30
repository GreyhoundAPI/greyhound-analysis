"""What a race is here. Everything else in this package works on a list of these."""

from __future__ import annotations

from typing import NamedTuple, Optional


class Runner(NamedTuple):
    dog: str
    trap: int
    """0 when it is not known."""
    place: Optional[int]
    """None for a dog that did not get round. Those are behind all that did, and level with each other."""
    time: Optional[float] = None


class Race(NamedTuple):
    id: str
    when: str
    """The start, such as 2026-05-01T19:12, in one time zone for all races, so that they can be put in order."""
    track: str
    metres: int
    runners: tuple[Runner, ...]
    level: bool = True
    """Whether all dogs start level and run on the flat. Not so in hurdles and handicaps."""
    local: str = ""
    """The day at the track, where that is another than the day of ``when``."""

    @property
    def day(self) -> str:
        return self.local or self.when[:10]
