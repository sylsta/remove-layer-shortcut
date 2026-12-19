#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Metadata about the plugin, read from ``metadata.txt``.

This module follows the ``__about__.py`` of the Oslandia QGIS plugin template
(https://gitlab.com/Oslandia/qgis/template-qgis-plugin): ``metadata.txt`` is
the single source of truth of the plugin's name, version, author, links...
and every other module (remove_layer_shortcut_main, tests, scripts) reads them from here
instead of parsing the file again or hard-coding them.

This module must stay importable WITHOUT PyQGIS: the unit tests import it in
a plain Python image, and the release tooling may run it as a script::

    python remove_layer_shortcut/__about__.py

See also: https://packaging.python.org/guides/single-sourcing-package-version/
"""

# ############################################################################
# ########## Libraries #############
# ##################################

# standard library
from configparser import ConfigParser
from datetime import date
from pathlib import Path

# ############################################################################
# ########## Globals ###############
# ##################################

__all__: list = [
    "__author__",
    "__copyright__",
    "__email__",
    "__license__",
    "__summary__",
    "__title__",
    "__uri__",
    "__version__",
]

# Folder of the plugin package (the one QGIS installs and loads), and its
# metadata.txt file, which QGIS and plugins.qgis.org read as well.
DIR_PLUGIN_ROOT: Path = Path(__file__).parent
PLG_METADATA_FILE: Path = DIR_PLUGIN_ROOT.resolve() / "metadata.txt"


# ############################################################################
# ########## Functions #############
# ##################################


def plugin_metadata_as_dict() -> dict:
    """Read the plugin's metadata.txt and return it as a Python dict.

    ``interpolation=None`` because the texts (``about``...) may contain
    ``%`` signs, which the default ConfigParser interpolation would reject.
    Note that ConfigParser lower-cases the keys: ``qgisMinimumVersion`` is
    available as ``qgisminimumversion``.

    :raises FileNotFoundError: if metadata.txt is not found.
    :return: one dict per section of metadata.txt, keyed by section name.
    :rtype: dict
    """
    config = ConfigParser(interpolation=None)
    if PLG_METADATA_FILE.is_file():
        config.read(PLG_METADATA_FILE.resolve(), encoding="UTF-8")
        return {s: dict(config.items(s)) for s in config.sections()}
    else:
        raise FileNotFoundError(
            f"Plugin metadata.txt not found at: {PLG_METADATA_FILE.resolve()}"
        )


# ############################################################################
# ########## Variables #############
# ##################################

# The whole metadata.txt, as a dict of dicts.
__plugin_md__: dict = plugin_metadata_as_dict()

__author__: str = __plugin_md__.get("general").get("author")
# First release of the plugin: November 2025.
__copyright__: str = "2025 - {0}, {1}".format(date.today().year, __author__)
__email__: str = __plugin_md__.get("general").get("email")
__icon_path__: Path = DIR_PLUGIN_ROOT.resolve() / __plugin_md__.get("general").get(
    "icon"
)
# The tags of metadata.txt, as a list of keywords. (The Oslandia template
# splits the "repository" value here, which is a known slip of the template:
# the keywords are the "tags".)
__keywords__: list = [
    t.strip() for t in __plugin_md__.get("general").get("tags", "").split(",")
]
# License of the plugin, as an SPDX identifier (https://spdx.org/licenses/):
# GNU GPL version 3 or (at your option) any later version. It is the
# identifier written at the top of every Python module, and LICENSE holds
# the text of the GPL version 3. The plugin is based on Attribute Table
# Shortcut by Angus McBride, itself distributed under the GPL version 3.
__license__: str = "GPL-3.0-or-later"
__plugin_dependencies__ = [
    dep.strip()
    for dep in __plugin_md__.get("general").get("plugin_dependencies", "").split(",")
    if dep.strip()
]
__summary__: str = "{}\n{}".format(
    __plugin_md__.get("general").get("description"),
    __plugin_md__.get("general").get("about"),
)

__title__: str = __plugin_md__.get("general").get("name")
# Name without spaces nor punctuation ("RemoveLayerShortcut"), usable as an
# identifier (settings group, object name...).
__title_clean__: str = "".join(e for e in __title__ if e.isalnum())

__uri_homepage__: str = __plugin_md__.get("general").get("homepage")
__uri_repository__: str = __plugin_md__.get("general").get("repository")
__uri_tracker__: str = __plugin_md__.get("general").get("tracker")
__uri__: str = __uri_repository__

__version__: str = __plugin_md__.get("general").get("version")
# Version as a tuple of ints (and strings for a pre-release suffix), handy to
# compare versions: "1.4.0" -> (1, 4, 0), "1.4.0-beta1" -> (1, 4, 0, "beta1").
__version_info__: tuple = tuple(
    [
        int(num) if num.isdigit() else num
        for num in __version__.replace("-", ".", 1).split(".")
    ]
)

# ############################################################################
# ##### Main #######################
# ##################################
if __name__ == "__main__":
    # Print the metadata, e.g. to check them in a CI job before a release.
    plugin_md = plugin_metadata_as_dict()
    assert isinstance(plugin_md, dict)
    assert plugin_md.get("general").get("name") == __title__
    print(f"Plugin: {__title__}")
    print(f"By: {__author__}")
    print(f"Version: {__version__}")
    print(f"Description: {__summary__}")
    print(f"Icon: {__icon_path__}")
    print(
        "For: %s > QGIS > %s"
        % (
            plugin_md.get("general").get("qgisminimumversion"),
            plugin_md.get("general").get("qgismaximumversion"),
        )
    )
    print(__title_clean__)
    print(f"Depends on other plugins: {__plugin_dependencies__}")
