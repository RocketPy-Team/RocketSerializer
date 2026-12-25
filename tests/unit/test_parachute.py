import pytest
from bs4 import BeautifulSoup

from rocketserializer.components.parachute import search_parachutes

EVENTS = {"launch": 0, "ejectioncharge": 9, "apogee": 20, "stageseparation": 30}


def make_chute(name, event, delay=0, altitude=0):
    return f"""<parachute><name>{name}</name><cd>0.8</cd><diameter>1</diameter>
        <deployevent>{event}</deployevent><deploydelay>{delay}</deploydelay>
        <deployaltitude>{altitude}</deployaltitude></parachute>"""


def make_rocket(*stages, separated=()):
    """The motor is in the last stage. The rocket is at 100 m at 40 s."""
    motor = '<motor configid="flown"/>'
    tags = "".join(
        f"<stage><name>{idx}</name><subcomponents>{chutes}"
        f"{motor if idx == len(stages) - 1 else ''}</subcomponents></stage>"
        for idx, chutes in enumerate(stages)
    )
    events = "".join(f'<event type="{k}" time="{v}"/>' for k, v in EVENTS.items())
    points = "".join(
        f"<datapoint>{time},{altitude}</datapoint>"
        for time, altitude in [(0, 0), (20, 300), (40, 100), (60, 0)]
    )
    branches = "".join(f'<databranch name="{stage}"/>' for stage in separated)
    return BeautifulSoup(
        f"""<openrocket><rocket><subcomponents>{tags}</subcomponents></rocket>
        <simulation><configid>flown</configid><flightdata>
        <databranch name="0" types="Time,Altitude">{points}{events}</databranch>
        {branches}</flightdata></simulation></openrocket>""",
        features="xml",
    )


@pytest.mark.parametrize(
    "event, stage, expected",
    [
        ("launch", 0, 2),
        ("ejection", 1, 11),
        ("ejection", 0, None),
        ("lowerstageseparation", 0, 32),
        ("never", 0, None),
        ("apogee", 0, None),
        ("altitude", 0, None),
    ],
)
def test_deploy_time(event, stage, expected):
    chute = make_chute("Main", event, delay=2)
    stages = [chute, ""] if stage == 0 else ["", chute]
    parachutes = search_parachutes(make_rocket(*stages, separated=["1"]))
    assert parachutes[0]["deploy_time"] == expected


@pytest.mark.parametrize(
    "event, delay, altitude, is_kept",
    [
        ("apogee", 0, 0, True),
        ("apogee", 10, 0, False),
        ("altitude", 0, 300, True),
        ("altitude", 0, 100, False),
        ("never", 0, 0, False),
    ],
)
def test_parachutes_of_a_separated_stage(event, delay, altitude, is_kept):
    booster = make_chute("Booster", event, delay, altitude)
    main = make_chute("Main", "altitude", altitude=100)

    separated = search_parachutes(make_rocket(main, booster, separated=["1"]))
    together = search_parachutes(make_rocket(main, booster))

    expected = ["Main", "Booster"] if is_kept else ["Main"]
    assert [chute["name"] for chute in separated.values()] == expected
    assert [chute["name"] for chute in together.values()] == ["Main", "Booster"]


def test_parachute_of_a_separated_stage_does_not_replace_the_remaining_one():
    stages = [make_chute("Drogue", "apogee"), make_chute("Booster", "apogee")]
    parachutes = search_parachutes(make_rocket(*stages, separated=["1"]))
    assert [chute["name"] for chute in parachutes.values()] == ["Drogue"]


def test_stages_below_a_separated_one_leave_with_it():
    stages = ["", "", make_chute("Bottom", "altitude", altitude=100)]
    assert not search_parachutes(make_rocket(*stages, separated=["1"]))
