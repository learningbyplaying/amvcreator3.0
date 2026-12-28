from .model import Pose


def carousel(e):
    a = f"(.54*T-{e.index}*PI/2)"
    return Pose(f".5+.30*sin({a})", f".5+.25*cos({a})",
                f".74+.17*cos({a})", frame="edge")
