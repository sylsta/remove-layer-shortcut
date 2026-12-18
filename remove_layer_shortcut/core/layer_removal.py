# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
/***************************************************************************
Remove Layer Shortcut
                                 A QGIS plugin
Removal of a layer with the same safeguards as the native QGIS command.
                              -------------------
        begin                : 2026-12-18
        copyright            : 2026 by Sylvain Théry - UMR 5281 ART-Dev
        email                : sylvain.thery@cnrs.fr
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 3 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/

Why this module exists
======================

Before this module, a click on the indicator called
``QgsProject.removeMapLayer()`` directly. That bypasses every safeguard that
QGIS applies when the user removes a layer with its own "Remove Layer"
command (Ctrl+D, the layers panel context menu or the toolbar button), and
it could silently destroy unsaved edits.

The native command is ``QgisApp::removeLayer()`` in ``src/app/qgisapp.cpp``.
Its logic was read in the QGIS sources of the branches ``release-3_34``,
``release-3_44``, ``release-4_2`` and ``master`` (December 2026): it is the
same in all of them, only the code formatting changes. In that order, it:

1. refuses to remove a layer that is not flagged ``QgsMapLayer.Removable``
   (a "required" layer, see Project Properties > Data Sources), with a
   "Required Layers" warning;
2. for a layer in edit mode, calls ``QgisApp::toggleEditing(layer, true)``:
   when the layer (or its transaction group) holds unsaved changes, the user
   is asked "Save", "Discard" or "Cancel"; "Cancel" (or a failed commit or
   rollback) stops the removal. Without changes, edit mode is simply left;
3. refuses to remove a layer used by a task of the task manager, with an
   "Active Tasks" warning;
4. asks "Remove N legend entries?" (OK / Cancel) when the
   ``qgis/askToDeleteLayers`` setting is true (its default), unless the
   Shift key is held down;
5. removes the layer tree node, which makes the project remove the layer.

Up to QGIS 4.2, step 2 only handles vector layers; QGIS master extends it to
every editable layer (mesh and point cloud layers, through the same
``toggleEditing()`` dispatch). This module already applies the master
behaviour: it never loses edits, whatever the QGIS version.

The user-visible texts are exactly the source strings of QGIS, translated
in the ``QgisApp`` context: when QGIS runs in another language, the plugin
borrows the translations shipped with QGIS and shows the same dialogs, word
for word, as the native command.
"""

from __future__ import annotations

from typing import Optional, cast

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateTransform,
    QgsLayerTreeGroup,
    QgsLayerTreeLayer,
    QgsMapLayer,
    QgsMeshLayer,
    QgsProject,
    QgsSettings,
    QgsTransaction,
    QgsVectorLayer,
)
from qgis.gui import QgisInterface
from qgis.PyQt.QtCore import QCoreApplication, QModelIndex, Qt
from qgis.PyQt.QtWidgets import QApplication, QMessageBox, QWidget
from qgis.utils import iface

try:
    # Point cloud layers exist since QGIS 3.18 and are always built in the
    # official packages, but a custom build may lack them: the import is
    # guarded so that the plugin keeps working without them.
    from qgis.core import QgsPointCloudLayer
except ImportError:  # pragma: no cover - depends on how QGIS was built
    QgsPointCloudLayer = None  # type: ignore[assignment,misc]

iface = cast(QgisInterface, iface)

# Translation context of QgisApp, the class of the native "Remove Layer"
# command. Using it lets QCoreApplication.translate() find the translations
# that QGIS itself installed for these exact strings.
QGIS_APP_CONTEXT = "QgisApp"

# Settings key read by QgisApp::removeLayer() to know whether to ask before
# removing (Settings > Options > General > "Prompt for confirmation when a
# layer is to be removed"). QGIS defaults it to true.
ASK_TO_DELETE_LAYERS_KEY = "qgis/askToDeleteLayers"

# Shortcuts to the scoped enums. The scoped names (QMessageBox.StandardButton.Ok,
# Qt.KeyboardModifier.ShiftModifier...) work with PyQt5 (QGIS 3) and are the
# only ones available with PyQt6 (QGIS 4).
_Button = QMessageBox.StandardButton


def tr_qgis(source_text: str, disambiguation: Optional[str] = None, n: int = -1) -> str:
    """Translate a string with the translations of QGIS itself.

    :param source_text: the English source string, exactly as written in
        ``qgisapp.cpp`` (otherwise no translation is found).
    :param disambiguation: the disambiguation comment given to ``tr()`` in
        the C++ code, needed to find plural forms.
    :param n: the count for strings containing ``%n`` (plural forms); -1
        when the string has no plural form.
    :return: the translated string, or the source string when QGIS has no
        translation for it (English user interface, unknown string...).
    """
    return QCoreApplication.translate(QGIS_APP_CONTEXT, source_text, disambiguation, n)


def _parent_widget() -> Optional[QWidget]:
    """Return the QGIS main window, used as parent of the dialogs.

    The native command parents its dialogs to the main window, so that they
    are centred on it and modal for it. If the interface gives no widget
    (unusual environment), the dialogs are shown without parent.
    """
    try:
        window = iface.mainWindow()
    except Exception:  # noqa: BLE001 - no usable interface: no parent
        return None
    return window if isinstance(window, QWidget) else None


def _push_message(title: str, text: str, level: Qgis.MessageLevel) -> None:
    """Show a message in the QGIS message bar, as QgisApp does.

    Failures of the interface are ignored: a message that cannot be shown
    must never prevent the safeguards from doing their job.
    """
    try:
        iface.messageBar().pushMessage(title, text, level)
    except Exception:  # noqa: BLE001 - informative only
        pass


class _WaitCursor:
    """Context manager showing the wait cursor, like QgsTemporaryCursorOverride.

    QgisApp shows it while a commit or a rollback runs: they can take a while
    with a database or a large layer.
    """

    def __enter__(self) -> _WaitCursor:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        return self

    def __exit__(self, *exc_info) -> None:
        QApplication.restoreOverrideCursor()


# ---------------------------------------------------------------------------
# Safeguard 1: required layers
# ---------------------------------------------------------------------------


def check_layer_is_removable(
    layer: QgsMapLayer, parent: Optional[QWidget] = None
) -> bool:
    """Refuse a layer that the project marks as required.

    Same test and same warning as QgisApp::removeLayer(): a layer without the
    ``QgsMapLayer.Removable`` flag (set off by the "Required" check box of
    Project Properties > Data Sources) cannot be removed.

    :return: True when the layer may be removed, False when it was refused
        (the user has been warned).
    """
    if layer.flags() & QgsMapLayer.LayerFlag.Removable:
        return True

    QMessageBox.warning(
        parent,
        tr_qgis("Required Layers"),
        tr_qgis(
            "The following layers are marked as required by the project:\n\n%1\n\n"
            "Please deselect them (or unmark as required) and retry."
        ).replace("%1", layer.name()),
    )
    return False


# ---------------------------------------------------------------------------
# Safeguard 2: layers in edit mode (QgisApp::toggleEditing(layer, true))
# ---------------------------------------------------------------------------


def _modified_layers_of_vector_layer(vlayer: QgsVectorLayer) -> list[QgsVectorLayer]:
    """List the layers whose unsaved changes are at stake for ``vlayer``.

    Port of the beginning of QgisApp::toggleEditingVectorLayer(). Which
    layers count depends on the transaction mode of the project (Project
    Properties > Data Sources > Transaction mode):

    * ``Disabled``: only ``vlayer`` itself, if it is modified;
    * ``AutomaticGroups``: when ``vlayer`` belongs to a modified transaction
      group (same provider and same database connection), every modified
      layer of that group, since they are committed or rolled back together;
    * ``BufferedGroups``: every modified layer of the project's edit buffer
      group, for the same reason.

    The layers are returned in a stable order, ``vlayer`` first, with no
    duplicate (compared by id, since several Python wrappers may exist for
    the same C++ layer).
    """
    project = QgsProject.instance()
    candidates: list[QgsVectorLayer] = []
    mode = project.transactionMode()

    if mode == Qgis.TransactionMode.Disabled:
        if vlayer.isModified():
            candidates.append(vlayer)

    elif mode == Qgis.TransactionMode.AutomaticGroups:
        # QgisApp looks the group up by (provider key, connection string):
        # QgsProject.transactionGroup() does the same lookup.
        connection_string = QgsTransaction.connectionString(vlayer.source())
        group = project.transactionGroup(vlayer.providerType(), connection_string)
        if group is not None and group.modified():
            group_layer_ids = {layer.id() for layer in group.layers()}
            if vlayer.id() in group_layer_ids:
                if vlayer.isModified():
                    candidates.append(vlayer)
                candidates.extend(
                    layer
                    for layer in group.layers()
                    if layer.id() != vlayer.id() and layer.isModified()
                )

    elif mode == Qgis.TransactionMode.BufferedGroups:
        modified = list(project.editBufferGroup().modifiedLayers())
        # Put vlayer first when it is part of the list, so that its name
        # comes first in the question, as the user would expect.
        modified.sort(key=lambda layer: layer.id() != vlayer.id())
        candidates.extend(modified)

    unique: list[QgsVectorLayer] = []
    seen_ids: set[str] = set()
    for layer in candidates:
        if layer.id() not in seen_ids:
            seen_ids.add(layer.id())
            unique.append(layer)
    return unique


def _ask_save_discard_cancel(question: str, parent: Optional[QWidget]) -> _Button:
    """Ask the "Stop Editing" question of QGIS, with a Cancel button.

    QgisApp::removeLayer() calls toggleEditing(layer, allowCancel=true), so
    the question always offers Save, Discard and Cancel. Like QGIS, the
    question has no parent widget (``nullptr`` in the C++ code); ``parent``
    is accepted for symmetry but deliberately not used.
    """
    del parent  # QGIS shows this question without parent widget.
    buttons = _Button.Save | _Button.Discard | _Button.Cancel
    return QMessageBox.question(None, tr_qgis("Stop Editing"), question, buttons)


def _stop_editing_vector_layer(
    vlayer: QgsVectorLayer, parent: Optional[QWidget]
) -> bool:
    """Leave edit mode on a vector layer, asking about unsaved changes.

    Port of QgisApp::toggleEditingVectorLayer(vlayer, allowCancel=true) for a
    layer already in edit mode.

    :return: True when the layer left edit mode (changes saved, discarded or
        absent), False when the user cancelled or saving / discarding failed:
        the removal must then stop and the edits stay untouched.
    """
    project = QgsProject.instance()
    modified_layers = _modified_layers_of_vector_layer(vlayer)

    if not modified_layers:
        # No unsaved change: QGIS silently leaves edit mode.
        project.rollBack(True, vlayer)
        vlayer.triggerRepaint()
        return True

    # Names shown in the question, built like QgisApp does: one name, "A and
    # B", or "A, B, …" for more layers.
    names = [layer.name() for layer in modified_layers]
    if len(names) == 1:
        layer_names = names[0]
        question = tr_qgis("Do you want to save the changes to layer %1?")
    else:
        if len(names) == 2:
            layer_names = (
                tr_qgis("%1 and %2").replace("%1", names[0]).replace("%2", names[1])
            )
        else:
            layer_names = (
                tr_qgis("%1, %2, …").replace("%1", names[0]).replace("%2", names[1])
            )
        question = tr_qgis("Do you want to save the changes to layers %1?")
    question = question.replace("%1", layer_names)

    answer = _ask_save_discard_cancel(question, parent)

    if answer == _Button.Save:
        with _WaitCursor():
            committed, errors = project.commitChanges(True, vlayer)
        vlayer.triggerRepaint()
        if not committed:
            # Same report as QgisApp::commitError(): the in-memory changes
            # are kept, so that the user can fix the values and try again.
            errors = list(errors) or list(vlayer.commitErrors())
            message = tr_qgis("Could not commit changes to layer %1").replace(
                "%1", vlayer.name()
            )
            details = tr_qgis("Errors: %1\n").replace("%1", "\n  ".join(errors))
            _push_message(
                tr_qgis("Commit errors"),
                f"{message}\n\n{details}",
                Qgis.MessageLevel.Warning,
            )
            return False
        return True

    if answer == _Button.Discard:
        with _WaitCursor():
            rolled_back, errors = project.rollBack(True, vlayer)
        vlayer.triggerRepaint()
        if not rolled_back:
            _push_message(
                tr_qgis("Error"),
                tr_qgis("Problems during roll back: '%1'").replace(
                    "%1", " / ".join(errors)
                ),
                Qgis.MessageLevel.Critical,
            )
            return False
        return True

    # Cancel, Escape or the close button of the dialog: keep everything.
    return False


def _stop_editing_mesh_layer(mlayer: QgsMeshLayer, parent: Optional[QWidget]) -> bool:
    """Leave frame edit mode on a mesh layer, asking about unsaved changes.

    Port of QgisApp::toggleEditingMeshLayer(mlayer, allowCancel=true) for a
    layer already in edit mode (applied by QGIS master on removal, see the
    module docstring). Committing or rolling back a mesh frame needs the
    transform from the layer CRS to the map canvas CRS, as in QGIS.
    """
    transform = QgsCoordinateTransform(
        mlayer.crs(),
        iface.mapCanvas().mapSettings().destinationCrs(),
        QgsProject.instance(),
    )

    if not mlayer.isModified():
        with _WaitCursor():
            mlayer.rollBackFrameEditing(transform, False)
        mlayer.triggerRepaint()
        return True

    question = tr_qgis("Do you want to save the changes to layer %1?").replace(
        "%1", mlayer.name()
    )
    answer = _ask_save_discard_cancel(question, parent)

    if answer == _Button.Save:
        with _WaitCursor():
            committed = mlayer.commitFrameEditing(transform, False)
        mlayer.triggerRepaint()
        if not committed:
            _push_message(
                tr_qgis("Mesh editing"),
                tr_qgis('Unable to save editing for layer "%1"').replace(
                    "%1", mlayer.name()
                ),
                Qgis.MessageLevel.Warning,
            )
            return False
        return True

    if answer == _Button.Discard:
        with _WaitCursor():
            rolled_back = mlayer.rollBackFrameEditing(transform, False)
        mlayer.triggerRepaint()
        if not rolled_back:
            _push_message(
                tr_qgis("Error"),
                tr_qgis("Problems during roll back"),
                Qgis.MessageLevel.Critical,
            )
            return False
        return True

    return False


def _stop_editing_point_cloud_layer(
    pclayer: QgsMapLayer, parent: Optional[QWidget]
) -> bool:
    """Leave edit mode on a point cloud layer, asking about unsaved changes.

    Port of QgisApp::toggleEditingPointCloudLayer(pclayer, allowCancel=true)
    for a layer already in edit mode. Point cloud editing only exists since
    QGIS 3.42: with an older QGIS a point cloud layer is never editable and
    this function is never called.
    """
    if not pclayer.isModified():
        with _WaitCursor():
            pclayer.rollBack()
        return True

    question = tr_qgis("Do you want to save the changes to layer %1?").replace(
        "%1", pclayer.name()
    )
    answer = _ask_save_discard_cancel(question, parent)

    if answer == _Button.Save:
        with _WaitCursor():
            committed = pclayer.commitChanges(True)
        if not committed:
            _push_message(
                tr_qgis("Stop editing"),
                tr_qgis('Unable to save editing for layer "%1"').replace(
                    "%1", pclayer.name()
                ),
                Qgis.MessageLevel.Warning,
            )
            return False
        return True

    if answer == _Button.Discard:
        with _WaitCursor():
            rolled_back = pclayer.rollBack()
        if not rolled_back:
            _push_message(
                tr_qgis("Error"),
                tr_qgis("Problems during roll back"),
                Qgis.MessageLevel.Critical,
            )
            return False
        return True

    return False


def stop_editing_before_removal(
    layer: QgsMapLayer, parent: Optional[QWidget] = None
) -> bool:
    """Make sure that removing ``layer`` loses no edit.

    A layer that is not in edit mode needs nothing. A layer in edit mode is
    handled like QgisApp::toggleEditing(layer, allowCancel=true) does,
    according to its type.

    :return: True when the removal may go on, False when it must stop (the
        user cancelled, or saving / discarding the changes failed).
    """
    if not layer.isEditable():
        return True

    if isinstance(layer, QgsVectorLayer):
        return _stop_editing_vector_layer(layer, parent)
    if isinstance(layer, QgsMeshLayer):
        return _stop_editing_mesh_layer(layer, parent)
    if QgsPointCloudLayer is not None and isinstance(layer, QgsPointCloudLayer):
        return _stop_editing_point_cloud_layer(layer, parent)

    # Any other editable layer type (a future one, or a plugin layer): there
    # is no generic API to save or discard its edits. Without unsaved change
    # nothing can be lost; with some, refuse rather than risk losing them:
    # the user can leave edit mode first (saving or not), then retry.
    if not layer.isModified():
        return True

    # A string of the plugin itself (no QGIS equivalent), translated by the
    # plugin's .ts/.qm files in the "RemoveLayerShortcut" context. "{}" is
    # replaced by the layer name: translations must keep it.
    #
    # Formatting is frozen ("fmt: off") because black would add a trailing
    # comma after the last argument (the call does not fit on one line), and
    # pylupdate5 (QGIS 3 / Qt5) silently skips a translate() call that ends
    # with a trailing comma: the string would never reach the .ts file.
    # fmt: off
    message = QCoreApplication.translate(
        "RemoveLayerShortcut",
        "The layer {} has unsaved changes. Save or discard them, then retry."
    )
    # fmt: on
    QMessageBox.warning(parent, tr_qgis("Stop Editing"), message.format(layer.name()))
    return False


# ---------------------------------------------------------------------------
# Safeguard 3: running tasks
# ---------------------------------------------------------------------------


def check_no_active_task(layer: QgsMapLayer, parent: Optional[QWidget] = None) -> bool:
    """Refuse a layer used by a task of the QGIS task manager.

    Same test and same warning as QgisApp::removeLayer(): removing a layer
    while a background task (an export, a processing algorithm...) reads it
    could crash QGIS or corrupt the result.

    :return: True when no task depends on the layer, False otherwise (the
        user has been warned).
    """
    tasks = QgsApplication.taskManager().tasksDependentOnLayer(layer)
    if not tasks:
        return True

    descriptions = "\n".join(
        tr_qgis(" • %1").replace("%1", task.description()) for task in tasks
    )
    QMessageBox.warning(
        parent,
        tr_qgis("Active Tasks"),
        tr_qgis(
            "The following tasks are currently running which depend on this layer:\n\n%1\n\n"
            "Please cancel these tasks and retry."
        ).replace("%1", descriptions),
    )
    return False


# ---------------------------------------------------------------------------
# Safeguard 4: confirmation
# ---------------------------------------------------------------------------


def is_shift_held() -> bool:
    """Tell whether the Shift key is held down right now.

    QgisApp uses QApplication::queryKeyboardModifiers(), which reads the
    real state of the keyboard (not the state at the last event): the same
    call is made here.
    """
    modifiers = QApplication.queryKeyboardModifiers()
    return bool(modifiers & Qt.KeyboardModifier.ShiftModifier)


def confirm_removal(entry_count: int = 1, parent: Optional[QWidget] = None) -> bool:
    """Ask "Remove N legend entries?" when QGIS is set to ask.

    Same rule as QgisApp::removeLayer(): the question is asked when the
    ``qgis/askToDeleteLayers`` setting is true (default: true) and Shift is
    not held down. The native command also lists the hidden (private) layers
    of the removed groups; the indicator only removes one layer node, which
    has no child, so that list is always empty here.

    :return: True when the removal may go on, False when the user chose
        Cancel.
    """
    ask = QgsSettings().value(ASK_TO_DELETE_LAYERS_KEY, True, bool)
    if not ask or is_shift_held():
        return True

    message = tr_qgis(
        "Remove %n legend entries?", "number of legend items to remove", entry_count
    )
    answer = QMessageBox.warning(
        parent,
        tr_qgis("Remove layers and groups"),
        message,
        _Button.Ok | _Button.Cancel,
    )
    # QGIS only stops on an explicit Cancel (Escape also gives Cancel).
    return answer != _Button.Cancel


# ---------------------------------------------------------------------------
# The removal itself
# ---------------------------------------------------------------------------


def _layer_tree_node(
    layer_id: str, index: Optional[QModelIndex]
) -> Optional[QgsLayerTreeLayer]:
    """Find the layer tree node to remove.

    The node of the clicked row is preferred (``index``, given by the
    indicator's ``clicked`` signal); when the index is missing or does not
    point to this layer, the first node of the layer in the project tree is
    used.
    """
    if index is not None and index.isValid():
        try:
            node = iface.layerTreeView().index2node(index)
        except Exception:  # noqa: BLE001 - no usable view: search the tree
            node = None
        if isinstance(node, QgsLayerTreeLayer) and node.layerId() == layer_id:
            return node
    return QgsProject.instance().layerTreeRoot().findLayer(layer_id)


def remove_layer_with_safeguards(
    layer_id: str, index: Optional[QModelIndex] = None
) -> bool:
    """Remove a layer the way the native "Remove Layer" command does.

    The safeguards run in the order of QgisApp::removeLayer(): required
    layer, edit mode, running tasks, confirmation. The first one that
    refuses stops everything and the layer stays in the project, untouched.

    :param layer_id: id of the layer to remove.
    :param index: index of the clicked row in the layer tree view, if known.
    :return: True when the layer was removed, False otherwise.
    """
    project = QgsProject.instance()
    layer = project.mapLayer(layer_id)
    if layer is None:
        # Already gone (removed by something else meanwhile): nothing to do.
        return False

    parent = _parent_widget()

    if not check_layer_is_removable(layer, parent):
        return False
    if not stop_editing_before_removal(layer, parent):
        return False
    if not check_no_active_task(layer, parent):
        return False
    if not confirm_removal(1, parent):
        return False

    # The dialogs above give control back to the event loop: the layer may
    # have been removed meanwhile (by another plugin, a script...).
    if project.mapLayer(layer_id) is None:
        return False

    # Like QGIS, remove the node from its group: the project's layer tree
    # registry bridge then removes the layer itself, since no node uses it
    # any more. A layer without node (unusual) is removed from the project
    # directly.
    node = _layer_tree_node(layer_id, index)
    parent_group = node.parent() if node is not None else None
    if isinstance(parent_group, QgsLayerTreeGroup):
        parent_group.removeChildNode(node)
    if project.mapLayer(layer_id) is not None:
        # The bridge did not remove it (disabled, or the layer was also
        # elsewhere in the tree): remove it explicitly, the user asked for it.
        project.removeMapLayer(layer_id)

    try:
        iface.statusBarIface().showMessage(
            tr_qgis("%n legend entries removed.", "number of removed legend entries", 1)
        )
        iface.mapCanvas().refresh()
    except Exception:  # noqa: BLE001 - informative only
        pass

    return True
