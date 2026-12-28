from dataclasses import dataclass
from math import ceil

from .clip import Clip
from .visualizer import VisualizerClip
from .fragment import Fragment, seconds


@dataclass
class BeatInsert(Fragment):
    set_start: float | None = None
    last: float | None = None
    x: float = .5
    y: float = .5

    def __post_init__(self):
        super().__post_init__()
        if self.set_start is not None:
            self.set_start = seconds(self.set_start)
            self.last = self.duration if self.last is None else seconds(self.last)
            self.x, self.y = float(self.x), float(self.y)
            if self.last < 1 / 30 or not (0 <= self.x <= 1 and 0 <= self.y <= 1):
                raise ValueError("Revisa last y la posición del fragmento")


@dataclass
class BeatClip:
    background: Clip | list[Clip] | VisualizerClip
    clips: list[Fragment]
    frecuency: dict | None = None
    duration: float | None = None
    name: str = ""
    last: float | None = None
    scale: float = 0.32
    seed: int = 1
    playback: str = "trim"
    presentation: str = "static"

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
        if self.frecuency is None:
            if self.duration is not None:
                self.duration = seconds(self.duration)
                if self.duration < 1 / 30:
                    raise ValueError("duration debe ocupar al menos un fotograma")
            if not self.clips or any(getattr(c, "set_start", None) is None for c in self.clips):
                raise ValueError("Indica frecuency o set_start en cada fragmento")
            return
        self.duration = seconds(.1 if self.duration is None else self.duration)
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
        if isinstance(self.background, VisualizerClip):
            return self.background.last
        return self.background.duration

    def flashes(self):
        if self.frecuency is None:
            for index, part in enumerate(self.clips):
                first = round(part.set_start * 30)
                length = part.last if self.duration is None else self.duration
                stop = round(min(self.last, part.set_start + length) * 30)
                if first < stop:
                    yield index, first, stop
            return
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
