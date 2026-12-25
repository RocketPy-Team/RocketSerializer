import logging

from .._helpers import _dict_to_string, find_simulation

logger = logging.getLogger(__name__)


def search_environment(bs):
    """Searches the launch conditions in the bs object. Returns a dict with the
    settings.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.

    Returns
    -------
    settings : dict
        A dict containing the settings for the launch conditions. The keys are:
        "latitude", "longitude", "elevation", "wind_average", "wind_turbulence",
        "geodetic_method", "base_temperature" and "base_pressure".
    """
    settings = {}
    sim = find_simulation(bs)

    latitude = float(getattr(sim.find("launchlatitude"), "text", "0"))
    longitude = float(getattr(sim.find("launchlongitude"), "text", "0"))
    elevation = float(getattr(sim.find("launchaltitude"), "text", "0"))
    wind_average = float(getattr(sim.find("windaverage"), "text", "0"))
    wind_turbulence = float(getattr(sim.find("windturbulence"), "text", "0"))
    geodetic_method = getattr(sim.find("geodeticmethod"), "text", "")
    logger.info(
        "Collected first environment settings: latitude, "
        + "longitude, elevation, wind_average, wind_turbulence, geodetic_method"
    )
    try:
        base_temperature = float(sim.find("basetemperature").text)
        logger.info(
            "The base temperature was found in the .ork file. It is %f K.",
            base_temperature,
        )
    except AttributeError:
        logger.warning(
            "No base temperature was found in the .ork file. "
            + "The base temperature will be set to None."
        )
        base_temperature = None
    try:
        base_pressure = float(sim.find("basepressure").text)
        logger.info(
            "The base pressure was found in the .ork file. It is %f Pa.",
            base_pressure,
        )
    except AttributeError:
        logger.warning(
            "No base pressure was found in the .ork file. "
            + "The base pressure will be set to None."
        )
        base_pressure = None
    date = None

    settings = {
        "latitude": latitude,
        "longitude": longitude,
        "elevation": elevation,
        "wind_average": wind_average,
        "wind_turbulence": wind_turbulence,
        "geodetic_method": geodetic_method,
        "base_temperature": base_temperature,
        "base_pressure": base_pressure,
        "date": date,
    }
    logger.info(
        "Successfully extracted all the environment settings.\n %s",
        _dict_to_string(settings, indent=23),
    )
    return settings
