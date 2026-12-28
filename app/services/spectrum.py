"""Centred Hann-window FFT and adaptive levels for a music clip."""
from array import array
from cmath import exp
from math import cos, log1p, tau
import subprocess

RATE = 24000
FPS = 30
N = 2048
BANDS = 64


def analyse(inputs, length, *, with_samples=False):
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", *inputs, "-map", "0:a:0", "-ac", "1",
        "-ar", str(RATE), "-f", "f32le", "-"])
    samples = array("f", raw)
    if not samples:
        raise ValueError("No hay audio en el intervalo del visualizador")
    count = round(length * FPS)
    samples = array("f", [0]) * (N // 2) + samples + array("f", [0]) * N
    order = [int(f"{i:011b}"[::-1], 2) for i in range(N)]
    window = [.5 - .5 * cos(tau * i / N) for i in range(N)]
    stages = [[exp(-1j * tau * j / size) for j in range(size // 2)]
              for size in (2**k for k in range(1, N.bit_length()))]
    edges = [round(3 * 300**(j / BANDS)) for j in range(BANDS + 1)]
    rows = []
    for frame in range(count):
        offset = round((frame + .5) * RATE / FPS)
        values = [samples[offset+i] * window[i] if offset+i < len(samples) else 0 for i in order]
        for roots in stages:
            half = len(roots)
            for base in range(0, N, 2 * half):
                for j, root in enumerate(roots):
                    a = base + j
                    b = a + half
                    v = values[b] * root
                    values[a], values[b] = values[a] + v, values[a] - v
        power = [abs(v) / N for v in values[:N//2]]
        rows.append([log1p(500 * max(power[a:max(a+1, b)]))
                     for a, b in zip(edges, edges[1:])])

    peaks = [max(.55, sorted(col)[int(.96 * count)]) for col in zip(*rows)]
    levels = [0.] * BANDS
    for frame, row in enumerate(rows):
        for i, value in enumerate(row):
            strength = min(1., value / peaks[i]) ** 1.6
            levels[i] = max(levels[i] * .81, .78 * strength + .22 * levels[i])
        if with_samples:
            first = round((frame + .5) * RATE / FPS) + N//2 - 600
            block = samples[first:first+1200]
            block.extend([0.] * (1200-len(block)))
            yield levels.copy(), block
        else:
            yield levels.copy()
