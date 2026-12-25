import shutil
from pathlib import Path

from click.testing import CliRunner

from rocketserializer.cli import ork2notebook

EXAMPLES_DIR = Path(__file__).parents[2] / "examples"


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
