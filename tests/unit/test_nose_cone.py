import pytest
from bs4 import BeautifulSoup

from rocketserializer.components.nose_cone import search_nosecone


def make_rocket(*tags):
    return BeautifulSoup(f"<rocket>{''.join(tags)}</rocket>", features="xml")


def make_tag(tag, name, length, shape="conical", parameter=None):
    extra = "" if parameter is None else f"<shapeparameter>{parameter}</shapeparameter>"
    return (
        f"<{tag}><name>{name}</name><length>{length}</length><shape>{shape}</shape>"
        f"<aftradius>0.05</aftradius>{extra}</{tag}>"
    )


def make_elements(*elements):
    return {
        idx: {"type": kind, "name": name, "length": length, "position": position}
        for idx, (kind, name, length, position) in enumerate(elements)
    }


@pytest.mark.parametrize(
    "shape, kind", [("ellipsoid", "elliptical"), ("power", "powerseries")]
)
def test_shape_gets_the_rocketpy_name(shape, kind):
    bs = make_rocket(make_tag("nosecone", "Nose", 0.3, shape, 0.5))
    elements = make_elements(("NoseCone", "Nose", 0.3, 0.0))
    assert search_nosecone(bs, elements)["kind"] == kind


def test_power_series_keeps_its_exponent():
    bs = make_rocket(make_tag("nosecone", "Nose", 0.3, "power", 0.75))
    elements = make_elements(("NoseCone", "Nose", 0.3, 0.0))
    assert search_nosecone(bs, elements)["noseShapeParameter"] == 0.75


def test_zero_length_nose_cone_is_skipped():
    bs = make_rocket(make_tag("nosecone", ".", 0.0), make_tag("nosecone", "Tip", 0.3))
    elements = make_elements(("NoseCone", ".", 0.0, 0.0), ("NoseCone", "Tip", 0.3, 0.1))
    settings = search_nosecone(bs, elements)
    assert (settings["name"], settings["length"], settings["position"]) == (
        "Tip",
        0.3,
        0.1,
    )


def test_nose_cone_position_is_not_taken_from_another_component():
    bs = make_rocket(make_tag("nosecone", "Tip", 0.3))
    elements = make_elements(
        ("NoseCone", "Tip", 0.3, 0.0), ("Transition", "Tip", 0.3, 0.3)
    )
    assert search_nosecone(bs, elements)["position"] == 0.0
