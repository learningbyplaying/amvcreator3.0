from .filmstrip import filmstrip
from .orbit import orbit
from .stairs import stairs
from .vapor import vapor
from .rain import rain
from .explosion import explosion
from .tunnel import tunnel
from .scattered_cards import scattered_cards
from .spiral import spiral
from .constellation import constellation
from .carousel import carousel
from .gravity import gravity
from .random_scatter import scatter

STYLES = {fn.__name__: fn for fn in (
    filmstrip, orbit, stairs, vapor, rain, explosion,
    tunnel, scattered_cards, spiral, constellation, carousel, gravity,
)}
STYLES["random"] = scatter
