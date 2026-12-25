import pytest
from bs4 import BeautifulSoup

from rocketserializer.components.fins import search_trapezoidal_fins
from rocketserializer.components.open_rocket_wrangler import match_elements


def make_fins(*names):
    fins = "".join(
        f"<trapezoidfinset><name>{name}</name></trapezoidfinset>" for name in names
    )
    return BeautifulSoup(f"<rocket>{fins}</rocket>", features="xml")


def make_elements(*elements):
    return {
        idx: {"type": element_type, "name": name, "length": 0.1, "position": position}
        for idx, (element_type, name, position) in enumerate(elements)
    }


def test_fins_with_the_same_name_keep_their_own_position():
    elements = make_elements(
        ("BodyTube", "Fins", 0.5),
        ("TrapezoidFinSet", "Fins", 1.0),
        ("TrapezoidFinSet", "Canards", 1.5),
        ("TrapezoidFinSet", "Fins", 2.0),
    )
    fins = search_trapezoidal_fins(make_fins("Fins", "Canards", "Fins"), elements)
    assert [fin["position"] for fin in fins.values()] == [1.0, 1.5, 2.0]


def test_identical_components_share_the_same_element():
    tags = make_fins("Fins", "Fins").find_all("trapezoidfinset")
    elements = make_elements(("TrapezoidFinSet", "Fins", 1.0))
    matched = match_elements(tags, elements, "TrapezoidFinSet")
    assert [element["position"] for element in matched] == [1.0, 1.0]


def test_missing_component_raises_an_error():
    tags = make_fins("Fins").find_all("trapezoidfinset")
    elements = make_elements(("BodyTube", "Fins", 1.0))
    with pytest.raises(KeyError, match="Fins"):
        match_elements(tags, elements, "TrapezoidFinSet")
