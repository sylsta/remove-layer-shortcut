#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Indicator showing the "Remove Layer" button in the layers panel.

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

A QgsLayerTreeViewIndicator is the small clickable icon that QGIS draws on
the right of a row of the layers panel (QGIS uses them itself for embedded
layers, filters, edit mode...). This plugin attaches:

* one indicator per layer, which removes that layer;
* one indicator shared by every group, which removes the group of the
  clicked row with all its layers and sub-groups.

A click on either goes through the same safeguards as the native "Remove
Layer" command (see :mod:`remove_layer_shortcut.core.layer_removal`).

When the clicked entry belongs to a selection of several entries of the
layers panel, the whole selection is removed instead, as the native command
removes the selected entries; the selection is the one recorded when the
mouse button was pressed (see
:mod:`remove_layer_shortcut.gui.selection_tracker`, which explains why the
selection seen at the click is not the right one).

QGIS draws indicators and handles their clicks for any node of the tree,
groups included (QgsLayerTreeViewItemDelegate looks the indicators up by
node, whatever its type; QGIS itself puts its "embedded" indicator on groups
embedded from another project): no special support is needed for groups.
"""

from __future__ import annotations

from typing import Optional

from qgis.core import QgsApplication
from qgis.gui import QgsLayerTreeViewIndicator
from qgis.PyQt.QtCore import QCoreApplication, QModelIndex

from remove_layer_shortcut.core.layer_removal import (
    node_at_index,
    remove_group_with_safeguards,
    remove_layer_with_safeguards,
    remove_nodes_with_safeguards,
)
from remove_layer_shortcut.gui.selection_tracker import (
    SelectionTracker,
    selection_to_remove,
)

# The icon of the native "Remove Layer" action, taken from the active QGIS
# theme, so that the button looks exactly like the toolbar button of QGIS.
# getThemeIcon() needs a running QgsApplication: this module is therefore
# only imported once QGIS (or the test application) is started.
REMOVE_LAYER_ICON = QgsApplication.getThemeIcon("mActionRemoveLayer.svg")


def remove_layer_tooltip() -> str:
    """Return the tooltip of the indicator, in the language of QGIS.

    The tooltip is a string of the plugin itself, translated by the plugin's
    own translation files (resources/i18n/remove_layer_shortcut_<lang>.ts),
    in the "RemoveLayerShortcut" context shared by every string of the
    plugin. Up to version 1.3 it was borrowed from QGIS, as "Remove Layer"
    in the "QgsMapToolIdentifyAction" context; but the French .ts files of
    QGIS (i18n/qgis_fr.ts of the release-3_34, release-3_44, release-4_2 and
    master branches, checked in December 2026) have no such message, so the
    tooltip was never translated.

    This is a function, called by each new indicator, and not a constant
    computed at import time: this module is imported by remove_layer_shortcut_main before
    the plugin installs its translator, and a translation looked up at that
    moment would always give the English text.

    The context and the text are literal strings, so that pylupdate5
    (QGIS 3) and pylupdate6 (QGIS 4) can extract them.
    """
    return QCoreApplication.translate("RemoveLayerShortcut", "Remove layer")


def remove_group_tooltip() -> str:
    """Return the tooltip of the group indicator, in the language of QGIS.

    Same rules as :func:`remove_layer_tooltip`: a string of the plugin, in
    the "RemoveLayerShortcut" context, looked up when the indicator is
    created (after the plugin's translator is installed), with literal
    arguments so that pylupdate5 and pylupdate6 extract it.
    """
    return QCoreApplication.translate("RemoveLayerShortcut", "Remove group")


def remove_selection_if_clicked_in_it(
    clicked: object, tracker: Optional[SelectionTracker]
) -> Optional[bool]:
    """Remove the selection of the layers panel if the click was part of it.

    Shared by the layer and the group indicators. The selection recorded at
    the mouse press is taken from the tracker (so that it serves one click
    only); :func:`~remove_layer_shortcut.gui.selection_tracker.selection_to_remove`
    decides whether the click removes it. The selected entries then go
    through the safeguards of the native command, all together, as in
    QgisApp::removeLayer(): one refusal or one Cancel keeps every entry.
    When they are kept, the selection that the click reduced to one row is
    selected again.

    :param clicked: the layer tree node of the clicked row, or None.
    :param tracker: the tracker of the layers panel; None when the
        indicator has none (then only the clicked entry is removed).
    :return: True or False (removed or kept) when the click concerned the
        selection, None when only the clicked entry is to be removed.
    """
    if tracker is None:
        return None
    snapshot = tracker.take()
    nodes = selection_to_remove(clicked, snapshot)
    if nodes is None:
        return None
    removed = remove_nodes_with_safeguards(nodes)
    if not removed:
        tracker.restore(snapshot)
    return removed


class RemoveLayerShortcutIndicator(QgsLayerTreeViewIndicator):
    """Indicator showing the "remove layer" button next to a layer.

    One indicator exists per layer of the project; it is attached to the
    layer's node in the layers panel and removes that layer when clicked.
    """

    def __init__(
        self, layer_id: str, tracker: Optional[SelectionTracker] = None
    ) -> None:
        """Build the indicator of one layer.

        :param layer_id: id of the layer (QgsMapLayer.id()) that a click on
            this indicator removes. The id is kept rather than the layer
            itself, so that the indicator never holds a dangling reference to
            a layer deleted meanwhile.
        :param tracker: selection tracker of the layers panel; without it, a
            click removes the layer only, whatever the selection.
        """
        super().__init__()
        self.layer_id = layer_id
        self.tracker = tracker
        self.setIcon(REMOVE_LAYER_ICON)
        # Translated now, once the plugin's translator is installed.
        self.setToolTip(remove_layer_tooltip())
        self.clicked.connect(self.remove_layer)

    def remove_layer(self, index: Optional[QModelIndex] = None) -> bool:
        """Remove the layer, with the safeguards of the native QGIS command.

        Connected to ``QgsLayerTreeViewIndicator.clicked(QModelIndex)``: the
        index is the clicked row of the layers panel. The layer is not
        removed blindly: required layers, unsaved edits, running tasks and
        the "Remove legend entries?" confirmation are handled exactly as by
        QGIS' own "Remove Layer" command (see core/layer_removal.py).

        When the clicked row belongs to a selection of several entries, the
        whole selection is removed instead (see
        :func:`remove_selection_if_clicked_in_it`).

        :return: True when the layer (or the selection) was removed, False
            when it was kept.
        """
        removed = remove_selection_if_clicked_in_it(node_at_index(index), self.tracker)
        if removed is not None:
            return removed
        return remove_layer_with_safeguards(self.layer_id, index)


class RemoveGroupShortcutIndicator(QgsLayerTreeViewIndicator):
    """Indicator showing the "remove group" button next to every group.

    Unlike the layer indicator, a single instance is shared by all the
    groups of the tree: QgsLayerTreeView.addIndicator() accepts the same
    indicator on several nodes, and ``clicked(QModelIndex)`` gives the row
    that was clicked, from which the group is found. The plugin thus keeps
    no table of groups (a group has no stable id, unlike a layer), and a
    group never holds a reference to an indicator that could outlive it.
    """

    def __init__(self, tracker: Optional[SelectionTracker] = None) -> None:
        """Build the shared group indicator.

        :param tracker: selection tracker of the layers panel; without it, a
            click removes the group only, whatever the selection.
        """
        super().__init__()
        self.tracker = tracker
        self.setIcon(REMOVE_LAYER_ICON)
        self.setToolTip(remove_group_tooltip())
        self.clicked.connect(self.remove_group)

    def remove_group(self, index: Optional[QModelIndex] = None) -> bool:
        """Remove the clicked group, with the safeguards of the native command.

        Connected to ``QgsLayerTreeViewIndicator.clicked(QModelIndex)``.
        Every layer of the group, nested groups included, goes through the
        safeguards of QGIS' "Remove Layer" command: one required layer, one
        Cancel on unsaved edits or one running task keeps the whole group
        (see core/layer_removal.py).

        :param index: index of the clicked row of the layers panel. Without
            a valid index, nothing can tell which group was clicked, and
            nothing is removed.
        When the clicked row belongs to a selection of several entries, the
        whole selection is removed instead (see
        :func:`remove_selection_if_clicked_in_it`).

        :return: True when the group (or the selection) was removed, False
            when it was kept.
        """
        removed = remove_selection_if_clicked_in_it(node_at_index(index), self.tracker)
        if removed is not None:
            return removed
        return remove_group_with_safeguards(index)
