import re
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from domain.clip import Clip
from domain.beat_clip import BeatClip
from .beat import render_beat

from .cache import Cache
from .cleanup import cleanup_sections
from .ffmpeg import AUDIO_CODEC, VIDEO, CONCAT, playlist, tempo
from .signature import collection_key, media_key, signature
from .stats import describe, section_stats
from .transitions import compose
from domain.visualizer import VisualizerClip
from .visualizer import render_visualizer


def slug(name):
    return re.sub(r"[^\w-]+", "_", name.lower()).strip("_") or "untitled"


def render_background(cache, clip_dir, beat):
    parts, keys = [], []
    with TemporaryDirectory(dir=cache.root) as tmp:
        for i, part in enumerate(beat.background):
            fx, key = render_clip(cache, Path(tmp) / str(i), part)
            parts.append((fx, part.last))
            keys.append(key)
    key = signature("beat-background-v1", keys)
    source = cache.build(clip_dir / "source.mp4", key, [
        *CONCAT, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "copy",
        "-af", "asetpts=N/SR/TB,apad", "-t", str(beat.background_duration),
        *AUDIO_CODEC], playlist(parts))
    return render_beat(cache, clip_dir, beat, source, key)


def render_clip(cache, clip_dir, clip, trim=False, cue=None, position=0):
    beat = clip if isinstance(clip, BeatClip) else None
    if beat:
        if isinstance(beat.background, VisualizerClip):
            bg = beat.background
            source, key = render_visualizer(cache, clip_dir, bg, bg.audio or cue,
                                            0 if bg.audio else position, "source.mp4")
            return render_beat(cache, clip_dir, beat, source, key)
        if isinstance(beat.background, list):
            return render_background(cache, clip_dir, beat)
        clip = beat.background
    source_key = signature("source-v1", media_key(clip), VIDEO, AUDIO_CODEC)
    source = cache.build(clip_dir / "source.mp4", source_key, [
        "-ss", str(clip.start), "-t", str(clip.duration), "-i", clip.path,
        "-map", "0:v:0", "-map", "0:a:0?", *VIDEO, *AUDIO_CODEC])
    if beat:
        return render_beat(cache, clip_dir, beat, source, source_key)
    if trim:
        key = signature("beat-trim-v1", source_key, clip.last)
        video = (f"setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={clip.last},"
                 f"fps=30,trim=duration={clip.last},setsar=1")
        fx = cache.build(clip_dir / "fx.mp4", key, [
            "-i", str(source), "-vf", video, "-af", f"atrim=duration={clip.last}",
            *VIDEO, *AUDIO_CODEC])
        return fx, key
    fx_key = signature("fx-v1", source_key, clip.last)
    video = (f"settb=AVTB,setpts=(PTS-STARTPTS)*{clip.last / clip.duration},"
             f"fps=30,tpad=stop_mode=clone:stop_duration={clip.last},"
             f"trim=end={clip.last},setsar=1")
    fx = cache.build(clip_dir / "fx.mp4", fx_key, [
        "-i", str(source), "-vf", video, "-af",
        f"{tempo(clip.duration / clip.last)},atrim=duration={clip.last}",
        *VIDEO, *AUDIO_CODEC])
    return fx, fx_key


def render_audio(cache, section_dir, section, project, offset):
    audio = section.audio or project.audio
    start = (audio.start + (0 if section.audio else offset)) if audio else 0
    length = section.duration
    if audio and start < audio.end:
        # Keep the full cue available while the video edit is incomplete.
        duration = audio.duration if section.audio else min(length, audio.end - start)
        audio_key = signature("audio-v1", media_key(audio), start, duration, AUDIO_CODEC)
        cut = cache.build(section_dir / "audio.mp3", audio_key, [
            "-ss", str(start), "-i", audio.path, "-map", "0:a:0",
            "-t", str(duration), "-ar", "48000", *AUDIO_CODEC])
        music = ["-i", str(cut)]
    else:
        music = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        audio_key = None
    return music, audio_key


def beat_previews(clip_dir, beat):
    frames = {}
    for index, first, stop in beat.flashes():
        frames[index] = max(frames.get(index, 0), stop - first)
    for index, count in frames.items():
        part = beat.clips[index]
        preview = Clip(part.path, part.start, part.end, last=count / 30)
        yield clip_dir / "beats" / f"{index+1:02d}_beat", preview


def render_section(cache, section_dir, section, project, offset, workers, clip_dirs, previews):
    parts = []
    clip_keys = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = []
        preview_jobs = []
        for clip_dir, clip, (start, _) in zip(clip_dirs, section.clips, section.timeline):
            cue = section.audio or project.audio
            position = start if section.audio else start + offset
            if isinstance(clip, VisualizerClip):
                cue = clip.audio or cue
                if clip.audio:
                    position = 0  # The clip already specifies its own source time.
                jobs.append(pool.submit(render_visualizer, cache, clip_dir, clip, cue, position))
                continue
            if isinstance(clip, BeatClip):
                begin = len(preview_jobs)
                for directory, part in beat_previews(clip_dir, clip):
                    previews.add(directory)
                    preview_jobs.append(pool.submit(render_clip, cache, directory, part,
                                                    trim=clip.playback == "trim"))
                if clip.presentation != "static":
                    for preview in preview_jobs[begin:]:
                        preview.result()
            jobs.append(pool.submit(render_clip, cache, clip_dir, clip, cue=cue, position=position))
        # Consume results in YAML order, regardless of completion order.
        for clip, job in zip(section.clips, jobs):
            fx, fx_key = job.result()
            parts.append((fx, clip.last))
            clip_keys.append(fx_key)
        for job in preview_jobs:
            job.result()

    music, audio_key = render_audio(cache, section_dir, section, project, offset)
    length = section.duration
    # Order belongs only to the parent montage, never to its children.
    timeline = section.timeline
    if any(options for _, options in timeline):
        layers = [signature(fx, layer) for fx, layer in zip(clip_keys, timeline)]
        clips_key = collection_key(section_dir / "clips", layers)
        key = signature("transitions-v1", clips_key, audio_key)
        combined = cache.build(section_dir / "combined.mp4", key,
                               compose(parts, timeline, music, length))
    else:
        clips_key = collection_key(section_dir / "clips", clip_keys)
        key = signature("section-v3", clips_key, audio_key)
        combined = cache.build(section_dir / "combined.mp4", key, [
            *CONCAT, *music, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-af", "asetpts=PTS-STARTPTS,apad", "-ar", "48000", "-t", str(length), *AUDIO_CODEC], playlist(parts))
    stats = section_stats(section_dir, audio_key is not None)
    return combined, key, describe(section.name, stats)


def render(project, folder, output, workers=5):
    cache = Cache(folder)
    sections = []
    section_keys = []
    summary = []
    expected = {}
    previews = set()
    offset = 0.0
    for n, section in enumerate(project.sections, 1):
        section_dir = folder / "sections" / f"{n}_{slug(section.name)}"
        clip_dirs = [section_dir / "clips" / f"{k}_{slug(clip.name or 'clip')}"
                     for k, clip in enumerate(section.clips, 1)]
        expected[section_dir] = set(clip_dirs)
        combined, key, report = render_section(cache, section_dir, section, project, offset,
                                               workers, clip_dirs, previews)
        summary.append(report)
        length = section.duration
        sections.append((combined, length))
        section_keys.append(key)
        offset += length

    sections_key = collection_key(folder / "sections", section_keys)
    cache.build(output, signature("project-v3", sections_key), [
        *CONCAT, "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
        "-af", "asetpts=N/SR/TB,apad", "-t", str(offset), *AUDIO_CODEC], playlist(sections))
    cleanup_sections(folder / "sections", expected, previews)
    print(*summary, sep="\n")
