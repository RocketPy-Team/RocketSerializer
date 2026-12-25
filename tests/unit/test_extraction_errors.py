import importlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from rocketserializer._helpers import parse_ork_file
from rocketserializer.components.open_rocket_wrangler import process_elements_position

# the package exports a function with the same name as the module
extractor = importlib.import_module("rocketserializer.ork_extractor")

VALETUDO = (
    Path(__file__).resolve().parents[2]
    / "examples/ProjetoJupiter--Valetudo--2019/rocket.ork"
)


def make_component(kind, name, children=()):
    component = MagicMock()
    component.getClass().getSimpleName.return_value = kind
    component.getName.return_value = name
    component.getLength.return_value = 1.0
    component.getRoot.return_value = component
    component.getChildCount.return_value = len(children)
    component.getChild.side_effect = lambda i: children[i]
    return component


def fail(*_args, **_kwargs):
    raise RuntimeError("broken component")


@pytest.fixture(name="run_extractor")
def fixture_run_extractor(monkeypatch, tmp_path):
    elements = {"nose": {"type": "NoseCone", "name": "Ogiva", "position": 0.0}}
    monkeypatch.setattr(
        extractor, "process_elements_position", lambda *_, **__: elements
    )
    bs, _ = parse_ork_file(VALETUDO)
    ork = MagicMock()
    ork.getRocket.return_value = make_component("Rocket", "rocket")
    return lambda: extractor.ork_extractor(
        bs=bs, filepath=str(VALETUDO), output_folder=str(tmp_path), ork=ork
    )


def test_component_error_is_not_swallowed():
    broken = make_component("BodyTube", "broken")
    broken.getLength.side_effect = RuntimeError("broken component")
    siblings = [make_component("NoseCone", "nose"), broken]
    rocket = make_component("Rocket", "rocket", siblings)

    with pytest.raises(RuntimeError, match="broken component"):
        process_elements_position(rocket, {}, 0, 0)


@pytest.mark.parametrize(
    "function",
    [
        "search_environment",
        "search_rocket",
        "search_launch_conditions",
        "process_elements_position",
        "search_nosecone",
        "search_stored_results",
    ],
)
def test_error_in_required_section_aborts(run_extractor, monkeypatch, function):
    monkeypatch.setattr(extractor, function, fail)

    with pytest.raises(RuntimeError, match="broken component"):
        run_extractor()


@pytest.mark.parametrize(
    "function, key",
    [
        ("search_trapezoidal_fins", "trapezoidal_fins"),
        ("search_elliptical_fins", "elliptical_fins"),
        ("search_transitions", "tails"),
        ("search_parachutes", "parachutes"),
        ("search_rail_buttons", "rail_buttons"),
    ],
)
def test_error_in_optional_section_is_skipped(
    run_extractor, monkeypatch, function, key
):
    monkeypatch.setattr(extractor, function, fail)
    settings = run_extractor()

    assert settings[key] == {}
