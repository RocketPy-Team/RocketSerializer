from pathlib import Path

import click
import jpype
import pytest

from rocketserializer import openrocket_runtime

JAR = Path("OpenRocket-23.09.jar")


@pytest.fixture(name="fake_jvm")
def fixture_fake_jvm(monkeypatch):
    """Replaces the JVM, since only one can start in the test process."""

    def fake(version=(17, 0, 0), path_error=None, start_error=None):
        def get_path():
            if path_error:
                raise path_error
            return "jvm.dll"

        def start(*_):
            if start_error:
                raise start_error

        monkeypatch.setattr(jpype, "getDefaultJVMPath", get_path)
        monkeypatch.setattr(jpype, "startJVM", start)
        monkeypatch.setattr(jpype, "getJVMVersion", lambda: version)

    return fake


@pytest.mark.parametrize(
    "jvm, reason",
    [
        ({"version": (11, 0, 2)}, "is Java 11"),
        ({"start_error": RuntimeError("Java version too old")}, "is too old."),
        ({"start_error": OSError("bad file")}, "did not start: bad file"),
        ({"path_error": jpype.JVMNotFoundException()}, "no usable Java was found"),
    ],
)
def test_unusable_java_says_which_version_is_needed(fake_jvm, jvm, reason):
    fake_jvm(**jvm)

    with pytest.raises(click.ClickException) as error:
        openrocket_runtime._start_jvm(JAR)  # pylint: disable=protected-access

    assert "OpenRocket-23.09.jar needs Java 17 or newer" in error.value.message
    assert reason in error.value.message


@pytest.mark.parametrize(
    "jar, version",
    [("OpenRocket-23.09.jar", (17, 0, 0)), ("OpenRocket-22.02.jar", (11, 0, 0))],
)
def test_supported_java_is_accepted(fake_jvm, jar, version):
    fake_jvm(version=version)

    openrocket_runtime._start_jvm(Path(jar))  # pylint: disable=protected-access
