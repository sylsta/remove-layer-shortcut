#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Settings of the plugin, stored in the QGIS user profile (QgsSettings).

This module follows ``toolbelt/preferences.py`` of the Oslandia QGIS plugin
template (https://gitlab.com/Oslandia/qgis/template-qgis-plugin):

* :class:`PlgSettingsStructure` is a dataclass that lists every setting with
  its default value: the defaults are written in one place only;
* :class:`PlgOptionsManager` reads and writes them with ``QgsSettings``, in
  the group named after the plugin's title ("Remove Layer Shortcut"), that
  is in the ``[Remove%20Layer%20Shortcut]`` section of the ``QGIS3.ini`` file
  of the user profile (QGIS 3 and QGIS 4 alike).

Differences with the template:

* the template reads the type of each field from its annotation
  (``dataclasses.fields(...)[i].type``), which is a *string* as soon as a
  module uses ``from __future__ import annotations``; the type given to
  ``QgsSettings.value()`` is therefore taken from the default value of the
  field, which is always a real type;
* no environment variable can override a setting (the template's
  ``PlgEnvVariableSettings``): the plugin has no use for it;
* the template's ``debug_mode`` setting is left out: the plugin logs
  nothing.

The excluded layer types are stored as a comma-separated list of the
*names* of the ``Qgis.LayerType`` members ("Raster,Mesh"), not as their
numeric values: a name reads the same with PyQt5 (QGIS 3) and PyQt6
(QGIS 4), whose enums do not convert to int the same way, and a string
avoids the ``QStringList`` that ``QgsSettings`` returns as a plain ``str``
when it has a single item.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any

from qgis.core import Qgis, QgsMapLayer, QgsSettings

from remove_layer_shortcut.__about__ import __title__, __version__

# ############################################################################
# ########## Globals ###############
# ##################################

# Values of the "buttons_on" setting: which rows of the layers panel get a
# remove button.
BUTTONS_ON_BOTH = "both"
BUTTONS_ON_LAYERS = "layers"
BUTTONS_ON_GROUPS = "groups"
BUTTONS_ON_VALUES: tuple[str, ...] = (
    BUTTONS_ON_BOTH,
    BUTTONS_ON_LAYERS,
    BUTTONS_ON_GROUPS,
)

# Names of the members of Qgis.LayerType that the user can exclude, in the
# order of the settings page. These are the layer types that have a node of
# their own in the layers panel, with the plugin's button on it. The names
# were checked in src/core/qgis.h of the release-3_34 and release-4_2
# branches: Vector, Raster, Plugin, Mesh, VectorTile, Annotation,
# PointCloud, Group and TiledScene in both.
#
# "Group" is left out on purpose: a group layer (QgsGroupLayer, "Set Group
# Layer" in QGIS) is drawn by a *group* of the layers panel, whose button is
# governed by the "buttons_on" setting; excluding the "Group" layer type
# would read as "no button on groups" and do something else.
EXCLUDABLE_LAYER_TYPES: tuple[str, ...] = (
    "Vector",
    "Raster",
    "Mesh",
    "VectorTile",
    "PointCloud",
    "TiledScene",
    "Annotation",
    "Plugin",
)


def layer_type_name(layer: QgsMapLayer) -> str:
    """Return the name of the ``Qgis.LayerType`` member of a layer ("Raster").

    The type is compared with each member of ``Qgis.LayerType`` rather than
    read from ``.name``: the scoped enums of PyQGIS are Python enums with
    PyQt6, but not with every PyQt5 build of QGIS 3, while ``==`` works with
    both.

    :param layer: any map layer.
    :return: the name of its type, or an empty string for a type unknown to
        this version of the plugin.
    """
    layer_type = layer.type()
    for name in (*EXCLUDABLE_LAYER_TYPES, "Group"):
        member = getattr(Qgis.LayerType, name, None)
        if member is not None and layer_type == member:
            return name
    return ""


def join_layer_types(names: list[str] | set[str] | tuple[str, ...]) -> str:
    """Turn layer type names into the stored value ("Raster,Mesh").

    Unknown names are dropped and the order of :data:`EXCLUDABLE_LAYER_TYPES`
    is used, so that the same choice is always stored the same way.
    """
    return ",".join(name for name in EXCLUDABLE_LAYER_TYPES if name in names)


def split_layer_types(value: str) -> set[str]:
    """Turn the stored value ("Raster,Mesh") into a set of layer type names.

    Names that this version does not know (written by a later version, or by
    hand) are ignored.
    """
    return {
        name.strip()
        for name in str(value or "").split(",")
        if name.strip() in EXCLUDABLE_LAYER_TYPES
    }


# ############################################################################
# ########## Classes ###############
# ##################################


@dataclass
class PlgSettingsStructure:
    """The settings of the plugin, with their default values.

    The defaults give a button to every layer and every group, as before
    the plugin had settings. The removal of the whole selection is on by
    default: it is what the native "Remove Layer/Group" command does with
    the selected entries.
    """

    # Rows of the layers panel that get a button: BUTTONS_ON_BOTH,
    # BUTTONS_ON_LAYERS or BUTTONS_ON_GROUPS.
    buttons_on: str = BUTTONS_ON_BOTH
    # Layer types whose layers get no button, as stored: comma-separated
    # names of Qgis.LayerType members (see split_layer_types()).
    excluded_layer_types: str = ""
    # A click on the button of an entry that belongs to a selection of
    # several entries removes the whole selection (the entries selected when
    # the mouse button was pressed), as the native "Remove Layer/Group"
    # command removes the selected entries. Off: the button removes its own
    # entry only, whatever the selection.
    remove_selection: bool = True
    # Version of the plugin that saved the settings, as in the template:
    # lets a later version convert settings written by an older one.
    version: str = __version__

    @property
    def layers_have_button(self) -> bool:
        """Whether layer rows get a button (whatever their type)."""
        return self.buttons_on in (BUTTONS_ON_BOTH, BUTTONS_ON_LAYERS)

    @property
    def groups_have_button(self) -> bool:
        """Whether group rows get a button."""
        return self.buttons_on in (BUTTONS_ON_BOTH, BUTTONS_ON_GROUPS)

    @property
    def excluded_layer_type_names(self) -> set[str]:
        """The excluded layer types, as a set of ``Qgis.LayerType`` names."""
        return split_layer_types(self.excluded_layer_types)

    def layer_has_button(self, layer: QgsMapLayer | None) -> bool:
        """Whether the row of ``layer`` gets a button.

        :param layer: the layer of a layer row; None when the row's layer is
            not loaded (yet): such a row gets no button.
        """
        if layer is None or not self.layers_have_button:
            return False
        return layer_type_name(layer) not in self.excluded_layer_type_names


class PlgOptionsManager:
    """Read and write the plugin's settings with QgsSettings."""

    @staticmethod
    def get_plg_settings() -> PlgSettingsStructure:
        """Read every setting, falling back on its default value.

        A stored value that cannot be used (an unknown ``buttons_on`` value,
        written by hand or by a later version) is replaced by the default,
        so that the plugin always gets a valid structure.

        :return: the current settings.
        """
        defaults = PlgSettingsStructure()
        settings = QgsSettings()
        settings.beginGroup(__title__)
        values: dict[str, Any] = {}
        try:
            for field in fields(PlgSettingsStructure):
                default = getattr(defaults, field.name)
                try:
                    values[field.name] = settings.value(
                        field.name, default, type=type(default)
                    )
                except TypeError:
                    # A value that cannot be converted to the expected type.
                    values[field.name] = default
        finally:
            settings.endGroup()

        options = PlgSettingsStructure(**values)
        if options.buttons_on not in BUTTONS_ON_VALUES:
            options.buttons_on = defaults.buttons_on
        options.excluded_layer_types = join_layer_types(
            options.excluded_layer_type_names
        )
        return options

    @staticmethod
    def save_from_object(plugin_settings_obj: PlgSettingsStructure) -> None:
        """Write every setting of ``plugin_settings_obj`` into QgsSettings.

        :param plugin_settings_obj: the settings to store; its ``version`` is
            replaced by the running version of the plugin.
        """
        plugin_settings_obj.version = __version__
        settings = QgsSettings()
        settings.beginGroup(__title__)
        try:
            for key, value in asdict(plugin_settings_obj).items():
                settings.setValue(key, value)
        finally:
            settings.endGroup()

    @staticmethod
    def reset() -> None:
        """Remove every stored setting: the defaults apply again."""
        settings = QgsSettings()
        settings.beginGroup(__title__)
        try:
            for field in fields(PlgSettingsStructure):
                settings.remove(field.name)
        finally:
            settings.endGroup()
