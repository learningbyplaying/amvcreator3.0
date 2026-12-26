from dataclasses import dataclass
from math import ceil

from .clip import Clip
from .fragment import Fragment, seconds


@dataclass
class BeatClip:
    background: Clip | list[Clip]
    clips: list[Fragment]
    frecuency: dict
    duration: float = 0.1
    name: str = ""
    last: float | None = None
    scale: float = 0.32
    seed: int = 1
    playback: str = "trim"

    def __post_init__(self):
        if self.playback not in ("trim", "fit"):
            raise ValueError("playback debe ser trim o fit")
        self.scale = float(self.scale)
        self.seed = int(self.seed)
        if not 0 < self.scale <= 1:
            raise ValueError("scale debe estar entre 0 (excluido) y 1")
        if not self.background:
            raise ValueError("BeatClip necesita un fondo")
        base = self.background_duration if isinstance(self.background, list) else self.background.last
        self.last = base if self.last is None else seconds(self.last)
        self.duration = seconds(self.duration)
        self.start = seconds(self.frecuency.get("start", 0))
        self.end = min(self.last, seconds(self.frecuency.get("end", self.last)))
        self.interval = seconds(self.frecuency["value"])
        if not self.clips or self.start >= self.end:
            raise ValueError("BeatClip necesita clips y un intervalo válido")
        if not 1 / 30 <= self.duration <= self.interval:
            raise ValueError("duration debe ocupar al menos un fotograma y no superar frecuency.value")

    @property
    def background_duration(self):
        if isinstance(self.background, list):
            return sum(part.last for part in self.background)
        return self.background.duration

    def flashes(self):
        # Frame ranges are half-open. The background keeps its own clock.
        index = 0
        while True:
            t = self.start + index * self.interval
            if t > self.end + 1e-9 or t >= self.last:
                break
            first = ceil(t * 30 - 1e-9)
            stop = ceil(min(t + self.duration, self.last) * 30 - 1e-9)
            if first < stop:
                yield index % len(self.clips), first, stop
            index += 1
