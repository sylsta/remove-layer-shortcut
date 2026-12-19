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
* every group of the tree carries the single group indicator
  (:class:`~remove_layer_shortcut.gui.layer_tree_indicator.RemoveGroupShortcutIndicator`);
* a node added to the tree later (the layer was added without node, a group
  was created, or a node was moved, which QGIS does by removing it and
  inserting a copy) gets its indicator back;
* a node about to leave the tree loses its indicator: QgsLayerTreeView never
  forgets the indicators of a deleted node by itself (its table is keyed by
  node address), so the plugin detaches them before the node is deleted.

The layer tree signals every node, at any depth, one by one: when a group
is inserted with its content (a group moved by drag and drop), QGIS
detaches the children of the group, inserts the group, then re-inserts the
children (``QgsLayerTreeNode::insertChildrenPrivate()``, "abandonChildren");
when a group is removed, its children are removed first, deepest first
(``QgsLayerTreeNode::removeChildrenPrivate()``). Checked in the
release-3_34 and release-4_2 sources. The root relays the signals of every
group: listening to the root is enough, and each signal concerns the given
nodes only;
* a layer about to be removed from the project loses its indicator, which is
  then deleted.

Settings
========

The settings of the plugin (Settings > Options > Remove Layer Shortcut, see
:mod:`remove_layer_shortcut.gui.dlg_settings`) say which rows get a button:
layers, groups or both, and which layer types get none. The plugin reads
them when it starts and again each time the Options dialog is closed with
OK (:meth:`RemoveLayerShortcutPlugin.apply_settings`): every node of the
tree then loses the indicator it should no longer have and gets the one it
should have, at once. The indicator of a layer is created even when its row
gets no button, so that changing the settings never needs to wait for the
layer to be added again.

A click on the button of an entry that belongs to a selection of several
entries removes the whole selection (setting "remove_selection", on by
default): the selection at the mouse press is recorded by a
:class:`~remove_layer_shortcut.gui.selection_tracker.SelectionTracker` on
the layers panel, shared by every indicator.

The plugin also adds a "Remove Layer Shortcut" entry to the Plugins menu of
QGIS, with "Settings" (opens the Options dialog on the plugin's page) and
"Help" (opens the user documentation).
"""

from __future__ import annotations

from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsLayerTreeGroup,
    QgsLayerTreeLayer,
    QgsLayerTreeNode,
    QgsMapLayer,
    QgsProject,
)
from qgis.gui import QgisInterface
from qgis.PyQt.QtCore import (
    QCoreApplication,
    QObject,
    QTranslator,
    pyqtSlot,
)
from qgis.PyQt.QtWidgets import QAction

from remove_layer_shortcut.__about__ import DIR_PLUGIN_ROOT, __title__, __version__
from remove_layer_shortcut.gui.dlg_settings import (
    OPTIONS_PAGE_NAME,
    PlgOptionsFactory,
    open_documentation,
)
from remove_layer_shortcut.gui.layer_tree_indicator import (
    RemoveGroupShortcutIndicator,
    RemoveLayerShortcutIndicator,
)
from remove_layer_shortcut.gui.selection_tracker import SelectionTracker
from remove_layer_shortcut.toolbelt.i18n import qgis_language
from remove_layer_shortcut.toolbelt.preferences import (
    PlgOptionsManager,
    PlgSettingsStructure,
)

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
        # The group indicator is shared by every group; it is created by
        # initGui (after the translator, so that its tooltip is translated)
        # and deleted by unload.
        self.group_indicator: RemoveGroupShortcutIndicator | None = None
        # Translator of the plugin's own strings; None while the plugin has
        # no translation for the language of QGIS.
        self.translator: QTranslator | None = None
        self._install_translator()
        # Settings of the plugin, read again by apply_settings() when the
        # user changes them.
        self.settings: PlgSettingsStructure = PlgOptionsManager.get_plg_settings()
        # Factory of the settings page and actions of the Plugins menu,
        # created by initGui and removed by unload.
        self.options_factory: PlgOptionsFactory | None = None
        self.menu_actions: list[QAction] = []
        # Records the selection of the layers panel at each mouse press, for
        # the indicators (a click on an entry of a selection removes the
        # whole selection). Created by initGui, removed by unload.
        self.selection_tracker: SelectionTracker | None = None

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
        # Read in one place for the whole plugin (see toolbelt.i18n).
        language = qgis_language()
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

        # Settings page in Settings > Options. The factory gives each page
        # the apply_settings() callback, run when the dialog is closed with OK.
        self.options_factory = PlgOptionsFactory(on_applied=self.apply_settings)
        self.iface.registerOptionsWidgetFactory(self.options_factory)
        self._add_menu_actions()

        # Before any indicator is created: they all share the tracker.
        self.selection_tracker = SelectionTracker(
            self.iface.layerTreeView(), enabled=self.settings.remove_selection
        )

        # Layers already in the project (plugin enabled while a project is
        # open, or QGIS started with a project) get their indicator now.
        self.group_indicator = RemoveGroupShortcutIndicator(self.selection_tracker)

        for layer in project.mapLayers().values():
            self.map_layer_added(layer)
        for node in self._all_nodes(root):
            self._attach_indicator(node)

    def unload(self) -> None:
        """Stop the plugin: disconnect the signals, remove every indicator."""
        project = QgsProject.instance()
        root = project.layerTreeRoot()

        project.layerWasAdded.disconnect(self.map_layer_added)
        project.layerWillBeRemoved.disconnect(self.map_layer_will_be_removed)
        root.addedChildren.disconnect(self.layer_tree_layer_added)
        root.willRemoveChildren.disconnect(self.layer_tree_layer_will_be_removed)

        for node in self._all_nodes(root):
            self._detach_indicator(node)
        for layer_id in list(self.indicators):
            self.map_layer_will_be_removed(layer_id)
        if self.group_indicator is not None:
            self.group_indicator.deleteLater()
            self.group_indicator = None
        if self.selection_tracker is not None:
            self.selection_tracker.uninstall()
            self.selection_tracker.deleteLater()
            self.selection_tracker = None

        # Settings page and menu entries: QGIS keeps both until they are
        # removed, even once the plugin is disabled.
        if self.options_factory is not None:
            self.iface.unregisterOptionsWidgetFactory(self.options_factory)
            self.options_factory = None
        for action in self.menu_actions:
            self.iface.removePluginMenu(__title__, action)
            action.deleteLater()
        self.menu_actions = []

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
            indicator = RemoveLayerShortcutIndicator(layer_id, self.selection_tracker)
            self.indicators[layer_id] = indicator

        layer_tree_layer = QgsProject.instance().layerTreeRoot().findLayer(layer_id)

        if not layer_tree_layer:
            # The layer has no node (yet): layer_tree_layer_added() attaches
            # the indicator when the node is created.
            return

        # Through _attach_indicator(), which applies the settings (buttons
        # on layers, excluded layer types).
        self._attach_indicator(layer_tree_layer)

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

    @staticmethod
    def _all_nodes(group: QgsLayerTreeGroup) -> list[QgsLayerTreeNode]:
        """List every node below ``group``, at any depth, parents first.

        Used when the plugin starts and stops, to reach the nodes that were
        already in the tree (afterwards, the layer tree signals each node).
        """
        nodes: list[QgsLayerTreeNode] = []
        for child in group.children():
            nodes.append(child)
            if isinstance(child, QgsLayerTreeGroup):
                nodes.extend(RemoveLayerShortcutPlugin._all_nodes(child))
        return nodes

    def _attach_indicator(self, node: QgsLayerTreeNode) -> None:
        """Attach the plugin's indicator to one node of the tree.

        A layer node gets the indicator of its layer, if the layer has one
        (a layer node may briefly exist before its layer is added to the
        project: :meth:`map_layer_added` attaches it then). A group node gets
        the shared group indicator. QgsLayerTreeView.addIndicator() ignores
        an indicator already attached to the node.

        The settings come first: no indicator is attached to a layer node
        when layers get no button or when the layer's type is excluded, nor
        to a group node when groups get no button.
        """
        view = self.iface.layerTreeView()
        if isinstance(node, QgsLayerTreeLayer):
            indicator = self.indicators.get(node.layerId())
            if indicator is not None and self.settings.layer_has_button(node.layer()):
                view.addIndicator(node, indicator)
        elif (
            isinstance(node, QgsLayerTreeGroup)
            and self.group_indicator is not None
            and self.settings.groups_have_button
        ):
            view.addIndicator(node, self.group_indicator)

    def _detach_indicator(self, node: QgsLayerTreeNode) -> None:
        """Detach the plugin's indicator from one node of the tree.

        Called before the node is deleted, so that the layers panel keeps
        no indicator registered for a node that no longer exists.
        QgsLayerTreeView.removeIndicator() ignores an indicator that is not
        attached to the node.
        """
        view = self.iface.layerTreeView()
        if isinstance(node, QgsLayerTreeLayer):
            indicator = self.indicators.get(node.layerId())
            if indicator is not None:
                view.removeIndicator(node, indicator)
        elif isinstance(node, QgsLayerTreeGroup) and self.group_indicator is not None:
            view.removeIndicator(node, self.group_indicator)

    def apply_settings(self) -> None:
        """Read the settings again and update every row of the layers panel.

        Called by the settings page once its settings are saved. Each node
        of the tree loses the plugin's indicator, then gets it back if the
        new settings give it a button: QgsLayerTreeView ignores the removal
        of an indicator that is not attached, and redraws the rows whose
        indicators changed.
        """
        self.settings = PlgOptionsManager.get_plg_settings()
        if self.selection_tracker is not None:
            self.selection_tracker.enabled = self.settings.remove_selection
        for node in self._all_nodes(QgsProject.instance().layerTreeRoot()):
            self._detach_indicator(node)
            self._attach_indicator(node)

    def _add_menu_actions(self) -> None:
        """Add "Settings" and "Help" to the plugin's entry of the Plugins menu.

        The texts are strings of the plugin, looked up now that its
        translator is installed. The icons are those of QGIS' own settings
        and help actions.
        """
        parent = self.iface.mainWindow()

        action_settings = QAction(
            QgsApplication.getThemeIcon("console/iconSettingsConsole.svg"),
            QCoreApplication.translate("RemoveLayerShortcut", "Settings"),
            parent,
        )
        # Opens Settings > Options directly on the plugin's page.
        action_settings.triggered.connect(
            lambda: self.iface.showOptionsDialog(parent, OPTIONS_PAGE_NAME)
        )

        action_help = QAction(
            QgsApplication.getThemeIcon("mActionHelpContents.svg"),
            QCoreApplication.translate("RemoveLayerShortcut", "Help"),
            parent,
        )
        action_help.triggered.connect(lambda: open_documentation())

        for action in (action_settings, action_help):
            self.iface.addPluginToMenu(__title__, action)
            self.menu_actions.append(action)

    @pyqtSlot(QgsLayerTreeNode, int, int)
    def layer_tree_layer_added(
        self,
        layer_tree: QgsLayerTreeNode,
        indexFrom: int,  # noqa: N803 - name of the Qt signal argument
        indexTo: int,  # noqa: N803 - name of the Qt signal argument
    ) -> None:
        """Attach the indicators of the nodes added to the tree.

        The root relays the ``addedChildren`` signal of every group of the
        tree, whatever its depth: ``layer_tree`` is the group that received
        the new children, ``indexFrom`` and ``indexTo`` their positions.
        """
        for layer_tree_node in layer_tree.children()[indexFrom : indexTo + 1]:
            self._attach_indicator(layer_tree_node)

    @pyqtSlot(QgsLayerTreeNode, int, int)
    def layer_tree_layer_will_be_removed(
        self,
        layer_tree: QgsLayerTreeNode,
        indexFrom: int,  # noqa: N803 - name of the Qt signal argument
        indexTo: int,  # noqa: N803 - name of the Qt signal argument
    ) -> None:
        """Detach the indicators of the nodes about to leave the tree.

        Same relay as :meth:`layer_tree_layer_added`; the children of a
        removed group are signalled (and detached) before the group itself.
        """
        for layer_tree_node in layer_tree.children()[indexFrom : indexTo + 1]:
            self._detach_indicator(layer_tree_node)
