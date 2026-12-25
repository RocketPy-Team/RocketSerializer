import logging

logger = logging.getLogger(__name__)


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
    times = _get_event_times(bs, "stageseparation")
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
    return any(time > separation_time for time in _get_event_times(bs, "burnout"))


def refuse_more_than_one_powered_stage(bs):
    """Raise an error if the rocket has more than one powered stage.

    Parameters
    ----------
    bs : BeautifulSoup
        BeautifulSoup object of the .ork file.

    Raises
    ------
    ValueError
        In case a motor is still burning after a stage separation.
    """
    if has_burnout_after_separation(bs):
        message = (
            "The rocket has a motor burning after a stage separation.\n"
            "RocketSerializer only supports rockets with a single powered stage.\n"
            "Stages that separate after the motor burnout are fine."
        )
        logger.error(message)
        raise ValueError(message)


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


def _get_event_times(bs, event_type):
    # only the first databranch is used, as in the rest of the extraction
    events = bs.find("databranch").find_all("event", attrs={"type": event_type})
    return [float(event["time"]) for event in events]
