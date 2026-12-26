from dataclasses import dataclass

from .audio import Audio
from .section import Section


@dataclass
class Project:
    name: str
    sections: list[Section]
    audio: Audio | None
