from random import Random

from .ffmpeg import AUDIO_CODEC, VIDEO, tempo
from .signature import media_key, signature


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
    # Decode each insert once and restart it at each of its scheduled beats.
    for i, part in enumerate(beat.clips):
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
