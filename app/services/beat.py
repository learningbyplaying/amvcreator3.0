from random import Random

from .ffmpeg import AUDIO_CODEC, VIDEO, tempo
from .signature import media_key, signature
from .presentations.composer import layers


def timed_layers(beat, flashes, args, filters):
    # One decoder per distinct source cut, even when it appears several times.
    groups = {}
    for i, first, stop in flashes:
        part = beat.clips[i]
        groups.setdefault((part.path, part.start, part.end), []).append(i)
    if not groups:
        return "base"
    refs = "".join(f"[ref{k}]" for k in range(len(groups)))
    filters.append(f"[base]split={len(groups)+1}[canvas]{refs}")
    for k, ((path, start, end), indices) in enumerate(groups.items()):
        args.extend(["-threads", "1", "-ss", str(start), "-t", str(end-start), "-i", path])
        labels = "".join(f"[item{i}]" for i in indices)
        filters.append(f"[{k+1}:v][ref{k}]scale=rw*{beat.scale}:rh*{beat.scale}:"
                       f"force_original_aspect_ratio=decrease:force_divisible_by=2,"
                       f"setsar=1,split={len(indices)}{labels}")
    base = "canvas"
    for i, first, stop in flashes:
        part = beat.clips[i]
        length = (stop-first)/30
        factor = length/part.duration if beat.playback == "fit" else 1
        filters.append(f"[item{i}]settb=AVTB,setpts=(PTS-STARTPTS)*{factor},"
                       f"tpad=stop_mode=clone:stop_duration={length},fps=30,"
                       f"trim=end_frame={stop-first},setpts=PTS-STARTPTS+{first}[insert{i}]")
        filters.append(f"[{base}][insert{i}]overlay=x=(W-w)*{part.x}:y=(H-h)*{part.y}:"
                       f"eof_action=pass:enable='between(n,{first},{stop-1})'[layer{i}]")
        base = f"layer{i}"
    return base


def render_beat(cache, directory, beat, source, source_key):
    flashes = list(beat.flashes())
    key = signature("beat-v2", source_key, beat.last, flashes, beat.scale, beat.seed,
                    [media_key(part) for part in beat.clips])
    if beat.playback == "fit":
        key = signature("beat-fit-v1", key)
    args = ["-i", str(source)]
    filters = [
        f"[0:v]settb=AVTB,setpts=(PTS-STARTPTS)*{beat.last / beat.background_duration},"
        f"fps=30,tpad=stop_mode=clone:stop_duration={beat.last},"
        f"trim=end={beat.last},setsar=1[base]"
    ]
    base = "base"
    if beat.presentation != "static":
        key = signature("presentation-v1", key, beat.presentation)
        if beat.duration is not None or beat.presentation in {
            "filmstrip", "orbit", "rain", "vapor", "tunnel", "carousel", "spiral"
        }:
            key = signature("motion-v2", key, beat.duration)
        base = layers(directory, beat, flashes, args, filters)
    elif beat.frecuency is None:
        key = signature("timed-v1", key, [(p.x, p.y) for p in beat.clips])
        args.extend(["-filter_complex_threads", "2"])
        base = timed_layers(beat, flashes, args, filters)
    # Decode each insert once and restart it at each of its scheduled beats.
    repeat = beat.frecuency is not None and beat.presentation == "static"
    for i, part in enumerate(beat.clips if repeat else []):
        windows = [(a, b) for j, a, b in flashes if i == j]
        if not windows:
            break
        length = max(b - a for a, b in windows) / 30
        fit = beat.playback == "fit"
        take = part.duration if fit else min(part.duration, length + 0.1)
        timing = f"settb=AVTB,setpts=(PTS-STARTPTS)*{length / take}" if fit else "setpts=PTS-STARTPTS"
        args.extend(["-threads", "2", "-ss", str(part.start), "-t", str(take),
                     "-i", part.path])
        labels = "".join(f"[p{i}_{k}]" for k in range(len(windows)))
        filters.extend([
            f"[{base}]split[main{i}][ref{i}]",
            f"[{i+1}:v]{timing},tpad=stop_mode=clone:stop_duration={length},"
            f"fps=30,trim=duration={length}[insert{i}]",
            f"[insert{i}][ref{i}]scale=rw*{beat.scale}:rh*{beat.scale}:"
            f"force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,split={len(windows)}{labels}"
        ])
        base = f"main{i}"
        for k, (first, stop) in enumerate(windows):
            tag = f"{i}_{k}"
            rng = Random(f"{beat.seed}:{first}")
            x, y = rng.uniform(.04, .96), rng.uniform(.04, .96)
            filters.append(f"[p{tag}]trim=end_frame={stop-first},setpts=PTS-STARTPTS+{first}/(30*TB)[flash{tag}]")
            filters.append(f"[{base}][flash{tag}]overlay=x=(W-w)*{x}:y=(H-h)*{y}:eof_action=pass:"
                           f"enable='between(n,{first},{stop-1})'[out{tag}]")
            base = f"out{tag}"
    args.extend(["-filter_complex", ";".join(filters), "-map", f"[{base}]", "-map", "0:a:0?",
                 "-af", f"{tempo(beat.background_duration / beat.last)},atrim=duration={beat.last}",
                 *VIDEO, *AUDIO_CODEC])
    return cache.build(directory / "fx.mp4", key, args), key
