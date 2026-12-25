from types import SimpleNamespace
from unittest.mock import MagicMock

import jpype
import pytest
from bs4 import BeautifulSoup

from rocketserializer.components.fins import search_trapezoidal_fins
from rocketserializer.components.open_rocket_wrangler import (
    match_elements,
    process_elements_position,
)
from rocketserializer.components.rail_buttons import search_rail_buttons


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


def make_component(kind, name, position=0.0, children=()):
    component = MagicMock()
    component.getClass().getSimpleName.return_value = kind
    component.getName.return_value = name
    component.getID.return_value = f"id-{id(component)}"
    component.getLength.return_value = 0.0
    component.toAbsolute.return_value = [SimpleNamespace(x=position)]
    component.getChildCount.return_value = len(children)
    component.getChild.side_effect = lambda i: children[i]
    # two levels below the root, so that the absolute position is used
    component.getRoot.return_value = component.getParent().getParent()
    return component


def test_identical_components_do_not_shift_the_next_ones(monkeypatch):
    monkeypatch.setattr(jpype, "JClass", MagicMock())
    fins = [
        make_component("TrapezoidFinSet", "Fins", position)
        for position in (1.0, 1.0, 2.0)
    ]
    rocket = make_component("Rocket", "Rocket", children=fins)
    elements = process_elements_position(rocket, {}, 0, 0)

    settings = search_trapezoidal_fins(make_fins("Fins", "Fins", "Fins"), elements)
    assert [fin["position"] for fin in settings.values()] == [1.0, 1.0, 2.0]


def test_rail_buttons_in_the_same_position_are_not_a_pair():
    elements = make_elements(
        ("LaunchLug", "Lug", 1.0),
        ("LaunchLug", "Lug", 2.0),
        ("LaunchLug", "Lug", 2.0),
    )
    buttons = search_rail_buttons(BeautifulSoup("", features="xml"), elements)
    assert (buttons["upper_position"], buttons["lower_position"]) == (1.0, 2.0)


def test_rail_buttons_with_the_same_name_keep_their_own_angle():
    lugs = "".join(
        f"<launchlug><name>Lug</name><radialdirection>{angle}</radialdirection>"
        "</launchlug>"
        for angle in (90, 180, 180)
    )
    bs = BeautifulSoup(f"<rocket>{lugs}</rocket>", features="xml")
    elements = make_elements(*[("LaunchLug", "Lug", x) for x in (0.5, 1.0, 2.0)])
    assert search_rail_buttons(bs, elements)["angular_position"] == 180


def test_missing_component_raises_an_error():
    tags = make_fins("Fins").find_all("trapezoidfinset")
    elements = make_elements(("BodyTube", "Fins", 1.0))
    with pytest.raises(KeyError, match="Fins"):
        match_elements(tags, elements, "TrapezoidFinSet")


def test_fewer_elements_than_components_raises_an_error():
    tags = make_fins("Fins", "Fins").find_all("trapezoidfinset")
    elements = make_elements(("TrapezoidFinSet", "Fins", 1.0))
    with pytest.raises(KeyError, match="Fins"):
        match_elements(tags, elements, "TrapezoidFinSet")
