import zipfile
from contextlib import ExitStack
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
        (
            {"start_error": RuntimeError("jvm.dll is older than required Java 11")},
            "is too old.",
        ),
        ({"path_error": jpype.JVMNotFoundException()}, "no usable Java was found."),
        (
            {"path_error": jpype.JVMNotSupportedException("JVM is 32 bit.")},
            "no usable Java was found (JVM is 32 bit).",
        ),
        (
            {"path_error": FileNotFoundError("no jvm.dll")},
            "no usable Java was found (no jvm.dll).",
        ),
    ],
)
def test_unusable_java_says_which_version_is_needed(fake_jvm, jvm, reason):
    fake_jvm(**jvm)

    with pytest.raises(click.ClickException) as error:
        openrocket_runtime._start_jvm(JAR)  # pylint: disable=protected-access

    message = error.value.message
    assert message.startswith("[ork2json] OpenRocket-23.09.jar needs Java 17 or newer")
    assert reason in message


def test_start_failure_for_another_reason_does_not_blame_the_version(fake_jvm):
    fake_jvm(start_error=OSError("JVM cannot be restarted"))

    with pytest.raises(click.ClickException) as error:
        openrocket_runtime._start_jvm(JAR)  # pylint: disable=protected-access

    assert error.value.message == (
        "[ork2json] Java at 'jvm.dll' did not start: JVM cannot be restarted"
    )


def test_running_jvm_that_is_too_old_asks_to_restart_python(
    fake_jvm, monkeypatch, tmp_path
):
    jar = tmp_path / "OpenRocket-23.09.jar"
    jar.touch()
    fake_jvm(version=(11, 0, 2))
    monkeypatch.setattr(jpype, "isJVMStarted", lambda: True)
    monkeypatch.setattr(openrocket_runtime, "ensure_java_compatibility", lambda _: None)
    # Keeps the test from opening a second session if the check is skipped
    monkeypatch.setattr(
        openrocket_runtime.OpenRocketSession,
        "_resolve_packages",
        lambda _: pytest.fail("the Java version of the running JVM was not checked"),
    )

    session = openrocket_runtime.OpenRocketSession(jar)

    with pytest.raises(click.ClickException) as error:
        ExitStack().enter_context(session)

    assert "is Java 11" in error.value.message
    assert "restart Python" in error.value.message


def renamed_jar(folder, version):
    """Creates an OpenRocket.jar that only says its version inside, if at all."""
    jar = folder / "OpenRocket.jar"
    with zipfile.ZipFile(jar, "w") as file:
        if version:
            file.writestr("build.properties", f"# Build\nbuild.version={version}\n")
    return jar


def test_jar_without_version_in_its_name_says_which_java_it_needs(fake_jvm, tmp_path):
    fake_jvm(version=(11, 0, 2))

    with pytest.raises(click.ClickException) as error:
        # pylint: disable-next=protected-access
        openrocket_runtime._start_jvm(renamed_jar(tmp_path, "23.09"))

    assert "OpenRocket.jar needs Java 17 or newer" in error.value.message


@pytest.mark.parametrize("version", ["22.02", None])
def test_older_or_unknown_jar_without_version_in_its_name_is_accepted(
    fake_jvm, tmp_path, version
):
    fake_jvm(version=(11, 0, 2))

    # pylint: disable-next=protected-access
    openrocket_runtime._start_jvm(renamed_jar(tmp_path, version))


def test_latest_jar_is_chosen_by_the_version_inside_when_the_name_has_none(tmp_path):
    newest = renamed_jar(tmp_path, "23.09")
    (tmp_path / "OpenRocket-22.02.jar").touch()
    (tmp_path / "OpenRocket-broken.jar").touch()  # not a zip, so of unknown version

    assert openrocket_runtime.select_latest_openrocket_jar(tmp_path) == newest


@pytest.mark.parametrize(
    "jar, version",
    [("OpenRocket-23.09.jar", (17, 0, 0)), ("OpenRocket-22.02.jar", (11, 0, 0))],
)
def test_supported_java_is_accepted(fake_jvm, jar, version):
    fake_jvm(version=version)

    openrocket_runtime._start_jvm(Path(jar))  # pylint: disable=protected-access
