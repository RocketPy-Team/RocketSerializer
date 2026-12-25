import logging

import jpype

logger = logging.getLogger(__name__)


def is_sub_component(ork):
    """Determines whether the given object `ork` is a sub-component of another
    object in a hierarchical structure.

    Parameters:
    -----------
    ork: net.sf.openrocket.rocketcomponent
        The object to be checked.

    Returns:
    --------
    bool
        True if `ork` is a sub-component (at least two levels below the root
        object), False otherwise.
    """
    level = 0
    root = ork.getRoot()
    while ork != root:
        ork = ork.getParent()
        level += 1
    return level > 1


def parent_is_a_stage(ork) -> bool:
    # Verify if the parent of the object is a Stage or not.
    try:
        parent = ork.getParent()
    except AttributeError:
        return False

    return parent.getClass().getSimpleName() in ["Stage", "AxialStage"]


def calculate_distance_to_the_nose_tip(ork, top_position: float):
    # NOTE: Always considering the nose tip as the reference point, it's the 0.

    if ork.getClass().getSimpleName() in ["Rocket"]:
        return 0

    if is_sub_component(ork) is True:
        if hasattr(ork, "getPositionValue"):
            # OpenRocket 15.03: that value is relative to the top, middle or bottom
            # of the parent, so ask OpenRocket for the absolute position instead.
            origin = jpype.JClass("net.sf.openrocket.util.Coordinate").NUL
            distance_to_nose = ork.toAbsolute(origin)[0].x
        elif parent_is_a_stage(ork):
            distance_to_nose = top_position
        else:
            distance_to_nose = top_position + ork.getPosition().x
    else:
        distance_to_nose = top_position + ork.getLength()
    return float(distance_to_nose)


def process_elements_position(
    ork, elements, center_of_dry_mass, rocket_mass, top_position=0
):
    if ork.getClass().getSimpleName() in ["Parachute", "MassComponent"]:
        # These classes are irrelevant for our work
        return elements

    element = {
        "type": str(ork.getClass().getSimpleName()),
        "name": str(ork.getName()),
        "length": float(ork.getLength()),
        "position": calculate_distance_to_the_nose_tip(ork, top_position),
    }
    # A single lug or button can be repeated along the tube (not in OpenRocket 15.03)
    if element["type"] in ["LaunchLug", "RailButton"] and hasattr(
        ork, "getInstanceSeparation"
    ):
        element["instance_count"] = int(ork.getInstanceCount())
        element["instance_separation"] = float(ork.getInstanceSeparation())
    logger.info(
        "Starting to process element '%s' of type '%s'",
        ork.getName(),
        ork.getClass().getSimpleName(),
    )
    unique_id = hash(frozenset(element.items()))
    elements[unique_id] = element

    # The children of a rocket or stage are stacked one after the other. All the
    # others are placed relative to the front of their own parent.
    children_are_stacked = element["type"] in ["Rocket", "Stage", "AxialStage"]
    if not children_are_stacked:
        top_position = element["position"]

    i = 0

    while True:
        if i >= ork.getChildCount():
            logger.info("No more children for '%s'", ork.getName())
            break

        try:
            child = ork.getChild(i)
            new_elements = process_elements_position(
                child, {}, center_of_dry_mass, rocket_mass, top_position
            )
            elements.update(new_elements)
            logger.info("Child '%s' processed", child.getName())

            if children_are_stacked:
                top_position += child.getLength()

            i += 1
            logger.info("Moving to the next child")

        except Exception:
            logger.error("Error while processing the children of '%s'", ork.getName())
            raise

    logger.info("Finished processing '%s'", ork.getName())
    return elements
