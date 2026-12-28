from .model import Pose


def filmstrip(e):
    # All frames travel at the same speed, maintaining the sprocket pitch.
    return Pose(f".88-.44*(T-{e.start/30})", ".5", .68, frame="film", fade=.13)
