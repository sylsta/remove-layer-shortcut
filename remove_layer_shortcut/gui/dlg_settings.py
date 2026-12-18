#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Settings page of the plugin, in Settings > Options of QGIS.

This module follows ``gui/dlg_settings.py`` of the Oslandia QGIS plugin
template (https://gitlab.com/Oslandia/qgis/template-qgis-plugin):

* :class:`ConfigOptionsPage` is the page itself, a ``QgsOptionsPageWidget``
  whose widgets come from ``dlg_settings.ui`` (Qt Designer);
* :class:`PlgOptionsFactory` is the ``QgsOptionsWidgetFactory`` that the
  plugin registers with ``iface.registerOptionsWidgetFactory()``: QGIS asks
  it for a new page each time its Options dialog opens, and shows the page
  under the plugin's title, with the plugin's icon.

QGIS calls :meth:`ConfigOptionsPage.apply` when the Options dialog is closed
with OK; nothing is saved on Cancel. The plugin gives the factory a
callback, run after each ``apply()``, which adds or removes the buttons of
the layers panel at once: no restart of QGIS is needed.

Behaviour checked in the QGIS sources (release-3_34 and release-4_2):
``QgsOptionsPageWidget.apply()`` is pure virtual and called on OK
(``QgsOptions::saveOptions()``); ``iface.showOptionsDialog(parent,
currentPage)`` opens the dialog on the page whose widget's ``objectName``
equals ``currentPage`` (``QgsOptions::setCurrentPage()``).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Optional

from qgis.core import QgsApplication
from qgis.gui import QgsOptionsPageWidget, QgsOptionsWidgetFactory
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QCoreApplication, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon
from qgis.PyQt.QtWidgets import QCheckBox, QWidget

from remove_layer_shortcut.__about__ import (
    __icon_path__,
    __title__,
    __title_clean__,
    __uri_homepage__,
    __version__,
)
from remove_layer_shortcut.toolbelt.i18n import qgis_language
from remove_layer_shortcut.toolbelt.preferences import (
    BUTTONS_ON_BOTH,
    BUTTONS_ON_GROUPS,
    BUTTONS_ON_LAYERS,
    EXCLUDABLE_LAYER_TYPES,
    PlgOptionsManager,
    PlgSettingsStructure,
    join_layer_types,
)

# Object name of the settings page: iface.showOptionsDialog() opens the
# Options dialog on the page whose widget has this object name.
OPTIONS_PAGE_NAME = f"mOptionsPage{__title_clean__}"

# Form of the page, loaded from the .ui file next to this module.
UI_FILE: Path = Path(__file__).parent / f"{Path(__file__).stem}.ui"


def layer_type_labels() -> dict[str, str]:
    """Return the label of each excludable layer type, in the language of QGIS.

    The labels are strings of the plugin (context "RemoveLayerShortcut"),
    looked up when the page is built, once the plugin's translator is
    installed. The context and the texts are literal strings, so that
    pylupdate5 and pylupdate6 can extract them.

    :return: one label per name of :data:`EXCLUDABLE_LAYER_TYPES`.
    """
    return {
        "Vector": QCoreApplication.translate("RemoveLayerShortcut", "Vector layers"),
        "Raster": QCoreApplication.translate("RemoveLayerShortcut", "Raster layers"),
        "Mesh": QCoreApplication.translate("RemoveLayerShortcut", "Mesh layers"),
        "VectorTile": QCoreApplication.translate(
            "RemoveLayerShortcut", "Vector tile layers"
        ),
        "PointCloud": QCoreApplication.translate(
            "RemoveLayerShortcut", "Point cloud layers"
        ),
        "TiledScene": QCoreApplication.translate(
            "RemoveLayerShortcut", "Tiled scene layers"
        ),
        "Annotation": QCoreApplication.translate(
            "RemoveLayerShortcut", "Annotation layers"
        ),
        "Plugin": QCoreApplication.translate("RemoveLayerShortcut", "Plugin layers"),
    }


def documentation_url(page: str = "") -> str:
    """Return the URL of a page of the user documentation on Read the Docs.

    The documentation is built in English and in French (mkdocs-static-i18n,
    "suffix" structure): the French pages live under ``fr/``. The French
    pages are chosen when QGIS runs in French (``locale/userLocale``, which
    QGIS always fills with the language of its interface, see
    ``remove_layer_shortcut.toolbelt.i18n``).

    The homepage of ``metadata.txt`` is the root of the Read the Docs site,
    which redirects to the default version; a page inside the site needs the
    full path of that version (``en/latest/``): Read the Docs only redirects
    the root.

    :param page: path of the page inside the site, such as ``"settings/"``;
        an empty string for the home page.
    """
    # Same language as the plugin's translation (toolbelt.i18n).
    language_folder = "fr/" if qgis_language() == "fr" else ""
    return f"{__uri_homepage__.rstrip('/')}/en/latest/{language_folder}{page}"


def open_documentation(page: str = "") -> None:
    """Open a page of the user documentation in the web browser."""
    QDesktopServices.openUrl(QUrl(documentation_url(page)))


# The form class generated from the .ui file. loadUiType() is used rather
# than loadUi(file, self), so that the page is an instance of a real Python
# class whose widgets are known attributes (opt_buttons_both...).
FORM_CLASS, _ = uic.loadUiType(str(UI_FILE))


class ConfigOptionsPage(FORM_CLASS, QgsOptionsPageWidget):
    """The plugin's page in the Options dialog of QGIS."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        on_applied: Optional[Callable[[], None]] = None,
    ) -> None:
        """Build the page and show the stored settings.

        :param parent: the Options dialog (given by QGIS to the factory).
        :param on_applied: called after the settings were saved by
            :meth:`apply`, so that the plugin updates the layers panel.
        """
        super().__init__(parent)
        self.setupUi(self)
        self.setObjectName(OPTIONS_PAGE_NAME)
        self.on_applied = on_applied

        self.lbl_title.setText(f"{__title__} - {__version__}")

        # One check box per excludable layer type, two per line, named
        # opt_type_<name> (e.g. opt_type_Raster) so that tests can find them.
        labels = layer_type_labels()
        self.layer_type_boxes: dict[str, QCheckBox] = {}
        for position, name in enumerate(EXCLUDABLE_LAYER_TYPES):
            box = QCheckBox(labels[name], self.grp_layer_types)
            box.setObjectName(f"opt_type_{name}")
            self.lay_layer_types.addWidget(box, position // 2, position % 2)
            self.layer_type_boxes[name] = box

        # The layer types only matter when layers have a button.
        self.opt_buttons_groups.toggled.connect(self._update_enabled_state)

        self.btn_help.setIcon(QIcon(QgsApplication.iconPath("mActionHelpContents.svg")))
        self.btn_help.clicked.connect(lambda: open_documentation("settings/"))
        self.btn_reset.setIcon(QIcon(QgsApplication.iconPath("mActionUndo.svg")))
        self.btn_reset.clicked.connect(self.on_reset_settings)

        self.load_settings()

    def _update_enabled_state(self) -> None:
        """Enable the layer types only when layer rows get a button."""
        self.grp_layer_types.setEnabled(not self.opt_buttons_groups.isChecked())

    def settings_from_form(self) -> PlgSettingsStructure:
        """Return the settings shown by the form (not saved yet)."""
        settings = PlgOptionsManager.get_plg_settings()
        if self.opt_buttons_layers.isChecked():
            settings.buttons_on = BUTTONS_ON_LAYERS
        elif self.opt_buttons_groups.isChecked():
            settings.buttons_on = BUTTONS_ON_GROUPS
        else:
            settings.buttons_on = BUTTONS_ON_BOTH
        settings.excluded_layer_types = join_layer_types(
            {name for name, box in self.layer_type_boxes.items() if box.isChecked()}
        )
        settings.remove_selection = self.opt_remove_selection.isChecked()
        return settings

    def load_settings(self, settings: Optional[PlgSettingsStructure] = None) -> None:
        """Show settings in the form.

        :param settings: the settings to show; the stored ones by default.
        """
        if settings is None:
            settings = PlgOptionsManager.get_plg_settings()
        {
            BUTTONS_ON_LAYERS: self.opt_buttons_layers,
            BUTTONS_ON_GROUPS: self.opt_buttons_groups,
        }.get(settings.buttons_on, self.opt_buttons_both).setChecked(True)
        excluded = settings.excluded_layer_type_names
        for name, box in self.layer_type_boxes.items():
            box.setChecked(name in excluded)
        self.opt_remove_selection.setChecked(settings.remove_selection)
        self._update_enabled_state()

    def apply(self) -> None:
        """Save the settings of the form (QGIS calls it on OK).

        The layers panel is then updated through ``on_applied``.
        """
        PlgOptionsManager.save_from_object(self.settings_from_form())
        if self.on_applied is not None:
            self.on_applied()

    def on_reset_settings(self) -> None:
        """Show the default settings in the form.

        As every other change of the page, the defaults are saved only when
        the Options dialog is closed with OK (the template saves them at
        once, which Cancel could then not undo).
        """
        self.load_settings(PlgSettingsStructure())


class PlgOptionsFactory(QgsOptionsWidgetFactory):
    """Factory of the plugin's page, registered in the Options dialog of QGIS."""

    def __init__(self, on_applied: Optional[Callable[[], None]] = None) -> None:
        """Build the factory.

        :param on_applied: given to each page, called after its settings
            were saved.
        """
        super().__init__()
        self.on_applied = on_applied

    def icon(self) -> QIcon:
        """Return the plugin's icon, shown next to the page title."""
        return QIcon(str(__icon_path__))

    def createWidget(  # noqa: N802 - name imposed by QGIS
        self, parent: Optional[QWidget] = None
    ) -> ConfigOptionsPage:
        """Build a new page for the Options dialog being opened."""
        return ConfigOptionsPage(parent, self.on_applied)

    def title(self) -> str:
        """Return the title of the page in the Options dialog."""
        return __title__
