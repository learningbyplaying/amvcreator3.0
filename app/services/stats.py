import json
import subprocess


def section_stats(directory, has_audio):
    sidecar = directory / "combined.signature.json"
    info = json.loads(sidecar.read_text())
    if "stats" in info:
        return info["stats"]

    video = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=duration", "-of", "csv=p=0", str(directory / "combined.mp4")]))
    audio = None
    if has_audio:
        # Count decoded samples to exclude MP3 encoder delay and padding.
        probe = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
            "stream=sample_rate:frame=nb_samples", "-of", "json", str(directory / "audio.mp3")]))
        audio = sum(f["nb_samples"] for f in probe["frames"]) / int(probe["streams"][0]["sample_rate"])
    delta = round(audio - video, 3) if has_audio else None
    stats = {
        "audio_seconds": round(audio, 3) if has_audio else None,
        "combined_video_seconds": round(video, 3),
        "video_missing_seconds": max(0, delta) if has_audio else None,
        "video_excess_seconds": max(0, -delta) if has_audio else None,
    }
    info["stats"] = stats
    sidecar.write_text(json.dumps(info, indent=2))
    return stats


def describe(name, stats):
    missing, excess = stats["video_missing_seconds"], stats["video_excess_seconds"]
    adjustment = "sin música" if missing is None else "ajustado"
    if missing:
        adjustment = f"faltan {missing:g} s de vídeo"
    elif excess:
        adjustment = f"sobran {excess:g} s de vídeo"
    music_time = "-" if missing is None else f"{stats['audio_seconds']:g} s"
    return (f"{name} | audio {music_time} | "
                   f"vídeo {stats['combined_video_seconds']:g} s | {adjustment}")
