"""Audio-driven light trails, polar spectrum and particle field."""
import ctypes as ct
from math import cos, sin, tau, pi
from random import Random
import subprocess

from .ffmpeg import VIDEO, AUDIO_CODEC
from .signature import signature, media_key
from .spectrum import analyse, FPS
from .visualizer_styles import STYLES

W, H = 1280, 720


class Canvas:
    """Small binding to the Cairo runtime shipped with the Linux image."""
    def __init__(self):
        lib = ct.CDLL("libcairo.so.2")
        ptr, number, integer = ct.c_void_p, ct.c_double, ct.c_int

        def bind(name, result, *args):
            fn = getattr(lib, "cairo_" + name)
            fn.argtypes, fn.restype = args, result
            return fn

        self.buffer = ct.create_string_buffer(W * H * 4)
        self.surface = bind("image_surface_create_for_data", ptr, ptr, integer, integer, integer, integer)(
            self.buffer, 1, W, H, 4 * W)
        self.ctx = bind("create", ptr, ptr)(self.surface)
        self.destroy = bind("destroy", None, ptr)
        self.finish = bind("surface_destroy", None, ptr)
        self.flush = bind("surface_flush", None, ptr)
        for name, count in (("move_to", 2), ("line_to", 2), ("set_source_rgba", 4),
                            ("set_line_width", 1), ("arc", 5), ("stroke", 0), ("paint", 0)):
            fn = bind(name, None, ptr, *([number] * count))
            setattr(self, name, lambda *args, f=fn: f(self.ctx, *args))
        bind("translate", None, ptr, number, number)(self.ctx, W/2, H/2)
        bind("set_line_cap", None, ptr, integer)(self.ctx, 1)

    def close(self):
        self.destroy(self.ctx)
        self.finish(self.surface)

    def ink(self, rgb, alpha, width):
        self.set_source_rgba(*rgb, alpha)
        self.set_line_width(width)
        self.stroke()


ICE = (.46, 1, 1)
BLUE = (.03, .48, 1)
ROSE = (1, .17, .46)
GOLD = (1, .71, .35)


def draw(c, levels, t, stars):
    bass = sum(levels[:19])/19
    middle = max(levels[19:42])
    high = sum(levels[42:])/22
    r = 126 + 42*bass
    c.set_source_rgba(.006, .012, .038, 1)
    c.paint()
    for x, y, speed, phase in stars:
        light = (.5 + .5*sin(phase + t*speed)) * (.32 + high)
        px, py = (x + 5*t*speed) % W - W/2, (y - t*speed*2) % H - H/2
        c.move_to(px, py)
        c.line_to(px+.4, py)
        c.ink(ICE if x < 640 else GOLD, light, .4 + speed*.42)

    # A folded ribbon on each side connects the ring to the stereo field.
    for side, color in ((-1, BLUE), (1, ROSE)):
        for strand in range(23):
            p = strand / 22
            for j in range(151):
                u = j/150
                x = r + (650-r)*u
                y = sin(pi*u) * (65+90*middle) * sin(7*u - 1.7*t + p*2.7 + side)
                y += (p-.5)*95*sin(11*u+1.5*t)*u + 32*sin(4*u+t)*u
                y += levels[min(63, int(64*u))]*sin(pi*p)*38*sin(pi*u)
                (c.line_to if j else c.move_to)(side*x, side*y)
            c.ink(color if strand % 6 else ICE, .12 + .25*p**6, .9)

    for k in range(12):
        for j in range(241):
            a = tau*j/240
            d = r - 8 + 10*sin(3*a + t*2 + k*.24) + (4+middle*11)*cos(5*a-t+k*.17)
            (c.line_to if j else c.move_to)(d*cos(a), d*sin(a))
        c.ink(BLUE if k < 8 else ICE, .25, 1.15)
    for i in range(256):
        a = tau*i/256 - pi/2
        v = (i if i < 128 else 256-i)/2
        j = min(62, int(v))
        strength = levels[j] + (levels[j+1]-levels[j])*min(1, v-j)
        x, y = cos(a), sin(a)
        end = r + 21 + 92*strength
        color = tuple(left + (right-left)*(x+1)/2 for left, right in zip(ICE, ROSE))
        c.move_to(x*(r+19), y*(r+19))
        c.line_to(x*end, y*end)
        c.ink(color, .48+.52*strength, 2.2)
        c.move_to(x*(end+5), y*(end+5))
        c.line_to(x*(end+6), y*(end+6))
        c.ink(GOLD, .2+.8*strength, 1.6)
    for radius, color, width in ((r+14, ICE, 1.6), (r-34, BLUE, 1), (r-38, ICE, .45)):
        c.arc(0, 0, radius, 0, tau)
        c.ink(color, .8, width)
    # Rotating light filaments in the centre.
    for k in range(32):
        angle = k*pi/32 + t*.55
        for j in range(81):
            a = tau*j/80
            x = (42+middle*28)*cos(a)
            y = (9+23*sin(k*.21+t))*sin(a)
            (c.line_to if j else c.move_to)(x*cos(angle)-y*sin(angle), x*sin(angle)+y*cos(angle))
        c.ink(ICE if k%3 else GOLD, .22+high*.24, 1)
    c.flush(c.surface)


def draw_bars(c, levels):
    c.set_source_rgba(.006, .012, .038, 1)
    c.paint()
    for i, level in enumerate(levels):
        x = (i - (len(levels)-1)/2) * 17
        u = i / (len(levels)-1)
        color = tuple(a + (b-a)*u for a,b in zip(ICE, ROSE))
        height = round(32 * level)
        for j in range(height + 1):
            y = 110 - j * 11
            c.move_to(x-4, y)
            c.line_to(x+4, y)
            c.ink(color, .6 + .4*j/32, 6)
            c.move_to(x-4, 125 + j*6)
            c.line_to(x+4, 125 + j*6)
            c.ink(color, .24*(1-j/32)**2, 3)
        c.move_to(x-4, 96-height*11)
        c.line_to(x+4, 96-height*11)
        c.ink(GOLD, .3 + .7*level, 3)
    c.flush(c.surface)


def write_movie(path, inputs, length, style):
    canvas = Canvas()
    rng = Random(21)
    stars = [(rng.random()*W, rng.random()*H, rng.uniform(.3, 3), rng.random()*tau)
             for _ in range(540)]
    glow = ("[0:v]format=gbrp,split[sharp][b];[b]scale=640:360,gblur=sigma=6,"
            "scale=1280:720,format=gbrp,lutrgb=r=val*2:g=val*2:b=val*2[soft];"
            "[sharp][soft]blend=all_mode=screen,format=gbrp,scale=1920:1080,format=yuv420p[out]")
    cmd = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "pipe:0", *inputs, "-filter_complex", glow,
           "-map", "[out]", "-map", "1:a:0", "-af", "apad", "-t", str(length),
           *VIDEO, *AUDIO_CODEC, "-ar", "48000", str(path)]
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            for n, (levels, samples) in enumerate(analyse(inputs, length, with_samples=True)):
                if style in STYLES:
                    canvas.set_source_rgba(.006, .012, .038, 1)
                    canvas.paint()
                    STYLES[style](canvas, levels, n/FPS, stars, samples)
                    canvas.flush(canvas.surface)
                elif style == "spectrum":
                    draw_bars(canvas, levels)
                else:
                    draw(canvas, levels, n/FPS, stars)
                encoder.stdin.write(canvas.buffer)
        if encoder.returncode:
            raise subprocess.CalledProcessError(encoder.returncode, cmd)
    finally:
        canvas.close()


def render_visualizer(cache, directory, clip, audio, position, filename="fx.mp4"):
    if not audio or position >= audio.duration:
        raise ValueError(f"{clip.name} necesita música en ese tramo de la sección")
    version = {"spectrum": "bars-v1", "circular": "spectrum-v2"}.get(clip.style, clip.style + "-v1")
    key = signature(version, media_key(audio), position, clip.last, VIDEO, AUDIO_CODEC)
    inputs = ["-ss", str(audio.start + position), "-t", str(min(clip.last, audio.duration-position)),
              "-i", audio.path]
    result = cache.build(directory / filename, key, [],
                         writer=lambda path: write_movie(path, inputs, clip.last, clip.style))
    return result, key
