import hashlib
import json
from pathlib import Path


def signature(*values):
    payload = json.dumps(values, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def stamp(path):
    stat = Path(path).stat()
    return [stat.st_size, stat.st_mtime_ns]


def media_key(media):
    return signature(media.path, stamp(media.path), media.start, media.end)


def collection_key(directory, keys):
    key = signature(keys)
    path = directory / "signature.json"
    content = json.dumps({"signature": key, "items": keys}, indent=2)
    if not path.exists() or path.read_text() != content:
        path.write_text(content)
    return key
