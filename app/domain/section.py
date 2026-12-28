from dataclasses import dataclass

from .audio import Audio
from .clip import Clip
from .beat_clip import BeatClip
from .visualizer import VisualizerClip


@dataclass
class Section:
    name: str
    clips: list[Clip | BeatClip | VisualizerClip]
    audio: Audio | None

    @property
    def timeline(self):
        layers = []
        cursor = 0
        for clip in self.clips:
            options = getattr(clip, "options", None) or {}
            start = options.get("set_start", cursor)
            layers.append((start, options))
            cursor = start + clip.last
        return layers

    @property
    def duration(self):
        return max(start + clip.last for clip, (start, _) in zip(self.clips, self.timeline))
