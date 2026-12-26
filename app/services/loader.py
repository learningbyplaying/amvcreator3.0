from pathlib import Path

import yaml

from domain import Audio, Clip, Project, Section
from domain.beat_clip import BeatClip
from domain.fragment import Fragment


def create_clip(data):
    fields = dict(data)
    kind = fields.pop("type", "normal")
    if kind == "normal":
        return Clip(**fields)
    if kind == "beat":
        bg = fields["background"]
        fields["background"] = [Clip(**part) for part in bg] if isinstance(bg, list) else Clip(**bg)
        fields["clips"] = [Fragment(**part) for part in fields["clips"]]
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
