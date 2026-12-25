from bs4 import BeautifulSoup

from rocketserializer.components.environment import search_environment


def test_base_conditions_are_none_when_not_in_the_file():
    bs = BeautifulSoup('<atmosphere model="isa"/>', "xml")

    settings = search_environment(bs)

    assert settings["base_temperature"] is None
    assert settings["base_pressure"] is None


def test_base_conditions_are_read_from_the_file():
    bs = BeautifulSoup(
        "<atmosphere><basetemperature>300.76</basetemperature>"
        "<basepressure>94311.0</basepressure></atmosphere>",
        "xml",
    )

    settings = search_environment(bs)

    assert settings["base_temperature"] == 300.76
    assert settings["base_pressure"] == 94311.0
