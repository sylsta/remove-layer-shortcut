# SPDX-License-Identifier: GPL-3.0-or-later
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
from urllib.parse import unquote

import pytest
from packaging.version import Version

# Folder of the plugin, as it is zipped and installed by QGIS.
REPO_DIR = Path(__file__).resolve().parents[2]
PLUGIN_DIR = REPO_DIR / "remove_layer_shortcut"
CHANGELOG_FILE = REPO_DIR / "CHANGELOG.md"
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
    assert (PLUGIN_DIR / "__about__.py").is_file()
    assert (PLUGIN_DIR / "remove_layer_shortcut_main.py").is_file()
    assert METADATA_FILE.is_file()
    # The license is at the root of the repository, as in the Oslandia
    # template: qgis-plugin-ci copies it into the zip (plugins.qgis.org
    # refuses a plugin without LICENSE).
    assert (REPO_DIR / "LICENSE").is_file()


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
    # The QGIS plugin manager also translates the tags (translatableAttributes
    # of python/pyplugin_installer/installer_data.py, 3.34 and master).
    assert metadata.get("general", "tags[fr]").strip()


def test_version_is_valid(metadata: ConfigParser) -> None:
    """The version can be parsed and compared (PEP 440, like packaging does)."""
    Version(metadata.get("general", "version"))


def test_version_is_x_y_z(metadata: ConfigParser) -> None:
    """The version has exactly three numeric parts, like the release tags.

    The package job compares it with the X.Y.Z tag being released. It was an
    expected failure while metadata.txt held the two-part version 1.3.
    """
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


# ---------------------------------------------------------------------------
# __about__: the metadata as seen by the plugin code (Oslandia template)
# ---------------------------------------------------------------------------


def test_about_module_types() -> None:
    """__about__ exposes the metadata with the types the template documents.

    Same checks as the test_plg_metadata.py of the Oslandia QGIS plugin
    template. __about__ only uses the standard library, so it is importable
    without QGIS.
    """
    from remove_layer_shortcut import __about__

    # metadata.txt and the plugin folder
    assert isinstance(__about__.PLG_METADATA_FILE, Path)
    assert __about__.PLG_METADATA_FILE.is_file()
    assert isinstance(__about__.DIR_PLUGIN_ROOT, Path)
    assert __about__.DIR_PLUGIN_ROOT.is_dir()
    assert isinstance(__about__.__plugin_md__, dict)

    # general
    for name in (
        "__author__",
        "__copyright__",
        "__email__",
        "__license__",
        "__summary__",
        "__title__",
        "__title_clean__",
        "__version__",
    ):
        assert isinstance(getattr(__about__, name), str), name
    assert isinstance(__about__.__keywords__, list)
    assert isinstance(__about__.__plugin_dependencies__, list)
    assert isinstance(__about__.__version_info__, tuple)
    assert len(__about__.__title_clean__) <= len(__about__.__title__)


def test_about_matches_metadata(metadata: ConfigParser) -> None:
    """__about__ gives the very values of metadata.txt (no second source)."""
    from remove_layer_shortcut import __about__

    general = metadata["general"]
    assert __about__.__title__ == general["name"]
    assert __about__.__version__ == general["version"]
    assert __about__.__author__ == general["author"]
    assert __about__.__uri_repository__ == general["repository"]
    assert __about__.__uri_tracker__ == general["tracker"]
    assert __about__.__keywords__ == [t.strip() for t in general["tags"].split(",")]
    assert __about__.__icon_path__.is_file()


# ---------------------------------------------------------------------------
# Changelog: CHANGELOG.md is the source, metadata.txt is filled at packaging
# ---------------------------------------------------------------------------


def test_metadata_changelog_is_left_to_packaging(metadata: ConfigParser) -> None:
    """The "changelog" key of metadata.txt is a single empty line.

    qgis-plugin-ci fills it from CHANGELOG.md when it builds the zip, by
    replacing the "changelog=" line only (``^changelog=.*$`` in
    qgispluginci/release.py): continuation lines of a text written here would
    be left behind, after the generated changelog.
    """
    assert metadata.get("general", "changelog") == ""


def test_changelog_sections_are_readable_by_qgis_plugin_ci() -> None:
    """Every X.Y.Z section of CHANGELOG.md is found by qgis-plugin-ci.

    qgis-plugin-ci (qgispluginci/changelog.py) only recognises headings
    "## X.Y.Z - YYYY-MM-DD", and a section ends at the next "##": a "###"
    sub-heading would silently cut the release notes short.
    """
    content = CHANGELOG_FILE.read_text(encoding="utf-8")
    # Headings of releases with a three-part version, as qgis-plugin-ci reads
    # them (date in ISO format, separated by " - ").
    release_heading = re.compile(r"^## (\d+\.\d+\.\d+) - (\d{4}-\d{2}-\d{2})$")
    for line in content.splitlines():
        assert not line.startswith("###"), f"sub-heading in CHANGELOG.md: {line}"
        if line.startswith("## ") and re.match(r"^## \d+\.\d+\.\d+", line):
            assert release_heading.match(line), f"malformed release heading: {line}"


# ---------------------------------------------------------------------------
# README.md: the badges
# ---------------------------------------------------------------------------

# Hosts whose links and badges name a repository or a documentation project:
# they must name this plugin, not the project the README was copied from.
PROJECT_HOSTS = (
    "gitlab.huma-num.fr",
    "github.com/sylsta",
    "readthedocs.io",
    "img.shields.io/gitlab/",
    "img.shields.io/github/",
    "img.shields.io/readthedocs/",
)


def test_readme_version_badge_reads_plugins_qgis_org() -> None:
    """The version badge of README.md is read from plugins.qgis.org.

    The badge is dynamic (shields.io "dynamic/json" on the JSON of the plugin
    page): it follows each published version by itself, so it is not compared
    with metadata.txt any more. This test checks it queries this very plugin.
    """
    readme = unquote((REPO_DIR / "README.md").read_text(encoding="utf-8"))
    slug = PLUGIN_DIR.name
    assert (
        f"img.shields.io/badge/dynamic/json?url=https://plugins.qgis.org/plugins/{slug}/json"
        in readme
    ), f"no dynamic plugins.qgis.org badge for {slug} in README.md"
    assert "query=$.latest_version" in readme, "the version badge is missing"


def test_readme_links_name_this_project() -> None:
    """The repository, CI and documentation links of README.md are this plugin's."""
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    urls = re.findall(r"https?://[^\s)\]>]+", readme)
    wrong = [
        url
        for url in urls
        if any(host in url for host in PROJECT_HOSTS)
        and not re.search(r"remove[-_]layer[-_]shortcut", unquote(url))
    ]
    assert not wrong, f"links of another project in README.md: {wrong}"


# ---------------------------------------------------------------------------
# License: GNU GPL version 3 or later, stated consistently everywhere
# ---------------------------------------------------------------------------

# SPDX identifier of the license of the plugin (https://spdx.org/licenses/).
SPDX_LINE = "# SPDX-License-Identifier: GPL-3.0-or-later"


def test_license_file_is_gpl_v3() -> None:
    """LICENSE holds the text of the GNU GPL version 3.

    "Or (at your option) any later version" is a statement of the source
    files, not of the license text itself: the text shipped is the version 3
    one, as recommended by the FSF ("How to Apply These Terms").
    """
    text = (REPO_DIR / "LICENSE").read_text(encoding="utf-8")
    assert "GNU GENERAL PUBLIC LICENSE" in text
    assert "Version 3, 29 June 2007" in text


def test_about_license_is_gpl_v3_or_later() -> None:
    """__about__ gives the SPDX identifier of the license."""
    from remove_layer_shortcut import __about__

    assert __about__.__license__ == "GPL-3.0-or-later"


def test_every_python_file_has_the_spdx_line() -> None:
    """Every Python file of the repository declares GPL-3.0-or-later.

    The line must be within the first two lines of the file (the first one
    may be a shebang or an encoding declaration), where license scanners
    such as REUSE look for it.
    """
    missing = []
    for path in sorted(REPO_DIR.glob("**/*.py")):
        relative = path.relative_to(REPO_DIR)
        # Only the files of the project: not virtual environments, caches
        # or the built documentation that may lie in the working copy.
        if relative.parts[0] not in ("remove_layer_shortcut", "scripts", "tests"):
            continue
        head = path.read_text(encoding="utf-8").splitlines()[:2]
        if SPDX_LINE not in head:
            missing.append(str(relative))
    assert not missing, f"no '{SPDX_LINE}' line in: {missing}"


def test_no_gpl_v2_left() -> None:
    """No file still announces the former "version 2 or later" license."""
    # The patterns are built from pieces, so that this very file, which
    # must name them, does not match them.
    patterns = ("either version " + "2 of the License", "GPL " + "v2")
    stale = []
    for path in sorted(REPO_DIR.glob("**/*")):
        relative = path.relative_to(REPO_DIR)
        if not path.is_file() or relative.parts[0] in (".git", "site", "public"):
            continue
        if path.suffix not in (".py", ".md", ".txt", ".yml", ".yaml", ".cfg"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if any(pattern in text for pattern in patterns):
            stale.append(str(relative))
    assert not stale, f"GPL version 2 still mentioned in: {stale}"


def test_license_badge_and_docs_say_gpl_v3_or_later() -> None:
    """The README badge, the README and the documentation agree."""
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    # shields.io writes a "-" of the badge text as "--" (SPDX identifier).
    assert "badge/license-GPL--3.0--or--later-" in readme
    assert "version 3 or (at\nyour option) any later version" in readme
    mkdocs = (REPO_DIR / "mkdocs.yml").read_text(encoding="utf-8")
    assert "GPL v3+" in mkdocs
    assert "version 3 or (at your option) any later version" in (
        REPO_DIR / "docs" / "index.md"
    ).read_text(encoding="utf-8").replace("\n", " ")
    assert "version 3 ou (à votre choix) toute version ultérieure" in (
        REPO_DIR / "docs" / "index.fr.md"
    ).read_text(encoding="utf-8").replace("\n", " ")
