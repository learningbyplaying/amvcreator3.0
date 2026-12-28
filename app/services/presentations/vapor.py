from .model import Pose, glide


def vapor(e):
    x, y = ((.25,.25),(.74,.32),(.28,.70),(.76,.74))[e.slot]
    return Pose(glide(x-.05, x, x+.05), glide(y+.27, y, y-.27),
                glide(.65, .82, .88), fade=.2)
