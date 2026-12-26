import logging
import os
import re
import zipfile
from pathlib import Path

import click
import jpype
import jpype.imports
import orhelper

logger = logging.getLogger(__name__)


def _build_properties(jar_path: Path):
    """Return the text of the jar's build.properties, or "" if it cannot be read."""
    try:
        with zipfile.ZipFile(jar_path) as jar:
            return jar.read("build.properties").decode("latin-1")
    except (OSError, KeyError, zipfile.BadZipFile):
        return ""


def _jar_version_tuple(jar_path: Path):
    match = re.search(r"OpenRocket[-_]?(\d+(?:\.\d+)*)", jar_path.name, re.IGNORECASE)
    if not match:
        # A renamed jar still says its version inside
        match = re.search(
            r"^\s*build\.version\s*=\s*(\d+(?:\.\d+)*)",
            _build_properties(jar_path),
            re.MULTILINE,
        )
    if not match:
        return (0,)

    version = []
    for token in match.group(1).split("."):
        if token.isdigit():
            version.append(int(token))
    return tuple(version) if version else (0,)


def select_latest_openrocket_jar(search_dir: Path):
    jars = [
        path
        for path in search_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() == ".jar"
        and path.name.lower().startswith("openrocket")
    ]

    if not jars:
        raise FileNotFoundError(
            "It was not possible to find an OpenRocket .jar file in the current "
            "directory. Please specify one explicitly with --ork_jar."
        )

    jars.sort(
        key=lambda path: (_jar_version_tuple(path), path.name.lower()), reverse=True
    )
    return jars[0]


def _extract_java_major(value: str):
    if not value:
        return None

    normalized = value.replace("\\", "/").lower()

    legacy = re.search(r"(?:jdk|jre)[-_]?1\.(\d+)", normalized)
    if legacy:
        return int(legacy.group(1))

    modern = re.search(r"(?:jdk|jre|java)[-_]?(\d{2})", normalized)
    if modern:
        return int(modern.group(1))

    return None


def _minimum_java_required(jar_path: Path):
    version = _jar_version_tuple(jar_path)
    if version and version[0] >= 23:
        return 17
    return 11  # the minimum of JPype


def _find_windows_jdk(minimum_major: int):
    search_roots = [
        Path("C:/Program Files/Java"),
        Path("C:/Program Files/Eclipse Adoptium"),
        Path("C:/Program Files/AdoptOpenJDK"),
    ]

    candidates = []
    for root in search_roots:
        if not root.exists():
            continue

        for child in root.iterdir():
            if not child.is_dir():
                continue
            major = _extract_java_major(child.name)
            if major is None:
                continue
            if major >= minimum_major and (child / "bin" / "java.exe").exists():
                candidates.append((major, child))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def ensure_java_compatibility(jar_path: Path):
    required_major = _minimum_java_required(jar_path)

    java_home_major = _extract_java_major(os.environ.get("JAVA_HOME", ""))
    if java_home_major and java_home_major >= required_major:
        return

    default_jvm_major = None
    try:
        default_jvm_major = _extract_java_major(jpype.getDefaultJVMPath())
    except (
        jpype.JVMNotFoundException,
        jpype.JVMNotSupportedException,
        OSError,
    ):
        default_jvm_major = None

    if default_jvm_major and default_jvm_major >= required_major:
        return

    if os.name != "nt":
        logger.warning(
            "OpenRocket %s requires Java %d+, but no compatible JVM was detected.",
            jar_path.name,
            required_major,
        )
        return

    selected_jdk = _find_windows_jdk(required_major)
    if not selected_jdk:
        logger.warning(
            "OpenRocket %s requires Java %d+, but no compatible JDK was found in "
            "standard Windows locations.",
            jar_path.name,
            required_major,
        )
        return

    os.environ["JAVA_HOME"] = str(selected_jdk)
    os.environ["PATH"] = (
        str(selected_jdk / "bin") + os.pathsep + os.environ.get("PATH", "")
    )
    logger.info(
        "Using Java from '%s' for OpenRocket compatibility.", selected_jdk.as_posix()
    )


def _java_error(jar_path: Path, found: str, restart: bool = False):
    required = _minimum_java_required(jar_path)
    advice = "Install Java 17 and set the JAVA_HOME environment variable to its folder"
    if restart:
        advice += ", then restart Python"
    return click.ClickException(
        f"[ork2json] {jar_path.name} needs Java {required} or newer, but {found}. "
        f"{advice}."
    )


def _check_java_version(jar_path: Path, jvm: str, restart: bool = False):
    """Raise a click.ClickException if the running JVM is too old for the jar."""
    major = jpype.getJVMVersion()[0]
    if major < _minimum_java_required(jar_path):
        raise _java_error(jar_path, f"{jvm} is Java {major}", restart)


def _start_jvm(jar_path: Path):
    """Start the JVM and check that it is new enough for the jar.

    Raises
    ------
    click.ClickException
        If Java is not installed, does not start or is too old for the jar.
    """
    try:
        jvm_path = jpype.getDefaultJVMPath()
    except jpype.JVMNotFoundException as e:
        raise _java_error(jar_path, "no usable Java was found") from e
    except (jpype.JVMNotSupportedException, OSError) as e:
        reason = str(e).rstrip(".")
        raise _java_error(jar_path, f"no usable Java was found ({reason})") from e

    logger.info(
        "Starting JVM from '%s' with OpenRocket '%s'", jvm_path, jar_path.as_posix()
    )
    try:
        jpype.startJVM(jvm_path, "-ea", f"-Djava.class.path={jar_path.as_posix()}")
    except (RuntimeError, OSError) as e:
        if "too old" in str(e) or "older than" in str(e):
            raise _java_error(jar_path, f"'{jvm_path}' is too old") from e
        raise click.ClickException(
            f"[ork2json] Java at '{jvm_path}' did not start: {e}"
        ) from e

    _check_java_version(jar_path, f"'{jvm_path}'")


class OpenRocketSession(orhelper.OpenRocketInstance):
    def __init__(self, jar_path, log_level="OFF"):
        self.jar_path = Path(jar_path)
        if not self.jar_path.exists():
            raise FileNotFoundError(
                f"Jar file '{self.jar_path.as_posix()}' does not exist"
            )

        # Get the default JVM path early so we can pass it
        # Initialize the base class with kwargs to bypass auto-discovery
        super().__init__(jar_path=str(self.jar_path), log_level=log_level)
        self.jar_path = Path(self.jar_path)  # orhelper may overwrite it as str
        self.openrocket = None
        # for newest orhelper support
        self.openrocket_core = None
        self.openrocket_swing = None

    def _resolve_packages(self):
        try:
            legacy = jpype.JPackage("net").sf.openrocket
            _ = legacy.startup.Application
            return legacy, legacy
        except (AttributeError, TypeError, RuntimeError):
            modern = jpype.JPackage("info").openrocket
            return modern.core, modern.swing

    @staticmethod
    def _block_loader(gui_module, field_name):
        try:
            field = gui_module.getClass().getDeclaredField(field_name)
            field.setAccessible(True)
            loader = field.get(gui_module)
            field.setAccessible(False)
            loader.blockUntilLoaded()
        except (AttributeError, TypeError, RuntimeError, jpype.JException):
            pass

    def __enter__(self):
        # We need to guarantee that the right Java is used for the jar
        # before starting JVM
        ensure_java_compatibility(Path(self.jar_path))

        if jpype.isJVMStarted():
            logger.warning(
                "JVM is already running; skipping startJVM. "
                "Ensure the active JVM has '%s' on its classpath.",
                self.jar_path.as_posix(),
            )
            # A JVM cannot be replaced, so a new Java needs a new Python process
            _check_java_version(
                self.jar_path, "the JVM already running in this process", restart=True
            )
        else:
            _start_jvm(self.jar_path)

        self.openrocket_core, self.openrocket_swing = self._resolve_packages()
        self.openrocket = self.openrocket_core  # for legacy orhelper versions

        guice = jpype.JPackage("com").google.inject.Guice
        logger_factory = jpype.JPackage("org").slf4j.LoggerFactory
        logger_class = jpype.JPackage("ch").qos.logback.classic.Logger

        gui_module = self.openrocket_swing.startup.GuiModule()
        plugin_module = self.openrocket_core.plugin.PluginModule()

        injector = guice.createInjector(gui_module, plugin_module)

        app = self.openrocket_core.startup.Application
        app.setInjector(injector)

        gui_module.startLoader()
        self._block_loader(gui_module, "presetLoader")
        self._block_loader(gui_module, "motorLoader")

        root_logger = logger_factory.getLogger(logger_class.ROOT_LOGGER_NAME)
        root_logger.setLevel(self._translate_log_level())

        self.started = True
        return self

    def __exit__(self, ex_type, ex, tb):
        try:
            if jpype.isJVMStarted():
                try:
                    for window in jpype.java.awt.Window.getWindows():
                        window.dispose()
                except (AttributeError, TypeError, RuntimeError, jpype.JException):
                    pass
                # Do not call shutdownJVM() here: JPype cannot restart the JVM
        finally:
            self.started = False

    def load_doc(self, ork_filename: str):
        if not self.started:
            raise RuntimeError("OpenRocketSession has not been started")
        return orhelper.Helper(self).load_doc(ork_filename)
