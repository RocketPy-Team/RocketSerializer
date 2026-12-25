import shutil
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from click.testing import CliRunner

from rocketserializer.cli import ork2json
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


@pytest.mark.parametrize(
    "example, error, message",
    [
        ("Anonymous--Beta", ValueError, "single powered stage"),
        # accepted by this check, so it only stops at the missing .jar file
        ("Anonymous--Delta", FileNotFoundError, "missing.jar"),
    ],
)
def test_cli_only_refuses_more_than_one_powered_stage(
    example, error, message, tmp_path
):
    ork_file = tmp_path / "rocket.ork"
    shutil.copy(EXAMPLES_DIR / example / "rocket.ork", ork_file)
    result = CliRunner().invoke(
        ork2json,
        ["--filepath", str(ork_file), "--ork_jar", str(tmp_path / "missing.jar")],
    )
    assert isinstance(result.exception, error)
    assert message in str(result.exception)
