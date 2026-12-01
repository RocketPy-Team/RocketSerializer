import json
import math
from types import SimpleNamespace
from unittest.mock import MagicMock

import jpype
import pytest

from rocketserializer.components.open_rocket_wrangler import (
    calculate_distance_to_the_nose_tip,
)


@pytest.mark.parametrize(
    "expected_results_file, fixture",
    [
        (
            "examples/ProjetoJupiter--Valetudo--2019/parameters.json",
            "valetudo_settings",
        ),
        ("examples/NDRT--Rocket--2020/parameters.json", "ndrt_settings"),
        ("examples/EPFL--BellaLui--2020/parameters.json", "epfl_settings"),
        ("examples/WERT--Prometheus--2022/parameters.json", "wert_settings"),
        (
            "examples/rocket_with_elliptical_fins/parameters.json",
            "elliptical_fins_settings",
        ),
        ("examples/Anonymous--Alpha/parameters.json", "alpha_settings"),
        ("examples/Anonymous--Gamma/parameters.json", "gamma_settings"),
        ("examples/Anonymous--Delta/parameters.json", "delta_settings"),
        ("examples/Anonymous--Epsilon/parameters.json", "epsilon_settings"),
        ("examples/Anonymous--Zeta/parameters.json", "zeta_settings"),
        ("examples/Anonymous--Eta/parameters.json", "eta_settings"),
        ("examples/Anonymous--Theta/parameters.json", "theta_settings"),
        ("examples/Anonymous--Iota/parameters.json", "iota_settings"),
        ("examples/Anonymous--Kappa/parameters.json", "kappa_settings"),
        ("examples/Anonymous--Lambda/parameters.json", "lambda_settings"),
        ("examples/Anonymous--Mu/parameters.json", "mu_settings"),
        ("examples/Anonymous--Nu/parameters.json", "nu_settings"),
        ("examples/Anonymous--Xi/parameters.json", "xi_settings"),
        ("examples/Anonymous--Omicron/parameters.json", "omicron_settings"),
        ("examples/Anonymous--Pi/parameters.json", "pi_settings"),
        ("examples/Anonymous--Rho/parameters.json", "rho_settings"),
        ("examples/Anonymous--Sigma/parameters.json", "sigma_settings"),
    ],
)
def test_ork_extractor(expected_results_file, fixture, request):
    # load the expected results
    with open(expected_results_file, "r", encoding="utf-8") as f:
        expected_results = json.load(f)

    # get the settings from the fixture
    settings = request.getfixturevalue(fixture)

    # assert all the keys are equal
    assert set(settings.keys()) == set(expected_results.keys())

    # roll inertia < pitch inertia for slender rockets
    inertia = settings["rocket"]["inertia"]
    if not math.isnan(inertia[0]):
        assert inertia[2] < inertia[0]

    # the rocket mass already includes the motor casing
    assert settings["motors"]["dry_mass"] == expected_results["motors"]["dry_mass"]

    # remove sensitive keys
    settings, expected_results = remove_sensitive_keys(settings, expected_results)

    # the .json format has no tuples nor integer keys
    settings = json.loads(json.dumps(settings))
    differences = list(find_differences(settings, expected_results))
    assert not differences, "\n" + "\n".join(differences)


def find_differences(actual, expected, path=""):
    """Yield a message for each value that is not the expected one."""
    if isinstance(actual, dict) and isinstance(expected, dict):
        for key in sorted(actual.keys() | expected.keys()):
            key_path = f"{path}.{key}" if path else key
            if key not in expected:
                yield f"{key_path}: unexpected key, with value {actual[key]!r}"
            elif key not in actual:
                yield f"{key_path}: missing key"
            else:
                yield from find_differences(actual[key], expected[key], key_path)
    elif isinstance(expected, (list, int, float)):
        if actual != pytest.approx(expected, rel=1e-6, nan_ok=True):
            yield f"{path}: got {actual!r}, expected {expected!r}"
    elif actual != expected:
        yield f"{path}: got {actual!r}, expected {expected!r}"


def test_positions_match_openrocket(settings_and_locations):
    settings, locations = settings_and_locations

    for fins, fin_type in [
        ("trapezoidal_fins", "TrapezoidFinSet"),
        ("elliptical_fins", "EllipticalFinSet"),
    ]:
        assert len(settings[fins]) == len(locations.get(fin_type, []))
        for fin in settings[fins].values():
            assert any(
                fin["position"] == pytest.approx(x, abs=1e-6)
                for x in locations[fin_type]
            )

    buttons = locations.get("LaunchLug", []) + locations.get("RailButton", [])
    assert bool(settings["rail_buttons"]) == (len(buttons) >= 2)
    for key in ["upper_position", "lower_position"]:
        if key in settings["rail_buttons"]:
            position = settings["rail_buttons"][key]
            assert any(position == pytest.approx(x, abs=1e-6) for x in buttons)


@pytest.mark.parametrize(
    "fixture, upper, lower, angle",
    [
        ("alpha_settings", 2.26, 3.465, 180),
        ("xi_settings", 1.835, 3.075, 180),  # one component with two instances
        ("zeta_settings", 2.15, 2.95, 45),  # launch lugs
    ],
)
def test_rail_buttons(fixture, upper, lower, angle, request):
    rail_buttons = request.getfixturevalue(fixture)["rail_buttons"]

    assert rail_buttons["upper_position"] == pytest.approx(upper)
    assert rail_buttons["lower_position"] == pytest.approx(lower)
    assert rail_buttons["distance"] == pytest.approx(lower - upper)
    assert rail_buttons["angular_position"] == pytest.approx(angle)


def test_position_of_openrocket_15_component_is_absolute(monkeypatch):
    monkeypatch.setattr(jpype, "JClass", MagicMock())
    root, stage, fins = MagicMock(), MagicMock(), MagicMock()
    fins.getRoot.return_value = root
    fins.getParent.return_value = stage
    stage.getParent.return_value = root
    fins.getPositionValue.return_value = -0.5  # measured from the parent bottom
    fins.toAbsolute.return_value = [SimpleNamespace(x=2.0)]

    assert calculate_distance_to_the_nose_tip(fins, 1.0) == pytest.approx(2.0)


def remove_sensitive_keys(settings, expected):
    """Remove sensitive keys from the settings and expected_results dicts. This
    is important to avoid problems with the paths to the files that are saved
    when the tests are run.

    Parameters
    ----------
    settings : dict
        The settings extracted by the ork_extractor.
    expected : dict
        The expected settings loaded from parameters.json.

    Returns
    -------
    (settings, expected) : tuple of dicts
        The settings and expected dicts without the sensitive keys.
    """
    for d in [settings, expected]:
        d["id"].pop("filepath", None)
        d["id"].pop("comment", None)
        d["id"].pop("designer", None)
        # replaced by an alias in the anonymous examples
        d["id"].pop("rocket_name", None)
        d["rocket"].pop("drag_curve", None)
        d["motors"].pop("thrust_source", None)
        # not reliable yet, see PR #45
        d["motors"].pop("dry_mass", None)
    return settings, expected
