from .model import Pose


def spiral(e):
    a = f"(1.2*P-{e.index}*PI/2)"
    return Pose(f".5+(.18+.14*P)*cos({a})", f".5+(.18+.14*P)*sin({a})",
                ".55+.23*P", fade=.14)
