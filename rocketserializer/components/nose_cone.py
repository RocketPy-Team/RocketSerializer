import logging

from .._helpers import _dict_to_string
from .open_rocket_wrangler import match_elements

logger = logging.getLogger(__name__)

# OpenRocket shape names that RocketPy calls something else
ROCKETPY_KINDS = {"ellipsoid": "elliptical", "power": "powerseries"}


def find_nosecone_tag(bs):
    """Return the tag used as the nose cone: the first <nosecone> with a length or,
    without one, the first <transition> named "Nosecone". None if there is neither.
    """
    for tag in bs.find_all("nosecone"):
        if float(getattr(tag.find("length"), "text", "0")) > 0:
            return tag
    transitions = [
        tag
        for tag in bs.find_all("transition")
        if getattr(tag.find("name"), "text", "") == "Nosecone"
    ]
    if len(transitions) > 1:
        logger.info("Multiple nosecones found, using only the first one")
    return transitions[0] if transitions else None


def search_nosecone(bs, elements=None, rocket_radius=None, just_radius=False):
    """Search for the nosecone in the bs and return the settings as a dict.

    Parameters
    ----------
    bs : bs4.BeautifulSoup
        The BeautifulSoup object of the .ork file.
    elements : dict
        Dictionary with the elements of the rocket.
    rocket_radius : float
        The radius of the rocket.
    just_radius : bool
        If True, returns only the radius of the nosecone.

    Returns
    -------
    settings : dict
        Dictionary with the settings for the nosecone.
    """
    settings = {}
    nosecone = find_nosecone_tag(bs)
    if nosecone is None:
        logger.info("Could not fetch a nosecone")
        return settings
    is_transition = nosecone.name == "transition"
    name = "nosecone" if is_transition else getattr(nosecone.find("name"), "text", "")

    length = float(getattr(nosecone.find("length"), "text", "0"))
    kind = getattr(nosecone.find("shape"), "text", "")
    base_radius = getattr(nosecone.find("aftradius"), "text", "")
    try:
        base_radius = float(base_radius)
    except ValueError:
        if "auto" in base_radius:
            # TODO: this is a temporary fix, we should look to the next component radius
            base_radius = rocket_radius

    # TODO: this is for specific use in the get_rocket_radius() function, given that the
    # search_nosecone is changed, the get_rocket_radius function must be re-evaluated
    if just_radius:
        return base_radius  # return nosecone radius to the get_rocket_radius function

    def get_position():
        # paired over all the tags of this type, as names can be repeated
        tags = bs.find_all(nosecone.name)
        element_type = "Transition" if is_transition else "NoseCone"
        matched = match_elements(tags, elements, element_type)
        return next(e for tag, e in zip(tags, matched) if tag is nosecone)["position"]

    logger.info("Collected the dimensions of the nosecone: length, shape and position.")

    if kind == "haack":
        logger.info("Nosecone is a haack nosecone, searching for the shape parameter")

        shape_parameter = float(getattr(nosecone.find("shapeparameter"), "text", "0"))
        kind = "Von Karman" if shape_parameter == 0.0 else "lvhaack"
        logger.info("Shape parameter of the nosecone: %s", shape_parameter)
    elif kind == "power":
        shape_parameter = float(getattr(nosecone.find("shapeparameter"), "text", "0"))
        logger.info("Exponent of the power series nosecone: %s", shape_parameter)
    else:
        shape_parameter = None
    kind = ROCKETPY_KINDS.get(kind, kind)

    settings = {
        "name": name,
        "kind": kind,
        "length": length,
        "base_radius": base_radius,
        "position": get_position(),
    }
    if shape_parameter is not None:
        settings["noseShapeParameter"] = shape_parameter

    logger.info("Nosecone setting defined:\n %s", _dict_to_string(settings, indent=23))
    return settings
