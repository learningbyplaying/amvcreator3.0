from .model import Pose


def stairs(e):
    # The first tread is at bottom left. Land with a short upward step.
    x = .15 + .233 * e.slot
    y = .82 - .213 * e.slot
    return Pose(x, f"{y}+0.11*pow(1-min(1,P*4),3)", .71, frame="edge")
