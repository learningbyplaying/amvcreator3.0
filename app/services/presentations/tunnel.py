from .model import Pose, glide


def tunnel(e):
    x,y = ((-1,-1),(1,1),(1,-1),(-1,1))[e.slot]
    distance = glide(.05, .24, .38)
    return Pose(f".5+{x}*{distance}", f".5+{y}*{distance}",
                glide(.42, .84, 1.02), frame="edge", fade=.16)
