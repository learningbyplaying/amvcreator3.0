from .model import Pose


def constellation(e):
    x,y = ((.18,.36),(.44,.19),(.8,.42),(.53,.79))[e.slot]
    if e.group % 2:
        x,y = 1-x,1-y
    return Pose(x, y, .68, frame="star", fade=.14)
