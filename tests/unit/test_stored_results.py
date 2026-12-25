import pytest
from bs4 import BeautifulSoup

from rocketserializer.components.environment import search_environment
from rocketserializer.components.flight import search_launch_conditions
from rocketserializer.components.stored_results import search_stored_results


@pytest.mark.parametrize(
    "margins, burnout_position, expected",
    [
        (["NaN", "NaN", "1", "2", "3", "4"], 3, 2),
        (["NaN", "1", "2", "3", "NaN", "NaN"], 5, 3),
    ],
)
def test_burnout_margin_with_missing_values(margins, burnout_position, expected):
    points = "".join(
        f"<datapoint>{time},{margin},0</datapoint>"
        for time, margin in enumerate(margins)
    )
    bs = BeautifulSoup(
        f"<simulation><flightdata/>{points}</simulation>", features="xml"
    )
    results = search_stored_results(
        bs,
        bs.find_all("datapoint"),
        ["Time", "Stability margin calibers", "Thrust"],
        list(range(len(margins))),
        burnout_position,
    )
    assert results["burnout_stability_margin"] == expected


def make_simulation(value, branch):
    return f"""<simulation><conditions><launchrodlength>{value}</launchrodlength>
        <windaverage>{value}</windaverage><basetemperature>{value}</basetemperature>
        </conditions><flightdata maxaltitude="{value}">{branch}</flightdata>
        </simulation>"""


def test_simulations_that_were_never_run_are_ignored():
    branch = "<databranch><datapoint>0,1,2</datapoint></databranch>"
    simulations = make_simulation(1, "") + make_simulation(2, branch)
    bs = BeautifulSoup(f"<simulations>{simulations}</simulations>", features="xml")

    results = search_stored_results(
        bs,
        bs.find_all("datapoint"),
        ["Time", "Stability margin calibers", "Thrust"],
        [0],
        0,
    )
    environment = search_environment(bs)

    assert results["max_altitude"] == 2
    assert search_launch_conditions(bs)["rail_length"] == 2
    assert environment["wind_average"] == 2
    assert environment["base_temperature"] == 2
