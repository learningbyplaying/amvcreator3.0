import argparse
import os
from pathlib import Path

from services.loader import load_project
from services.renderer import render, slug


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    options = parser.parse_args()
    try:
        workers = int(os.getenv("MAX_WORKERS", "5"))
        if workers < 1:
            raise ValueError
    except ValueError:
        parser.error("MAX_WORKERS debe ser un entero positivo")
    root = Path("/data").resolve()
    project = load_project(options.project)
    folder = (root / slug(project.name)).resolve()
    output = (folder / (options.output or "all_sections.mp4")).resolve()
    if not folder.is_relative_to(root):
        parser.error("El proyecto debe estar dentro de /data")
    if not output.is_relative_to(root) or output.suffix.lower() != ".mp4" or any(
        part in (".cache", "sections") for part in output.relative_to(root).parts[:-1]
    ):
        parser.error("La salida debe ser un MP4 dentro de /data")
    output.parent.mkdir(parents=True, exist_ok=True)
    render(project, folder, output, workers)
    print(output)



