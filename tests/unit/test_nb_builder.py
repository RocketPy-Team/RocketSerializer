import ast
import json
import logging
import subprocess
import sys
from pathlib import Path

import nbformat
import pytest

from rocketserializer import nb_builder
from rocketserializer.nb_builder import NotebookBuilder

EXAMPLE = (
    Path(__file__).parents[2] / "examples" / "ProjetoJupiter--Valetudo--2019"
) / "parameters.json"


@pytest.fixture(name="parameters")
def parameters_fixture(tmp_path):
    """The parameters of an example, with its .csv files in the output folder."""
    parameters = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    parameters["motors"]["thrust_source"] = str(tmp_path / "thrust_source.csv")
    parameters["rocket"]["drag_curve"] = str(tmp_path / "drag_curve.csv")
    return parameters


def build_code(parameters, folder):
    """Builds the notebook, without black, and returns the code of its cells."""
    parameters_json = folder / "parameters.json"
    parameters_json.write_text(json.dumps(parameters), encoding="utf-8")
    NotebookBuilder(str(parameters_json)).build(destination=str(folder))
    notebook = nbformat.read(folder / "simulation.ipynb", as_version=4)
    return [cell.source for cell in notebook.cells if cell.cell_type == "code"]


def build_parachute(parameters, folder, **settings):
    parameters["parachutes"] = {"0": {**parameters["parachutes"]["0"], **settings}}
    cells = build_code(parameters, folder)
    chutes = [cell for cell in cells if cell.startswith("parachutes[0]")]
    return cells, "".join(chutes)


@pytest.fixture(autouse=True)
def without_black(monkeypatch):
    monkeypatch.setenv("PATH", "")


@pytest.mark.parametrize(
    "settings, trigger",
    [
        ({"deploy_event": "apogee"}, "'apogee'"),
        ({"deploy_event": "altitude", "deploy_altitude": 450}, "450.000"),
    ],
)
def test_parachute_delay_is_the_lag(settings, trigger, parameters, tmp_path):
    cells, chute = build_parachute(parameters, tmp_path, deploy_delay=1.5, **settings)
    assert f"trigger={trigger}," in chute
    assert "lag=1.5," in chute
    assert '"rocketpy<=2.0"' in cells[0]


def test_flight_step_is_short_enough_for_parachute_triggers(parameters, tmp_path):
    cells = build_code(parameters, tmp_path)
    flight = next(cell for cell in cells if cell.startswith("flight = Flight("))
    assert "max_time_step=1," in flight


@pytest.mark.parametrize("event", ["launch", "ejection", "lowerstageseparation"])
def test_parachute_deployed_by_time(event, parameters, tmp_path):
    cells, chute = build_parachute(
        parameters, tmp_path, deploy_event=event, deploy_delay=2, deploy_time=30.5
    )
    assert "trigger=('time', 30.5)," in chute
    assert "lag" not in chute
    assert '"rocketpy>=1.14,<=2.0"' in cells[0]


@pytest.mark.parametrize("event", ["never", "launch"])
def test_parachute_that_never_deploys_is_skipped(event, parameters, tmp_path):
    cells, chute = build_parachute(
        parameters, tmp_path, deploy_event=event, deploy_time=None
    )
    assert not chute
    assert any(event in cell and "was not added" in cell for cell in cells)


def test_parachute_that_opens_at_launch_is_skipped(parameters, tmp_path):
    cells, chute = build_parachute(
        parameters, tmp_path, deploy_event="launch", deploy_time=0.0
    )
    assert not chute
    assert any("was not added, since it opens at 0 s" in cell for cell in cells)


def test_names_and_paths_are_valid_code(parameters, tmp_path):
    name = 'Team\'s \\new "rocket"'
    parameters["nosecones"]["name"] = name
    parameters["motors"]["thrust_source"] = str(tmp_path / "new's" / "thrust.csv")
    for section in ["trapezoidal_fins", "tails", "parachutes"]:
        for component in parameters[section].values():
            component["name"] = name

    cells = build_code(parameters, tmp_path)

    arguments = [
        (node.func.id, keyword.arg, ast.literal_eval(keyword.value))
        for cell in cells
        if not cell.startswith("%")
        for node in ast.walk(ast.parse(cell))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        for keyword in node.keywords
        if keyword.arg in ["name", "thrust_source"]
    ]
    for kind in ["NoseCone", "TrapezoidalFins", "Parachute"]:
        assert (kind, "name", name) in arguments
    thrust_source = str(Path("new's") / "thrust.csv")
    assert ("SolidMotor", "thrust_source", thrust_source) in arguments


@pytest.mark.parametrize(
    "code, stderr, expected",
    [
        (0, "1 file reformatted.", "applied"),
        (0, "Skipping .ipynb files as Jupyter dependencies are not", "failed"),
        (123, "error: cannot format", "failed"),
    ],
)
def test_result_of_black_is_logged(
    code, stderr, expected, parameters, tmp_path, monkeypatch, caplog
):  # pylint: disable=too-many-arguments,too-many-positional-arguments
    monkeypatch.setattr(nb_builder.shutil, "which", lambda _: "black")
    monkeypatch.setattr(
        nb_builder.subprocess,
        "run",
        lambda args, **_: subprocess.CompletedProcess(args, code, stderr=stderr),
    )
    with caplog.at_level(logging.INFO, logger=nb_builder.logger.name):
        build_code(parameters, tmp_path)
    messages = [message for message in caplog.messages if "] black" in message.lower()]
    assert len(messages) == 1
    assert expected in messages[0]


def test_output_of_black_in_another_encoding(parameters, tmp_path, monkeypatch, caplog):
    run = subprocess.run
    code = "import sys; sys.stderr.buffer.write(b'reformatted Jo\\xe3o')"
    monkeypatch.setattr(nb_builder.shutil, "which", lambda _: "black")
    monkeypatch.setattr(
        nb_builder.subprocess,
        "run",
        lambda _, check, **kwargs: run(
            [sys.executable, "-c", code], check=check, **kwargs
        ),
    )
    with caplog.at_level(logging.INFO, logger=nb_builder.logger.name):
        build_code(parameters, tmp_path)
    assert "Black formatting applied" in caplog.text


def test_power_series_nose_cone_gets_its_exponent(parameters, tmp_path):
    parameters["nosecones"].update(kind="powerseries", noseShapeParameter=0.75)
    cells = build_code(parameters, tmp_path)
    nose = next(cell for cell in cells if cell.startswith("nosecone = NoseCone("))
    assert "power=0.75," in nose
