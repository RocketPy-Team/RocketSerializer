import importlib
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
from bs4 import BeautifulSoup

from rocketserializer import ork_extractor
from rocketserializer._helpers import parse_ork_file
from rocketserializer.components.stages import (
    has_burnout_after_separation,
    select_datapoints_before_separation,
)

# the package exports a function with the same name as the module
extractor = importlib.import_module("rocketserializer.ork_extractor")

EXAMPLES_DIR = Path(__file__).resolve().parents[2] / "examples"


def make_simulation(**event_times):
    events = "".join(
        f'<event time="{time}" type="{name}"/>' for name, time in event_times.items()
    )
    return BeautifulSoup(f"<databranch>{events}</databranch>", features="xml")


@pytest.mark.parametrize(
    "event_times, expected",
    [
        ({"burnout": 5}, False),
        ({"burnout": 5, "stageseparation": 30}, False),
        ({"burnout": 5, "stageseparation": 5}, False),
        ({"burnout": 12, "stageseparation": 5}, True),
    ],
)
def test_burnout_after_separation(event_times, expected):
    assert has_burnout_after_separation(make_simulation(**event_times)) is expected


@pytest.mark.parametrize(
    "event_times, expected",
    [
        ({"burnout": 1}, ["a", "b", "c", "d"]),
        ({"burnout": 1, "stageseparation": 2}, ["a", "b"]),
        ({"burnout": 1, "stageseparation": 9}, ["a", "b", "c", "d"]),
    ],
)
def test_select_datapoints_before_separation(event_times, expected):
    selected = select_datapoints_before_separation(
        make_simulation(**event_times), ["a", "b", "c", "d"], [0, 1, 2, 3]
    )
    assert selected == expected


def test_two_powered_stages_are_refused(tmp_path):
    ork_file = EXAMPLES_DIR / "Anonymous--Beta" / "rocket.ork"
    bs, _ = parse_ork_file(ork_file)
    with pytest.raises(ValueError, match="single powered stage"):
        ork_extractor(bs, str(ork_file), str(tmp_path), ork=None)


def test_datapoints_after_the_separation_are_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(extractor, "process_elements_position", lambda *_, **__: {})
    ork_file = EXAMPLES_DIR / "ProjetoJupiter--Valetudo--2019" / "rocket.ork"
    bs, datapoints = parse_ork_file(ork_file)
    branch = bs.find("databranch")
    labels = branch["types"].split(",")

    # separate between the burnout and the apogee
    times = {event["type"]: float(event["time"]) for event in bs.find_all("event")}
    separation = (times["burnout"] + times["apogee"]) / 2
    branch.append(bs.new_tag("event", time=str(separation), type="stageseparation"))
    for datapoint in datapoints:
        values = datapoint.text.split(",")
        if float(values[0]) >= separation:
            values[labels.index("Axial drag coefficient")] = "99"
            values[labels.index("Stability margin calibers")] = "-99"
            datapoint.string = ",".join(values)

    ork = MagicMock()
    ork.getRocket().getChildCount.return_value = 0
    settings = ork_extractor(bs, str(ork_file), str(tmp_path), ork=ork)

    drag_curve = np.loadtxt(settings["rocket"]["drag_curve"], delimiter=",")
    assert drag_curve[:, 1].max() < 99
    assert settings["stored_results"]["min_stability_margin"] > -99
