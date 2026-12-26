from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache


@lru_cache(maxsize=4096)
def parse_seconds(duration: str) -> int:
    """Seconds in a ``[[hh:]mm:]ss`` string. Memoised: a plan repeats the same few strings thousands of times.

    ``lru_cache`` does not cache exceptions, so invalid input raises on every call.
    """
    parts = list(map(int, duration.split(':')))
    if len(parts) == 1:
        hours, minutes, seconds = 0, 0, parts[0]
    elif len(parts) == 2:
        hours, minutes, seconds = 0, parts[0], parts[1]
    elif len(parts) == 3:
        hours, minutes, seconds = parts
    else:
        raise ValueError('Invalid duration format')

    if not (0 <= hours <= 23 and 0 <= minutes <= 59 and 0 <= seconds <= 59):
        raise ValueError('Invalid duration')

    return hours * 3600 + minutes * 60 + seconds


@dataclass(frozen=True)
class Time:
    duration: str

    def to_seconds(self) -> int:
        return parse_seconds(self.duration)

    @staticmethod
    def to_str(seconds: int) -> str:
        return str(timedelta(seconds=seconds))
