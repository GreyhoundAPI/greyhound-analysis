"""Greyhound racing analysis. Read races with :mod:`greyhound_analysis.store`, or make them yourself, and pass them on.

:mod:`~greyhound_analysis.ratings`, :mod:`~greyhound_analysis.times`, :mod:`~greyhound_analysis.traps`, :mod:`~greyhound_analysis.distance`
and :mod:`~greyhound_analysis.overview` need no API.
"""

from ._version import __version__
from .races import Race, Runner

__all__ = ["Race", "Runner", "__version__"]
