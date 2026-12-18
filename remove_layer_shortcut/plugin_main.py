#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Main plugin module: keeps one "Remove Layer" indicator per layer.

/***************************************************************************
Remove Layer Shortcut
                                 A QGIS plugin
A very small plugin for removing layer from map canvas by adding convenient
button directly in the layers panel.
This plugin is directly inspired by the « Attribute Table Shortcut » plugin
created by Angus McBride and uses most of its code.
See : https://plugins.qgis.org/plugins/attributeshortcut/
                              -------------------
        begin                : 2025-11-03
        git sha              : $Format:%H$
        copyright            : 2025 by Sylvain Théry - UMR 5281 ART-Dev
        email                : sylvain.thery@cnrs.fr
        based on             : Attribute Table Shortcut, by Angus McBride
                               (GPL v3), https://github.com/angusmcb/attribute-shortcut
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 3 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/

How it works
============

The plugin listens to the project and to its layer tree:

* a layer added to the project gets an indicator
  (:class:`~remove_layer_shortcut.gui.layer_tree_indicator.RemoveLayerShortcutIndicator`),
  attached to its node of the layers panel;
* a layer node added to the tree later (the layer was added without node, or
  the node was moved, which QGIS does by removing and re-inserting it) gets
  the indicator of its layer back;
* a layer node about to leave the tree loses its indicator;
* a layer about to be removed from the project loses its indicator, which is
  then deleted.
"""

from __future__ import annotations

from pathlib import Path

from qgis.core import QgsLayerTreeNode, QgsMapLayer, QgsProject, QgsSettings
from qgis.gui import QgisInterface
from qgis.PyQt.QtCore import (
    QCoreApplication,
    QLocale,
    QObject,
    QTranslator,
    pyqtSlot,
)

from remove_layer_shortcut.__about__ import DIR_PLUGIN_ROOT, __title__, __version__
from remove_layer_shortcut.gui.layer_tree_indicator import RemoveLayerShortcutIndicator

# Folder of the translations of the plugin: <name>_<language>.ts sources and
# the <name>_<language>.qm files compiled from them with lrelease. The name
# is the plugin package's folder name ("remove_layer_shortcut"), the language
# the first two letters of the QGIS locale ("fr" for "fr_FR").
DIR_I18N: Path = DIR_PLUGIN_ROOT / "resources" / "i18n"


class RemoveLayerShortcutPlugin(QObject):
    """The plugin object, built by :func:`remove_layer_shortcut.classFactory`.

    It is a QObject so that its methods can be declared as Qt slots
    (``pyqtSlot``) and connected to the signals of the project and of its
    layer tree.
    """

    def __init__(self, iface: QgisInterface) -> None:
        """Build the plugin. Nothing is shown before :meth:`initGui`.

        :param iface: the QGIS interface instance given by QGIS to
            ``classFactory()``, through which the plugin reaches the layers
            panel.
        :type iface: QgisInterface
        """
        super().__init__()
        self.iface = iface
        # Indicators of the layers of the project, by layer id.
        self.indicators: dict[str, RemoveLayerShortcutIndicator] = {}
        # Translator of the plugin's own strings; None while the plugin has
        # no translation for the language of QGIS.
        self.translator: QTranslator | None = None
        self._install_translator()

        # Print the version in the QGIS Python console / standard output,
        # as the plugin always did: handy to know which version is loaded.
        print(f"{__title__} {__version__} loaded")

    def _install_translator(self) -> None:
        """Load the translation of the plugin for the language of QGIS.

        Same logic as the Oslandia QGIS plugin template: the language is the
        one chosen in QGIS (Settings > Options > General > User interface
        translation, stored in ``locale/userLocale``), or the system one by
        default. At start-up QGIS writes the language it actually uses back
        into ``locale/userLocale``, whether the user overrode it or not
        (``main.cpp``, checked in the release-3_34 and master sources), so
        this key is always the language of the QGIS interface.

        Two kinds of texts are shown by the plugin:

        * its own strings (the tooltip of the indicator, the warning about a
          layer type that cannot leave edit mode), in the
          "RemoveLayerShortcut" translation context: they are translated by
          the .qm file loaded here;
        * the dialogs of the native "Remove Layer" command, which the plugin
          reproduces with the very source strings of QGIS (context
          "QgisApp"): they are translated by the translator that QGIS
          installs itself, and need nothing here.

        Only the first two letters of the locale are used ("fr" for "fr_FR",
        "fr_CA", "fr_BE"...): the plugin ships one translation per language,
        not per country.

        Unlike the template, the .qm file is looked up by the package's folder
        name: the template builds it from the plugin's title, lower-cased,
        which contains spaces ("remove layer shortcut_fr.qm") and never
        matches the ``remove_layer_shortcut_<lang>.ts`` files it creates.
        """
        locale: str = str(QgsSettings().value("locale/userLocale", QLocale().name()))
        language = locale[0:2]
        qm_file = DIR_I18N / f"{DIR_PLUGIN_ROOT.name}_{language}.qm"
        if not qm_file.is_file():
            # No translation for this language (or the English source
            # strings are wanted): nothing to install.
            return

        translator = QTranslator()
        if translator.load(str(qm_file.resolve())):
            QCoreApplication.installTranslator(translator)
            # Keep a reference: Qt does not own the translator, and a
            # translator collected by Python would silently stop translating.
            self.translator = translator

    def initGui(self) -> None:  # noqa: N802 - name imposed by QGIS
        """Start the plugin: connect the signals and add the indicators."""
        project = QgsProject.instance()
        root = project.layerTreeRoot()

        project.layerWasAdded.connect(self.map_layer_added)
        project.layerWillBeRemoved.connect(self.map_layer_will_be_removed)
        root.addedChildren.connect(self.layer_tree_layer_added)
        root.willRemoveChildren.connect(self.layer_tree_layer_will_be_removed)

        # Layers already in the project (plugin enabled while a project is
        # open, or QGIS started with a project) get their indicator now.
        for layer in project.mapLayers().values():
            self.map_layer_added(layer)

    def unload(self) -> None:
        """Stop the plugin: disconnect the signals, remove every indicator."""
        project = QgsProject.instance()
        root = project.layerTreeRoot()

        project.layerWasAdded.disconnect(self.map_layer_added)
        project.layerWillBeRemoved.disconnect(self.map_layer_will_be_removed)
        root.addedChildren.disconnect(self.layer_tree_layer_added)
        root.willRemoveChildren.disconnect(self.layer_tree_layer_will_be_removed)

        for layer_id in list(self.indicators):
            self.map_layer_will_be_removed(layer_id)

        # Uninstall the plugin's translator, so that a disabled (or reloaded)
        # plugin leaves no translator behind in QGIS.
        if self.translator is not None:
            QCoreApplication.removeTranslator(self.translator)
            self.translator = None

    @pyqtSlot("QgsMapLayer*")
    def map_layer_added(self, layer: QgsMapLayer) -> None:
        """Receive map layers added to the project and add indicators to them."""

        layer_id = layer.id()

        try:
            indicator = self.indicators[layer_id]
        except KeyError:
            indicator = RemoveLayerShortcutIndicator(layer_id)
            self.indicators[layer_id] = indicator

        layer_tree_layer = QgsProject.instance().layerTreeRoot().findLayer(layer_id)

        if not layer_tree_layer:
            # The layer has no node (yet): layer_tree_layer_added() attaches
            # the indicator when the node is created.
            return

        self.iface.layerTreeView().addIndicator(layer_tree_layer, indicator)

    @pyqtSlot(str)
    def map_layer_will_be_removed(self, layer_id: str) -> None:
        """Remove and delete the indicator of a layer leaving the project."""
        try:
            indicator = self.indicators[layer_id]
        except KeyError:
            return

        layer_tree_layer = QgsProject.instance().layerTreeRoot().findLayer(layer_id)

        if layer_tree_layer:
            self.iface.layerTreeView().removeIndicator(layer_tree_layer, indicator)

        del self.indicators[layer_id]

        # deleteLater() rather than an immediate deletion: the indicator may
        # be the very object whose click signal is being handled right now.
        indicator.deleteLater()

    @pyqtSlot(QgsLayerTreeNode, int, int)
    def layer_tree_layer_added(
        self,
        layer_tree: QgsLayerTreeNode,
        indexFrom: int,  # noqa: N803 - name of the Qt signal argument
        indexTo: int,  # noqa: N803 - name of the Qt signal argument
    ) -> None:
        """Receive layer tree layers added and attach indicator to them if indicator exists."""

        layer_tree_nodes = layer_tree.children()[indexFrom : indexTo + 1]

        for layer_tree_node in layer_tree_nodes:
            try:
                layer_id = layer_tree_node.layerId()
            except AttributeError:  # Not a layer node
                continue

            try:
                indicator = self.indicators[layer_id]
            except KeyError:  # No indicator for this layer
                continue

            self.iface.layerTreeView().addIndicator(layer_tree_node, indicator)

    @pyqtSlot(QgsLayerTreeNode, int, int)
    def layer_tree_layer_will_be_removed(
        self,
        layer_tree: QgsLayerTreeNode,
        indexFrom: int,  # noqa: N803 - name of the Qt signal argument
        indexTo: int,  # noqa: N803 - name of the Qt signal argument
    ) -> None:
        """Detach the indicators of layer tree layers about to be removed."""
        layer_tree_nodes = layer_tree.children()[indexFrom : indexTo + 1]

        for layer_tree_node in layer_tree_nodes:
            try:
                layer_id = layer_tree_node.layerId()
            except AttributeError:  # Not a layer node
                continue

            try:
                indicator = self.indicators[layer_id]
            except KeyError:  # No indicator for this layer
                continue

            self.iface.layerTreeView().removeIndicator(layer_tree_node, indicator)
