import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner

from rocketserializer import cli
from rocketserializer.cli import ork2notebook
from rocketserializer.nb_builder import NotebookBuilder

EXAMPLES_DIR = Path(__file__).parents[2] / "examples"


def read_parameters(output_folder):
    """Reads a golden file as if its .csv files were in the output folder."""
    example = "examples/ProjetoJupiter--Valetudo--2019"
    golden_file = EXAMPLES_DIR.parent / example / "parameters.json"
    parameters = golden_file.read_text(encoding="utf-8")
    assert example in parameters
    return parameters.replace(example, output_folder.as_posix())


def test_arguments_are_accepted_by_ork2json(tmp_path):
    ork_file = tmp_path / "rocket.ork"
    shutil.copy(EXAMPLES_DIR / "EPFL--BellaLui--2020" / "rocket.ork", ork_file)

    result = CliRunner().invoke(
        ork2notebook,
        ["--filepath", str(ork_file), "--ork_jar", str(tmp_path / "missing.jar")],
    )

    # ork2json got past its arguments, so it only stops at the missing .jar file
    assert isinstance(result.exception, FileNotFoundError)
    assert "missing.jar" in str(result.exception)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "latin-1"])
def test_notebook_is_built_from_a_json_in_any_encoding(encoding, tmp_path, monkeypatch):
    parameters = read_parameters(tmp_path)
    assert not parameters.isascii()

    def fake_ork2json(args, **_kwargs):
        used_encoding = args[args.index("--encoding") + 1]
        output = tmp_path / "parameters.json"
        output.write_text(parameters, encoding=used_encoding)

    monkeypatch.setattr(cli, "ork2json", fake_ork2json)
    result = CliRunner().invoke(
        ork2notebook,
        ["--filepath", str(tmp_path / "rocket.ork"), "--encoding", encoding],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    assert (tmp_path / "simulation.ipynb").exists()


def test_notebook_is_built_without_black_installed(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    parameters_json = tmp_path / "parameters.json"
    parameters_json.write_text(read_parameters(tmp_path), encoding="utf-8")
    NotebookBuilder(str(parameters_json)).build(destination=str(tmp_path))
    assert (tmp_path / "simulation.ipynb").exists()
