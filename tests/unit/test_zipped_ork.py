import json
from pathlib import Path
from unittest.mock import MagicMock
from zipfile import ZipFile

from click.testing import CliRunner

from rocketserializer import cli

EXAMPLES_DIR = Path(__file__).parents[2] / "examples"


def test_zipped_ork_file_does_not_change_the_user_files(tmp_path, monkeypatch):
    ork_file = tmp_path / "rocket.ork"
    with ZipFile(ork_file, "w") as archive:
        example = EXAMPLES_DIR / "ProjetoJupiter--Valetudo--2019" / "rocket.ork"
        archive.write(example, "rocket.ork")
    other_file = tmp_path / "rocket.zip"
    other_file.write_text("another file of the user")
    original = ork_file.read_bytes()

    jar = tmp_path / "OpenRocket.jar"
    jar.touch()
    session = MagicMock()
    ork = session.return_value.__enter__.return_value.load_doc.return_value
    ork.getRocket().getChildCount.return_value = 0
    monkeypatch.setattr(cli, "OpenRocketSession", session)
    monkeypatch.setattr(cli, "ork_extractor", lambda **kwargs: kwargs["filepath"])

    result = CliRunner().invoke(
        cli.ork2json,
        ["--filepath", str(ork_file), "--ork_jar", str(jar)],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    assert ork_file.read_bytes() == original
    assert other_file.read_text() == "another file of the user"
    parameters = (tmp_path / "parameters.json").read_text(encoding="utf-8")
    assert json.loads(parameters) == str(ork_file)
