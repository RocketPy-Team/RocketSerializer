import logging

from .._helpers import _dict_to_string, find_simulation

logger = logging.getLogger(__name__)


def search_launch_conditions(bs):
    """Searches the launch conditions in the bs object. Returns a dict with the
    settings.

    Parameters
    ----------
    bs : BeautifulSoup
        The BeautifulSoup object of the open rocket file.

    Returns
    -------
    settings : dict
        A dict containing the settings for the launch conditions.
    """
    settings = {}
    sim = find_simulation(bs)

    launch_rod_length = float(getattr(sim.find("launchrodlength"), "text", "0"))
    launch_rod_angle = float(getattr(sim.find("launchrodangle"), "text", "0"))
    launch_rod_direction = float(getattr(sim.find("launchroddirection"), "text", "0"))
    logger.info(
        "Collected launch conditions: launch rod length, launch rod angle, "
        "launch rod direction."
    )

    settings = {
        "rail_length": launch_rod_length,
        "inclination": 90 - launch_rod_angle,
        "heading": launch_rod_direction,
    }
    logger.info("Exported launch conditions.\n%s", _dict_to_string(settings, indent=23))
    return settings
