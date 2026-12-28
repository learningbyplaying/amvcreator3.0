from dataclasses import dataclass

from .audio import Audio
from .fragment import seconds


@dataclass
class VisualizerClip:
    last: float | None = None
    name: str = "Visualizer"
    audio: Audio | None = None
    style: str = "circular"

    def __post_init__(self):
        if self.style not in ("circular", "spectrum", "waveform", "particles",
                              "energy_sphere", "tunnel", "oscilloscope", "milkdrop"):
            raise ValueError(f"Estilo de visualizador desconocido: {self.style}")
        if self.last is None:
            if self.audio is None:
                raise ValueError("Indica audio o last para el visualizador")
            self.last = self.audio.duration
        else:
            self.last = seconds(self.last)
        if self.last < 1 / 30:
            raise ValueError("El visualizador necesita al menos un fotograma")
