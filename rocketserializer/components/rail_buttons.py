import logging

from .open_rocket_wrangler import match_elements

logger = logging.getLogger(__name__)


def search_rail_buttons(bs, elements: dict) -> dict:
    # names can be repeated, so the angle is searched by element
    angles = {}
    for tag_name, kind in [("launchlug", "LaunchLug"), ("railbutton", "RailButton")]:
        tags = bs.find_all(tag_name)
        for tag, element in zip(tags, match_elements(tags, elements, kind)):
            # rail buttons only have the angleoffset tag
            angle = tag.find("radialdirection") or tag.find("angleoffset")
            angles[id(element)] = float(getattr(angle, "text", "0"))

    # side by side lugs count as one, since a pair needs two different positions
    lugs_by_position = {}
    for value in elements.values():
        if value["type"] in ["LaunchLug", "RailButton"]:
            for i in range(value.get("instance_count", 1)):
                position = value["position"] + i * value.get("instance_separation", 0)
                lugs_by_position.setdefault(
                    position,
                    {
                        **value,
                        "position": position,
                        "angle": angles.get(id(value), 0.0),
                    },
                )
    lugs_elements = list(lugs_by_position.values())

    if len(lugs_elements) < 2 or not lugs_elements:
        logger.info("Could not fetch a pair of rail buttons")
        return {}

    lugs_elements.sort(key=lambda x: x["position"])
    # We only need the 2 buttons closest to the nozzle.
    lugs_elements = lugs_elements[-2:]

    upper_position = lugs_elements[0]["position"]
    lower_position = lugs_elements[1]["position"]
    name = str(lugs_elements[0]["name"])

    return {
        "name": str(name),
        "upper_position": upper_position,
        "lower_position": lower_position,
        "distance": lower_position - upper_position,
        "angular_position": lugs_elements[0]["angle"],
    }
