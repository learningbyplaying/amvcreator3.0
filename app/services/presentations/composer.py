import re

from . import STYLES
from .model import Event


def expression(value, event, local=False):
    elapsed = "n" if local else f"(n-{event.start})"
    frame = f"(n+{event.start})" if local else "n"
    length = event.motion_frames or event.stop-event.start
    tokens = {"P": f"({elapsed}/{max(1, length-1)})", "T": f"({frame}/30)"}
    return re.sub(r"\b[PT]\b", lambda m: tokens[m[0]], str(value))


def decorate(pose, event):
    effects = ["format=yuva420p"]
    if pose.frame == "film":
        effects += ["drawbox=h=ih*.1:color=black:t=fill",
                    "drawbox=y=ih*.9:h=ih*.1:color=black:t=fill",
                    "drawgrid=w=iw/14:h=ih:t=2:c=white@0.28"]
    elif pose.frame == "photo":
        effects += ["pad=iw*1.06:ih*1.2:ow*.03:oh*.04:white"]
    elif pose.frame in ("edge", "star"):
        color = "0xffdf93" if pose.frame == "star" else "white@0.72"
        effects.append(f"drawbox=c={color}:t=2")
    if pose.angle:
        effects.append(f"rotate={pose.angle}:ow=ceil(rotw({pose.angle})/2)*2:"
                       f"oh=ceil(roth({pose.angle})/2)*2:c=none")
    length = event.stop-event.start
    fade = min(round(pose.fade*length), (length-1)//2)
    if fade:
        effects += [f"fade=in:0:{fade}:alpha=1", f"fade=out:{length-fade}:{fade}:alpha=1"]
    if isinstance(pose.size, str):
        size = expression(pose.size, event, local=True)
        effects.append(f"scale=w='max(2,trunc(iw*({size})/2)*2)':h=-2:eval=frame")
    return ",".join(effects)


def layers(directory, beat, flashes, args, filters):
    if not flashes:
        return "base"
    args.extend(["-filter_complex_threads", "2"])
    refs = "".join(f"[ref{k}]" for k in range(len(flashes)))
    filters.append(f"[base]split={len(flashes)+1}[canvas]{refs}")
    base = "canvas"
    for k, (index, first, stop) in enumerate(flashes):
        # A section boundary cuts off motion without speeding up the last beats.
        frames = round(30*beat.duration) if beat.frecuency is None and beat.duration else None
        event = Event(k, first, stop, beat.seed, beat.scale, frames)
        pose = STYLES[beat.presentation](event)
        path = directory / "beats" / f"{index+1:02d}_beat" / "fx.mp4"
        args.extend(["-threads", "1", "-i", str(path)])
        scale = event.scale * (1 if isinstance(pose.size, str) else pose.size)
        filters.append(
            f"[{k+1}:v:0][ref{k}]scale=rw*{scale}:rh*{scale}:"
            f"force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"fps=30,trim=end_frame={stop-first},{decorate(pose, event)},"
            f"setsar=1,setpts=PTS-STARTPTS+{first}[item{k}]")
        x, y = expression(pose.x, event), expression(pose.y, event)
        filters.append(f"[{base}][item{k}]overlay=x='W*({x})-w/2':y='H*({y})-h/2':"
                       f"eof_action=pass:enable='between(n,{first},{stop-1})'[layer{k}]")
        base = f"layer{k}"
    return base
