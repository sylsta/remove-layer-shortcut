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
from typing import cast
from configparser import ConfigParser
from qgis.core import (
    QgsApplication,
    QgsLayerTreeNode,
    QgsMapLayer,
    QgsProject,
    QgsVectorLayer,
)
from qgis.gui import (
    QgisInterface,
    QgsLayerTreeViewIndicator,
)
from qgis.PyQt.QtCore import QCoreApplication, QObject, pyqtSlot
from qgis.utils import iface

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
        config.read(f'{os.path.dirname(__file__)}/metadata.txt')
        print(f"{config.get('general', 'name')} {config.get('general', 'version')} loaded")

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
            print("error")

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
    """Custom indicator for the attribute shortcut plugin."""

    def __init__(self, layer_id: str) -> None:
        super().__init__()
        self.layer_id = layer_id
        self.setIcon(REMOVE_LAYER_ICON)
        self.setToolTip(REMOVE_LAYER_TOOLTIP)
        self.clicked.connect(self.remove_layer)

    def remove_layer(self) -> None:
        """Show the attribute table for the layer."""
        print("Coucou")
        layers = QgsProject.instance().mapLayers()
        try:
            layer = layers[self.layer_id]
        except KeyError:
            return
        QgsProject.instance().removeMapLayer(layer)
