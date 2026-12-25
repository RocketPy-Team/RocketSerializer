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
