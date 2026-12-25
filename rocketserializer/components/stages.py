import logging

from .._helpers import find_simulation

logger = logging.getLogger(__name__)

STAGE_TAGS = ["stage", "parallelstage"]


def find_stages(bs):
    """Find the tags of all the stages, which are numbered in this order."""
    # the "stage" tags of the motor configurations are outside the subcomponents
    subcomponents = bs.find("rocket").find("subcomponents")
    return subcomponents.find_all(STAGE_TAGS) if subcomponents else []


def get_separation_time(bs):
    """Get the time of the first stage separation of the simulation.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.

    Returns
    -------
    float or None
        The time in seconds, or None if no stage separates during the flight.
    """
    times = get_event_times(bs, "stageseparation")
    return min(times) if times else None


def has_burnout_after_separation(bs):
    """Whether a motor is still burning after a stage separates. This is the case
    of the rockets with more than one powered stage, which are not supported.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.

    Returns
    -------
    bool
    """
    separation_time = get_separation_time(bs)
    if separation_time is None:
        return False
    return any(time > separation_time for time in get_event_times(bs, "burnout"))


def search_simulated_motors(bs):
    """Search for the motors that are used in the simulation.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.

    Returns
    -------
    list
        The "motor" tags of the simulated configuration, except the ones that are
        in an inactive stage.
    """
    config_id = find_simulation(bs).find("configid")
    if config_id is None:
        return []
    config = {"configid": config_id.text.strip()}

    inactive_stages = []
    configuration = bs.find("motorconfiguration", attrs=config)
    if configuration is not None:
        stages = find_stages(bs)
        inactive_stages = [
            stages[int(tag["number"])]
            for tag in configuration.find_all("stage", attrs={"active": "false"})
        ]
    return [
        motor
        for motor in bs.find_all("motor", attrs=config)
        if not any(motor.find_parent(STAGE_TAGS) is s for s in inactive_stages)
    ]


def refuse_more_than_one_powered_stage(bs):
    """Raise an error if the rocket has more than one powered stage.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.

    Raises
    ------
    ValueError
        In case more than one stage has a motor, or a motor is still burning
        after a stage separation.
    """
    powered_stages = {
        id(motor.find_parent(STAGE_TAGS)) for motor in search_simulated_motors(bs)
    }
    if len(powered_stages) > 1 or has_burnout_after_separation(bs):
        message = (
            "The rocket has more than one powered stage, or a stage that separates "
            "before the motor burnout.\n"
            "RocketSerializer only supports rockets with a single powered stage.\n"
            "Stages that separate after the motor burnout are accepted."
        )
        logger.error(message)
        raise ValueError(message)


def warn_separation_before_apogee(bs):
    """Warn that the simulations can't be compared if a stage separates before the
    apogee, since the notebook flies the complete rocket.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.
    """
    separation_time = get_separation_time(bs)
    apogee_time = min(get_event_times(bs, "apogee"), default=None)
    if None in (separation_time, apogee_time) or separation_time >= apogee_time:
        return
    logger.warning(
        "A stage separates at %.3f s, before the apogee at %.3f s. The notebook "
        "flies the complete rocket, so its apogee will differ from OpenRocket's.",
        separation_time,
        apogee_time,
    )


def select_datapoints_before_separation(bs, datapoints, time_vector):
    """Select the datapoints in which the rocket is still complete. When a stage
    separates it takes its motor along, and that is not propellant being burned.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.
    datapoints : list
        The datapoints of the simulation.
    time_vector : list
        The time of each datapoint, in seconds.

    Returns
    -------
    list
        The first datapoints, so their indices are the same as in the original list.
    """
    separation_time = get_separation_time(bs)
    if separation_time is None:
        return datapoints
    for idx, time in enumerate(time_vector):
        if time >= separation_time:
            logger.info("A stage separates at %.3f s", separation_time)
            return datapoints[:idx]
    return datapoints


def get_stage_separation_times(bs):
    """Get when each stage separates from the first one, whose flight is the one
    extracted.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.

    Returns
    -------
    list
        The time in seconds for each stage, in the order they appear in the
        rocket, or None for the stages that stay with the first one.
    """
    stages = find_stages(bs)
    times = [None] * len(stages)
    for idx, time in _find_separations(bs, stages):
        # a stage takes the ones below it along, but a parallel stage does not
        last = len(stages) if stages[idx].name == "stage" else idx + 1
        times[idx:last] = [time if t is None else t for t in times[idx:last]]
    return times


def _find_separations(bs, stages):
    """Find the index of the stage and the time of each separation, sorted by time."""
    events = bs.find("databranch").find_all("event", attrs={"type": "stageseparation"})
    events.sort(key=lambda event: float(event["time"]))
    times = [float(event["time"]) for event in events]

    # OpenRocket 23.09 saves the id of the stage in the event
    ids = [_get_child_text(stage, "id") for stage in stages]
    sources = [event.get("source") for event in events]
    if all(source is not None and source in ids for source in sources):
        return [(ids.index(source), time) for source, time in zip(sources, times)]

    # the older versions only name the databranch of a separated stage after it
    branches = find_simulation(bs).find_all("databranch")[1:]
    names = [branch.get("name") for branch in branches]
    separated = [
        idx
        for idx, stage in enumerate(stages)
        if idx > 0
        and _get_child_text(stage, "name") in names
        and _get_separation_event(bs, stage) != "never"
    ]
    if len(separated) > len(times):
        logger.warning(
            "It is not clear which stages separate, since some have the same name. "
            "Rename them and run the simulation again to get the right parachutes."
        )
    # the stages separate from the bottom to the top
    return list(zip(reversed(separated), times))


def _get_separation_event(bs, stage):
    """Get the separation event of a stage in the simulated configuration."""
    config_id = _get_child_text(find_simulation(bs), "configid")
    configuration = stage.find(
        "separationconfiguration", attrs={"configid": config_id}, recursive=False
    )
    return _get_child_text(configuration or stage, "separationevent")


def _get_child_text(tag, name):
    child = tag.find(name, recursive=False)
    return None if child is None else child.text.strip()


def get_event_times(bs, event_type):
    """Get the times of all the events of a type, in seconds."""
    # only the first databranch is used, as in the rest of the extraction
    events = bs.find("databranch").find_all("event", attrs={"type": event_type})
    return [float(event["time"]) for event in events]
