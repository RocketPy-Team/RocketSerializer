from unittest.mock import MagicMock

from bs4 import BeautifulSoup

from rocketserializer.components.transition import search_transitions


def test_transition_used_as_nose_cone_is_not_a_tail():
    names = ["Pitot", "Nosecone", "Nosecone", "Boat tail"]
    tags = "".join(
        f"<transition><name>{name}</name><length>0.1</length></transition>"
        for name in names
    )
    bs = BeautifulSoup(f"<rocket>{tags}</rocket>", features="xml")
    elements = {
        idx: {"type": "Transition", "name": name, "position": float(idx)}
        for idx, name in enumerate(names)
    }
    components = []
    for idx in range(len(names)):
        component = MagicMock()
        component.getClass().getSimpleName.return_value = "Transition"
        component.getChildCount.return_value = 0
        component.getForeRadius.return_value = idx
        component.getAftRadius.return_value = idx
        components.append(component)
    ork = MagicMock()
    ork.getRocket().getChildCount.return_value = len(components)
    ork.getRocket().getChild.side_effect = components.__getitem__

    tails = search_transitions(bs, elements, ork)

    assert list(tails) == [0, 1, 2]
    assert [tail["position"] for tail in tails.values()] == [0.0, 2.0, 3.0]
    assert [tail["top_radius"] for tail in tails.values()] == [0.0, 2.0, 3.0]
