from dataclasses import dataclass

from .fragment import Fragment, seconds


@dataclass
class Clip(Fragment):
    name: str = ""
    last: float | None = None
    options: dict | None = None

    def __post_init__(self):
        super().__post_init__()
        self.last = self.duration if self.last is None else seconds(self.last)
        if self.last <= 0:
            raise ValueError("last debe ser positivo")
        if self.options:
            allowed = {"set_start", "set_opacity", "fadein", "fadeout"}
            unknown = self.options.keys() - allowed
            if unknown:
                raise ValueError(f"Opciones no soportadas: {unknown}")
            self.options = {key: seconds(value) for key, value in self.options.items()}
            if self.options.get("set_opacity", 1) > 1:
                raise ValueError("set_opacity debe estar entre 0 y 1")
            if self.options.get("fadein", 0) + self.options.get("fadeout", 0) > self.last:
                raise ValueError("Los fundidos superan la duración del clip")
