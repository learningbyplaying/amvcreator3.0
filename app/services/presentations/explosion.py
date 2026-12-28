from math import cos, sin, pi
from .model import Pose


def explosion(e):
    a = (e.slot+.5)*pi/2+e.group*.65
    return Pose(f".5+{.53*cos(a)}*(1-pow(1-P,3))",
                f".5+{.53*sin(a)}*(1-pow(1-P,3))",
                ".35+.64*min(1,5*P)", angle=.17*sin(a), fade=.12)
