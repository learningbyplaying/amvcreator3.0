"""Retire generated previews that no longer belong to the active montage."""
import json
import re
from pathlib import Path

from .signature import signature, stamp


def _numbered(parent):
    if parent.is_symlink() or not parent.is_dir():
        return
    for path in parent.iterdir():
        if (re.fullmatch(r"0*[1-9]\d*_[\w-]+", path.name)
                and not path.is_symlink() and path.is_dir()):
            yield path


def _metadata(path):
    if path.is_symlink() or not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _remove_output(path):
    sidecar = path.with_suffix(".signature.json")
    info = _metadata(sidecar)
    if path.is_symlink() or not re.fullmatch("[0-9a-f]{64}", str(info.get("signature"))):
        return
    if path.exists():
        if not path.is_file() or stamp(path) != info.get("stamp"):
            return  # A manually replaced preview belongs to the editor.
        path.unlink()
    sidecar.unlink()
    print("CLEAN ", path)


def _remove_empty(path):
    if not any(path.iterdir()):
        path.rmdir()


def cleanup_sections(root: Path, expected: dict, previews=()):
    """Expected maps active section directories to their current clip directories."""
    for section in _numbered(root):
        try:
            clips = section / "clips"
            active = expected.get(section, set())
            for clip in _numbered(clips):
                beats = clip / "beats"
                for preview in _numbered(beats):
                    if preview not in previews:
                        _remove_output(preview / "source.mp4")
                        _remove_output(preview / "fx.mp4")
                        _remove_empty(preview)
                if beats.is_dir() and not beats.is_symlink():
                    _remove_empty(beats)
                if clip not in active:
                    _remove_output(clip / "source.mp4")
                    _remove_output(clip / "fx.mp4")
                    _remove_empty(clip)
            if section in expected:
                continue
            _remove_output(section / "combined.mp4")
            _remove_output(section / "audio.mp3")
            if not clips.is_symlink() and clips.is_dir():
                manifest = clips / "signature.json"
                info = _metadata(manifest)
                if isinstance(info.get("items"), list) and signature(info["items"]) == info.get("signature"):
                    manifest.unlink()
                _remove_empty(clips)
            _remove_empty(section)
        except OSError as error:
            print(f"No se pudo completar la limpieza de {section}: {error}")
