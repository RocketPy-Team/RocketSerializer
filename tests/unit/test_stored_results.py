import pytest
from bs4 import BeautifulSoup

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
