"""Coordinates are frame fractions. P is local progress, T is section time."""
from dataclasses import dataclass
from random import Random


def glide(start, rest, end):
    """Ease into place, hold for 40% of the beat window, then ease out."""
    return (f"({rest}+({start-rest})*pow(max(0,1-P/.3),2)"
            f"+({end-rest})*pow(max(0,(P-.7)/.3),2))")


@dataclass(frozen=True)
class Event:
    index: int
    start: int
    stop: int
    seed: int
    scale: float
    motion_frames: int | None = None

    @property
    def slot(self):
        return self.index % 4

    @property
    def group(self):
        return self.index // 4

    def rng(self):
        return Random(f"{self.seed}:{self.index}:{self.start}")


@dataclass(frozen=True)
class Pose:
    x: str | float
    y: str | float
    size: str | float = 1
    angle: float = 0
    frame: str = "plain"
    fade: float = .08
