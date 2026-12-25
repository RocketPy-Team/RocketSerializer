from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from rocketserializer import ork_extractor
from rocketserializer._helpers import parse_ork_file
from rocketserializer.components.stages import (
    has_burnout_after_separation,
    select_datapoints_before_separation,
)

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
