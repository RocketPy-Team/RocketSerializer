import importlib
import logging
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
from bs4 import BeautifulSoup

from rocketserializer import ork_extractor
from rocketserializer._helpers import parse_ork_file
from rocketserializer.components.stages import (
    get_stage_separation_times,
    has_burnout_after_separation,
    refuse_more_than_one_powered_stage,
    select_datapoints_before_separation,
    warn_separation_before_apogee,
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


def make_two_stages(
    booster_config="flown",
    booster_active="true",
    separation='<event time="30" type="stageseparation"/>',
):
    stages = "".join(
        f"""<stage><subcomponents><innertube><motormount>
        <motor configid="{config}"/></motormount></innertube></subcomponents></stage>"""
        for config in ("flown", booster_config)
    )
    return BeautifulSoup(
        f"""<openrocket><rocket>
        <motorconfiguration configid="flown"><stage number="0" active="true"/>
        <stage number="1" active="{booster_active}"/></motorconfiguration>
        <subcomponents>{stages}</subcomponents></rocket>
        <simulation><configid>flown</configid><databranch>
        <event time="2" type="burnout"/><event time="5" type="burnout"/>
        {separation}
        </databranch></simulation></openrocket>""",
        features="xml",
    )


def test_two_stages_powered_before_the_separation_are_refused():
    with pytest.raises(ValueError, match="single powered stage"):
        refuse_more_than_one_powered_stage(make_two_stages())


def test_two_powered_stages_that_never_separate_are_refused():
    with pytest.raises(ValueError, match="single powered stage"):
        refuse_more_than_one_powered_stage(make_two_stages(separation=""))


@pytest.mark.parametrize(
    "booster", [{"booster_config": "other"}, {"booster_active": "false"}]
)
def test_stages_without_a_motor_in_the_simulation_are_accepted(booster):
    refuse_more_than_one_powered_stage(make_two_stages(**booster))


@pytest.mark.parametrize(
    "event_times, is_warned",
    [
        ({"stageseparation": 9, "apogee": 20}, True),
        ({"stageseparation": 20, "apogee": 20}, False),
        ({"apogee": 20}, False),
        ({"stageseparation": 9}, False),
    ],
)
def test_separation_before_the_apogee_is_warned(event_times, is_warned, caplog):
    warn_separation_before_apogee(make_simulation(**event_times))
    assert ("before the apogee" in caplog.text) is is_warned


def make_stages_with_the_same_name(middle="", bottom="", source=""):
    """Three stages. The middle one separates and takes the bottom one along."""
    return BeautifulSoup(
        f"""<openrocket><rocket><subcomponents>
        <stage><name>Top</name><id>0</id></stage>
        <stage><name>Booster</name><id>1</id>{middle}</stage>
        <stage><name>Booster</name><id>2</id>{bottom}</stage>
        </subcomponents></rocket><simulation><configid>flown</configid>
        <databranch name="Top"><event time="10" type="stageseparation" {source}/>
        </databranch><databranch name="Booster"/></simulation></openrocket>""",
        features="xml",
    )


NEVER = "<separationevent>never</separationevent>"
APOGEE = "<separationevent>apogee</separationevent>"


@pytest.mark.parametrize(
    "stages",
    [
        {"source": 'source="1"'},
        {"middle": APOGEE, "bottom": NEVER},
        {
            "middle": f"""{NEVER}<separationconfiguration configid="flown">{APOGEE}
            </separationconfiguration>""",
            "bottom": f"""{APOGEE}<separationconfiguration configid="flown">{NEVER}
            </separationconfiguration>""",
        },
    ],
)
def test_stages_with_the_same_name_that_separate_together(stages, caplog):
    bs = make_stages_with_the_same_name(**stages)
    assert get_stage_separation_times(bs) == [None, 10, 10]
    assert not caplog.records


def test_unclear_separation_is_warned(caplog):
    with caplog.at_level(logging.WARNING):
        get_stage_separation_times(make_stages_with_the_same_name())
    assert "not clear which stages separate" in caplog.text


def test_datapoints_after_the_separation_are_ignored(tmp_path, monkeypatch):
    elements = {"nose": {"type": "NoseCone", "name": "Ogiva", "position": 0.0}}
    monkeypatch.setattr(
        extractor, "process_elements_position", lambda *_, **__: elements
    )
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
