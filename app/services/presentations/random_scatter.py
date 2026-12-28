from .model import Pose


def scatter(e):
    rng = e.rng()
    return Pose(rng.uniform(.21,.79), rng.uniform(.21,.79),
                rng.uniform(.65,1), rng.uniform(-.12,.12), "edge")
