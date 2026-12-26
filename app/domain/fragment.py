from dataclasses import dataclass
from math import isfinite


def seconds(value):
    total = 0.0
    for part in str(value).split(":"):
        total = total * 60 + float(part)
    if not isfinite(total) or total < 0:
        raise ValueError(f"Tiempo incorrecto: {value}")
    return total


@dataclass
class Fragment:
    path: str
    start: float
    end: float

    def __post_init__(self):
        self.start = seconds(self.start)
        self.end = seconds(self.end)
        if self.end <= self.start:
            raise ValueError(f"end debe ser posterior a start en {self.path}")

    @property
    def duration(self):
        return self.end - self.start
