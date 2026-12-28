from math import cos, sin, pi
from .model import Pose


def gravity(e):
    a = (e.slot+.5)*pi/2+e.group*.8
    return Pose(f".5+{.39*cos(a)}*(1-P*P)", f".5+{.39*sin(a)}*(1-P*P)",
                ".12+.86*(1-P*P)", angle=.09*sin(a), fade=.18)
