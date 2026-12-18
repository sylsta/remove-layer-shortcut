# -*- coding: utf-8 -*-
"""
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
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""

from __future__ import annotations

import os
from configparser import ConfigParser
from typing import Optional, cast

from qgis.core import (
    QgsApplication,
    QgsLayerTreeNode,
    QgsMapLayer,
    QgsProject,
)
from qgis.gui import (
    QgisInterface,
    QgsLayerTreeViewIndicator,
)
from qgis.PyQt.QtCore import QCoreApplication, QModelIndex, QObject, pyqtSlot
from qgis.utils import iface

from .layer_removal import remove_layer_with_safeguards

iface = cast(QgisInterface, iface)

REMOVE_LAYER_ICON = QgsApplication.getThemeIcon("mActionRemoveLayer.svg")
# Aim to borrow translation from qgis core
REMOVE_LAYER_TOOLTIP = QCoreApplication.translate(
    "QgsMapToolIdentifyAction", "Remove Layer"
)


class RemoveLayerShortcut(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.indicators: dict[str, RemoveLayerShortcutIndicator] = {}
        # print version number in console
        config = ConfigParser()
        config.read(f"{os.path.dirname(__file__)}/metadata.txt")
        print(
            f"{config.get('general', 'name')} {config.get('general', 'version')} loaded"
        )

    def initGui(self) -> None:  # noqa N802
        project = QgsProject.instance()
        root = project.layerTreeRoot()

        project.layerWasAdded.connect(self.map_layer_added)
        project.layerWillBeRemoved.connect(self.map_layer_will_be_removed)
        root.addedChildren.connect(self.layer_tree_layer_added)
        root.willRemoveChildren.connect(self.layer_tree_layer_will_be_removed)

        for layer in project.mapLayers().values():
            self.map_layer_added(layer)

    def unload(self) -> None:
        project = QgsProject.instance()
        root = project.layerTreeRoot()

        project.layerWasAdded.disconnect(self.map_layer_added)
        project.layerWillBeRemoved.disconnect(self.map_layer_will_be_removed)
        root.addedChildren.disconnect(self.layer_tree_layer_added)
        root.willRemoveChildren.disconnect(self.layer_tree_layer_will_be_removed)

        for layer_id in list(self.indicators):
            self.map_layer_will_be_removed(layer_id)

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
            return

        iface.layerTreeView().addIndicator(layer_tree_layer, indicator)

    @pyqtSlot(str)
    def map_layer_will_be_removed(self, layer_id: str) -> None:
        try:
            indicator = self.indicators[layer_id]
        except KeyError:
            return

        layer_tree_layer = QgsProject.instance().layerTreeRoot().findLayer(layer_id)

        if layer_tree_layer:
            iface.layerTreeView().removeIndicator(layer_tree_layer, indicator)

        del self.indicators[layer_id]

        indicator.deleteLater()

    @pyqtSlot(QgsLayerTreeNode, int, int)
    def layer_tree_layer_added(
        self,
        layer_tree: QgsLayerTreeNode,
        indexFrom: int,  # noqa: N803
        indexTo: int,  # noqa: N803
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

            iface.layerTreeView().addIndicator(layer_tree_node, indicator)

    @pyqtSlot(QgsLayerTreeNode, int, int)
    def layer_tree_layer_will_be_removed(
        self,
        layer_tree: QgsLayerTreeNode,
        indexFrom: int,  # noqa: N803
        indexTo: int,  # noqa: N803
    ) -> None:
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

            iface.layerTreeView().removeIndicator(layer_tree_node, indicator)


class RemoveLayerShortcutIndicator(QgsLayerTreeViewIndicator):
    """Indicator showing the "remove layer" button next to a layer.

    One indicator exists per layer of the project; it is attached to the
    layer's node in the layers panel and removes that layer when clicked.
    """

    def __init__(self, layer_id: str) -> None:
        super().__init__()
        self.layer_id = layer_id
        self.setIcon(REMOVE_LAYER_ICON)
        self.setToolTip(REMOVE_LAYER_TOOLTIP)
        self.clicked.connect(self.remove_layer)

    def remove_layer(self, index: Optional[QModelIndex] = None) -> bool:
        """Remove the layer, with the safeguards of the native QGIS command.

        Connected to ``QgsLayerTreeViewIndicator.clicked(QModelIndex)``: the
        index is the clicked row of the layers panel. The layer is not
        removed blindly: required layers, unsaved edits, running tasks and
        the "Remove legend entries?" confirmation are handled exactly as by
        QGIS' own "Remove Layer" command (see layer_removal.py).

        :return: True when the layer was removed, False when it was kept.
        """
        return remove_layer_with_safeguards(self.layer_id, index)
