from .model import Pose


def scattered_cards(e):
    rng = e.rng()
    x,y = ((.32,.32),(.68,.65),(.64,.29),(.34,.7))[e.slot]
    return Pose(x+rng.uniform(-.05,.05), f"{y}-.29*pow(1-min(1,P*4),3)",
                ".99+.4*pow(1-min(1,P*4),3)", rng.choice([-1,1])*rng.uniform(.08,.26),
                "photo")
