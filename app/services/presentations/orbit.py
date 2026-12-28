from .model import Pose


def orbit(e):
    a = f"(.32*T+{e.slot}*PI/2)"
    return Pose(f".5+.31*cos({a})", f".5+.31*sin({a})", .74, frame="edge")
