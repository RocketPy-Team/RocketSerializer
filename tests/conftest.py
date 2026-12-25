from pathlib import Path

import pytest

from rocketserializer import ork_extractor
from rocketserializer._helpers import extract_ork_from_zip, parse_ork_file
from rocketserializer.openrocket_runtime import (
    OpenRocketSession,
    select_latest_openrocket_jar,
)

ROOT_DIR = Path(__file__).resolve().parents[1]

# All example rockets to test (name -> relative path from ROOT_DIR)
EXAMPLES = {
    "valetudo": "examples/ProjetoJupiter--Valetudo--2019",
    "ndrt": "examples/NDRT--Rocket--2020",
    "epfl": "examples/EPFL--BellaLui--2020",
    "wert": "examples/WERT--Prometheus--2022",
    "elliptical_fins": "examples/rocket_with_elliptical_fins",
    "alpha": "examples/Anonymous--Alpha",
    "beta": "examples/Anonymous--Beta",
    "gamma": "examples/Anonymous--Gamma",
    "delta": "examples/Anonymous--Delta",
    "epsilon": "examples/Anonymous--Epsilon",
    "zeta": "examples/Anonymous--Zeta",
    "eta": "examples/Anonymous--Eta",
    "theta": "examples/Anonymous--Theta",
    "iota": "examples/Anonymous--Iota",
    "kappa": "examples/Anonymous--Kappa",
    "lambda": "examples/Anonymous--Lambda",
    "mu": "examples/Anonymous--Mu",
    "nu": "examples/Anonymous--Nu",
    "xi": "examples/Anonymous--Xi",
    "omicron": "examples/Anonymous--Omicron",
    "pi": "examples/Anonymous--Pi",
    "rho": "examples/Anonymous--Rho",
    "sigma": "examples/Anonymous--Sigma",
}


def get_settings(ork_path, output_path, ork_document):
    bs, _ = parse_ork_file(ork_path)
    output_path.mkdir(parents=True, exist_ok=True)
    settings = ork_extractor(
        bs=bs,
        filepath=str(ork_path),
        output_folder=str(output_path),
        ork=ork_document,
    )
    return settings


def get_locations(component, locations=None):
    """Group the component locations calculated by OpenRocket by their type."""
    locations = {} if locations is None else locations
    component_type = str(component.getClass().getSimpleName())
    instances = [float(x.x) for x in component.getComponentLocations()]
    if component_type not in ["LaunchLug", "RailButton"]:
        instances = instances[:1]
    locations.setdefault(component_type, []).extend(instances)
    for i in range(component.getChildCount()):
        get_locations(component.getChild(i), locations)
    return locations


# Pre-compute all settings at import time using a single OpenRocket session
_cached_settings = {}
_cached_locations = {}

with OpenRocketSession(select_latest_openrocket_jar(ROOT_DIR), "OFF") as session:
    for name, rel_path in EXAMPLES.items():
        ork_filepath = ROOT_DIR / rel_path / "rocket.ork"
        ork_filepath = extract_ork_from_zip(ork_filepath, ork_filepath.parent)
        output_dir = ROOT_DIR / "tests" / "acceptance" / Path(rel_path).name
        ork_doc = session.load_doc(str(ork_filepath))
        _cached_settings[name] = get_settings(ork_filepath, output_dir, ork_doc)
        _cached_locations[name] = get_locations(ork_doc.getRocket())


@pytest.fixture(params=EXAMPLES)
def settings_and_locations(request):
    return _cached_settings[request.param], _cached_locations[request.param]


# Create fixtures for each example
@pytest.fixture()
def valetudo_settings():
    return _cached_settings["valetudo"]


@pytest.fixture()
def ndrt_settings():
    return _cached_settings["ndrt"]


@pytest.fixture()
def epfl_settings():
    return _cached_settings["epfl"]


@pytest.fixture()
def wert_settings():
    return _cached_settings["wert"]


@pytest.fixture()
def elliptical_fins_settings():
    return _cached_settings["elliptical_fins"]


@pytest.fixture()
def alpha_settings():
    return _cached_settings["alpha"]


@pytest.fixture()
def beta_settings():
    return _cached_settings["beta"]


@pytest.fixture()
def gamma_settings():
    return _cached_settings["gamma"]


@pytest.fixture()
def delta_settings():
    return _cached_settings["delta"]


@pytest.fixture()
def epsilon_settings():
    return _cached_settings["epsilon"]


@pytest.fixture()
def zeta_settings():
    return _cached_settings["zeta"]


@pytest.fixture()
def eta_settings():
    return _cached_settings["eta"]


@pytest.fixture()
def theta_settings():
    return _cached_settings["theta"]


@pytest.fixture()
def iota_settings():
    return _cached_settings["iota"]


@pytest.fixture()
def kappa_settings():
    return _cached_settings["kappa"]


@pytest.fixture()
def lambda_settings():
    return _cached_settings["lambda"]


@pytest.fixture()
def mu_settings():
    return _cached_settings["mu"]


@pytest.fixture()
def nu_settings():
    return _cached_settings["nu"]


@pytest.fixture()
def xi_settings():
    return _cached_settings["xi"]


@pytest.fixture()
def omicron_settings():
    return _cached_settings["omicron"]


@pytest.fixture()
def pi_settings():
    return _cached_settings["pi"]


@pytest.fixture()
def rho_settings():
    return _cached_settings["rho"]


@pytest.fixture()
def sigma_settings():
    return _cached_settings["sigma"]
