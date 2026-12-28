from pathlib import Path

import yaml

from domain import Audio, Clip, Project, Section
from domain.beat_clip import BeatClip, BeatInsert
from .presentations import STYLES
from domain.visualizer import VisualizerClip


def create_clip(data):
    fields = dict(data)
    kind = fields.pop("type", "normal")
    if kind == "visualizer":
        if {"path", "start", "end"} & fields.keys():
            if "audio" in fields or not {"path", "start", "end"} <= fields.keys():
                raise ValueError("Indica path, start y end juntos y sin audio anidado")
            fields["audio"] = {key: fields.pop(key) for key in ("path", "start", "end")}
        if "audio" in fields:
            fields["audio"] = Audio(**fields["audio"])
        return VisualizerClip(**fields)
    if kind == "normal":
        return Clip(**fields)
    if kind == "beat":
        bg = fields["background"]
        if isinstance(bg, list):
            fields["background"] = [Clip(**part) for part in bg]
        elif bg.get("type") == "visualizer":
            fields["background"] = create_clip(bg)
        else:
            fields["background"] = Clip(**bg)
        fields["clips"] = [BeatInsert(**part) for part in fields["clips"]]
        style = fields.get("presentation", "static")
        if style != "static" and style not in STYLES:
            raise ValueError(f"presentation desconocida: {style}. Usa static, {', '.join(STYLES)}")
        return BeatClip(**fields)
    raise ValueError(f"Tipo de clip desconocido: {kind}")


def load_project(path: Path) -> Project:
    # Preserve unquoted timecodes like 19:42 instead of YAML base-60 numbers.
    data = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    sections = []
    for item in data["sections"]:
        # BaseLoader returns strings, including an empty string for "disabled:".
        if "disabled" in item and item["disabled"].lower() in ("", "true", "yes", "on", "1"):
            continue
        clips = [create_clip(clip) for clip in item["clips"]]
        if not clips:
            raise ValueError("Sección sin clips")
        audio = Audio(**item["audio"]) if item.get("audio") else None
        sections.append(Section(item["name"], clips, audio))
    if not sections:
        raise ValueError("Proyecto sin secciones")
    return Project(data["name"], sections, Audio(**data["audio"]) if data.get("audio") else None)
