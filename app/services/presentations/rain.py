from .model import Pose, glide


def rain(e):
    x, y = ((.24,.68),(.76,.68),(.24,.26),(.76,.26))[e.slot]
    return Pose(x, glide(y-.28, y, y+.28), .83, frame="edge", fade=.16)
