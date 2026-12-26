import subprocess

AUDIO_CODEC = ["-c:a", "libmp3lame", "-b:a", "192k", "-ac", "2"]
VIDEO = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"]
CONCAT = ["-copyts", "-protocol_whitelist", "file,pipe", "-f", "concat", "-safe", "0", "-i", "pipe:0"]


def playlist(parts):
    return "".join(f"file 'file:{path}'\ninpoint 0\nduration {length:.9f}\n"
                   for path, length in parts).encode()


def tempo(speed):
    steps = []
    while speed > 2:
        steps.append("atempo=2")
        speed /= 2
    while speed < 0.5:
        steps.append("atempo=0.5")
        speed *= 2
    return ",".join([*steps, f"atempo={speed}"])


def encode(args, output, playlist):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *args,
                    str(output)], input=playlist, check=True)
