import json
import os
import shutil
import tempfile
from pathlib import Path
from threading import Lock

from .ffmpeg import encode
from .signature import stamp


class Cache:
    def __init__(self, folder):
        self.root = folder / ".cache"
        self.root.mkdir(parents=True, exist_ok=True)
        self._locks = {}
        self._guard = Lock()

    def build(self, target, key, args, playlist=None, *, writer=None):
        # Two clips may share a source or even the same transformation.
        with self._guard:
            lock = self._locks.setdefault(key, Lock())
        with lock:
            return self._build(target, key, args, playlist, writer)

    def _build(self, target, key, args, playlist, writer):
        target.parent.mkdir(parents=True, exist_ok=True)
        cached = self.root / f"{key}{target.suffix}"
        meta = cached.with_suffix(".json")
        try:
            valid = cached.stat().st_size > 0 and stamp(cached) == json.loads(meta.read_text())
        except (OSError, ValueError):
            valid = False
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            work = Path(tmp) / f"render{target.suffix}"
            if not valid:
                print("RENDER", target, flush=True)
                if writer is None:
                    encode(args, work, playlist)
                else:
                    writer(work)
                work.replace(cached)
                meta.write_text(json.dumps(stamp(cached)))
            else:
                print("CACHE ", target)
            sidecar = target.with_suffix(".signature.json")
            info = {"signature": key, "stamp": stamp(cached)}
            if valid and target.exists() and stamp(target) == info["stamp"]:
                try:
                    saved = json.loads(sidecar.read_text())
                    if all(saved.get(k) == v for k, v in info.items()):
                        return cached
                except (OSError, ValueError, AttributeError):
                    pass
            try:
                os.link(cached, work)
            except OSError:
                shutil.copy2(cached, work)
            work.replace(target)
            sidecar.write_text(json.dumps(info, indent=2))
        return cached
