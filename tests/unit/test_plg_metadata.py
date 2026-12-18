"""Unit tests of the plugin metadata and package layout.

These tests do not need QGIS: they read metadata.txt with configparser, as
QGIS and plugins.qgis.org do, and import the plugin package, whose
``__init__`` only imports PyQGIS inside ``classFactory``.

Run from the repository root::

    python -m pytest -p no:qgis tests/unit
"""

from __future__ import annotations

import re
from configparser import ConfigParser
from pathlib import Path

import pytest
from packaging.version import Version

# Folder of the plugin, as it is zipped and installed by QGIS.
PLUGIN_DIR = Path(__file__).resolve().parents[2] / "remove_layer_shortcut"
METADATA_FILE = PLUGIN_DIR / "metadata.txt"

# Range of QGIS versions the plugin is developed and tested for (project
# rule: QGIS 3.34 / Qt5 up to QGIS 4.99 / Qt6). The CI runs the QGIS tests
# in the 3.34, 3.44 and 4.x images.
QGIS_MIN_SUPPORTED = Version("3.34")
QGIS_MAX_SUPPORTED = Version("4.99")

# Keys that plugins.qgis.org refuses a plugin without (see the plugin
# metadata validator of the QGIS-Django project) plus the ones this project
# relies on (repository/tracker point to the main GitLab repository).
MANDATORY_KEYS = (
    "name",
    "description",
    "about",
    "version",
    "qgisMinimumVersion",
    "author",
    "email",
    "repository",
    "tracker",
)


@pytest.fixture(scope="module")
def metadata() -> ConfigParser:
    """Parse metadata.txt exactly once for the whole module.

    ``interpolation=None`` because the "about" texts may contain "%" signs;
    ``optionxform = str`` keeps the camelCase keys (qgisMinimumVersion...)
    instead of lower-casing them, so the tests use the documented names.
    """
    parser = ConfigParser(interpolation=None)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    with METADATA_FILE.open(encoding="utf-8") as handle:
        parser.read_file(handle)
    return parser


def test_plugin_files_exist() -> None:
    """The files QGIS needs to load and display the plugin are present."""
    assert (PLUGIN_DIR / "__init__.py").is_file()
    assert (PLUGIN_DIR / "remove_layer_shortcut.py").is_file()
    assert METADATA_FILE.is_file()
    assert (PLUGIN_DIR / "LICENSE").is_file()


@pytest.mark.parametrize("key", MANDATORY_KEYS)
def test_mandatory_key_present(metadata: ConfigParser, key: str) -> None:
    """Each mandatory key exists in [general] and is not empty."""
    assert metadata.has_option("general", key), f"{key} missing from metadata.txt"
    assert metadata.get("general", key).strip(), f"{key} is empty in metadata.txt"


def test_icon_file_exists(metadata: ConfigParser) -> None:
    """The icon named in metadata.txt is shipped in the plugin folder."""
    icon = metadata.get("general", "icon")
    assert (PLUGIN_DIR / icon).is_file(), f"icon {icon} not found in {PLUGIN_DIR}"


def test_french_translation_of_texts(metadata: ConfigParser) -> None:
    """The user-facing texts are translated in French (project i18n rule)."""
    assert metadata.get("general", "description[fr]").strip()
    assert metadata.get("general", "about[fr]").strip()


def test_version_is_valid(metadata: ConfigParser) -> None:
    """The version can be parsed and compared (PEP 440, like packaging does)."""
    Version(metadata.get("general", "version"))


@pytest.mark.xfail(
    strict=True,
    reason="metadata.txt still holds the two-part version 1.3; the next "
    "release must use X.Y.Z (the package job compares it with the X.Y.Z tag).",
)
def test_version_is_x_y_z(metadata: ConfigParser) -> None:
    """The version has exactly three numeric parts, like the release tags."""
    version = metadata.get("general", "version")
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), f"{version} is not X.Y.Z"


def test_qgis_version_range_is_ordered(metadata: ConfigParser) -> None:
    """The minimum QGIS version is lower than the maximum one."""
    minimum = Version(metadata.get("general", "qgisMinimumVersion"))
    maximum = Version(metadata.get("general", "qgisMaximumVersion"))
    assert minimum < maximum


def test_qgis_maximum_version_covers_qgis4(metadata: ConfigParser) -> None:
    """QGIS 4 (Qt6) is allowed.

    The plugin manager treats a plugin as incompatible when the running
    version is above qgisMaximumVersion (isCompatible() in
    python/pyplugin_installer/version_compare.py, checked in the 3.34, 3.44
    and 4.2 sources).
    """
    maximum = Version(metadata.get("general", "qgisMaximumVersion"))
    assert maximum == QGIS_MAX_SUPPORTED


@pytest.mark.xfail(
    strict=True,
    reason="metadata.txt still declares qgisMinimumVersion=3.16, but the "
    "plugin is only tested from QGIS 3.34 on.",
)
def test_qgis_minimum_version_is_tested(metadata: ConfigParser) -> None:
    """The minimum version declared is the oldest one the CI tests."""
    minimum = Version(metadata.get("general", "qgisMinimumVersion"))
    assert minimum == QGIS_MIN_SUPPORTED


def test_class_factory_is_exposed() -> None:
    """QGIS loads a plugin by calling ``classFactory(iface)`` on its package.

    Importing the package must not need PyQGIS (it is only imported inside
    classFactory), which is what makes this check possible without QGIS.
    """
    import remove_layer_shortcut

    assert callable(remove_layer_shortcut.classFactory)
