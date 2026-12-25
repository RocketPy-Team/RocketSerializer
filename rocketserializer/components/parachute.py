import logging

import numpy as np

from .._helpers import _dict_to_string
from .stages import (
    STAGE_TAGS,
    find_stages,
    get_event_times,
    get_stage_separation_times,
    search_simulated_motors,
)

logger = logging.getLogger(__name__)


def search_parachutes(bs):
    """Search for the parachutes in the bs and return the settings as a dict.

    Parameters
    ----------
    bs : bs4.BeautifulSoup
        The BeautifulSoup object of the .ork file.

    Returns
    -------
    settings : dict
        A dict containing the settings for the parachutes. The keys are integers
        and the values are dicts containing the settings for each parachute.
        The keys of the parachute dicts are: "name", "cd", "cds", "area",
        "deploy_event", "deploy_delay", "deploy_altitude" and "deploy_time".
        The last one is the time of the flight in which the parachute opens, only
        for the events that are neither at the apogee nor at an altitude. It is
        None if the event does not happen.
    """
    parachutes = []

    chutes = bs.find_all("parachute")
    logger.info("A total of %d parachutes were detected", len(chutes))

    for idx, chute in enumerate(chutes):
        logger.info("Starting to collect the settings of the parachute number %d", idx)
        name = getattr(chute.find("name"), "text", "")

        # parachute settings
        cd = (
            "auto"
            if "auto" in getattr(chute.find("cd"), "text", "")
            else float(getattr(chute.find("cd"), "text", "0"))
        )
        cd = search_cd_chute_if_auto(chute) if cd == "auto" else cd
        area = np.pi * float(getattr(chute.find("diameter"), "text", "0")) ** 2 / 4
        cds = cd * area
        logger.info("Parachute '%s' has a drag coefficient of %f", name, cd)

        # deployment settings
        deploy_event = getattr(chute.find("deployevent"), "text", "")
        deploy_delay = float(getattr(chute.find("deploydelay"), "text", "0"))
        deploy_altitude = (
            float(getattr(chute.find("deployaltitude"), "text", "0"))
            if deploy_event == "altitude"
            else None
        )
        logger.info("Parachute '%s' will deploy at %s", name, deploy_event)

        setting = {
            "name": name,
            "cd": cd,
            "cds": cds,
            "area": area,
            "deploy_event": deploy_event,
            "deploy_delay": deploy_delay,
            "deploy_altitude": deploy_altitude,
            "deploy_time": None,
        }
        if deploy_event not in ["apogee", "altitude"]:
            setting["deploy_time"] = get_deploy_time(bs, chute, setting)
        parachutes.append((chute, setting))

        logger.info(
            "The Parachute number %d had its settings defined:\n%s",
            idx,
            _dict_to_string(setting, indent=23),
        )
    logger.info("All parachutes settings were collected")
    return dict(enumerate(_ignore_separated_parachutes(bs, parachutes)))


def get_deploy_time(bs, chute, setting):
    """Get when a parachute opens in the simulation, including the delay.

    Parameters
    ----------
    bs : bs4.BeautifulSoup
        The BeautifulSoup object of the .ork file.
    chute : bs4.Tag
        The "parachute" tag.
    setting : dict
        The settings of the parachute.

    Returns
    -------
    float or None
        The time in seconds, or None if the deploy event does not happen.
    """
    event = setting["deploy_event"]
    times = []
    if event in ["launch", "apogee"]:
        times = get_event_times(bs, event)
    elif event == "altitude":
        times = _get_altitude_times(bs, setting["deploy_altitude"])
    elif event == "ejection":
        # only the motors in the same stage as the parachute can eject it
        motors = search_simulated_motors(bs)
        stage = chute.find_parent(STAGE_TAGS)
        if any(motor.find_parent(STAGE_TAGS) is stage for motor in motors):
            times = get_event_times(bs, "ejectioncharge")
    elif event == "lowerstageseparation":
        separation_times = get_stage_separation_times(bs)
        stage = _get_stage_index(bs, chute)
        if stage is not None and stage + 1 < len(separation_times):
            own, lower = separation_times[stage : stage + 2]
            # when both have the same time they separate together
            times = [lower] if lower not in [None, own] else []
    return min(times) + setting["deploy_delay"] if times else None


def _get_altitude_times(bs, altitude):
    branch = bs.find("databranch")
    column = branch["types"].split(",").index("Altitude")
    points = [point.text.split(",") for point in branch.find_all("datapoint")]
    apogee = min(get_event_times(bs, "apogee"), default=np.inf)
    return [
        float(point[0])
        for point in points
        if float(point[0]) >= apogee and float(point[column]) <= altitude
    ]


def _get_stage_index(bs, chute):
    stage = chute.find_parent(STAGE_TAGS)
    indices = [idx for idx, tag in enumerate(find_stages(bs)) if tag is stage]
    return indices[0] if indices else None


def _ignore_separated_parachutes(bs, parachutes):
    """Ignore the parachutes that leave with a separated stage, except the ones
    that slow the whole rocket down before that."""
    separation_times = get_stage_separation_times(bs)
    if not any(separation_times):
        return [setting for _, setting in parachutes]

    separations = []
    for chute, _ in parachutes:
        stage = _get_stage_index(bs, chute)
        separations.append(None if stage is None else separation_times[stage])
    times = [get_deploy_time(bs, chute, setting) for chute, setting in parachutes]
    remaining_times = [
        time
        for time, separation in zip(times, separations)
        if separation is None and time is not None
    ]

    selected = []
    for (_, setting), time, separation in zip(parachutes, times, separations):
        if separation is not None and (
            time is None
            or time >= separation
            or any(other <= time for other in remaining_times)
        ):
            logger.warning(
                "The parachute '%s' was ignored, since its stage separates at %.3f s",
                setting["name"],
                separation,
            )
            continue
        selected.append(setting)
    return selected


def search_cd_chute_if_auto(bs):
    # if the parachute cd is set to "auto", OpenRocket defaults to 0.75 (flat)
    # or 1.5 (dome). Since we cannot easily deduce the type, 0.75 is the
    # most common standard parachute CD in OR.
    logger.warning(
        "cd auto: the cd is set to 0.75 for parachute %s",
        getattr(bs.find("name"), "text", "Unknown"),
    )
    return 0.75
