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
same in all of them (release-3_40 and release-4_0 too), only the code
formatting changes. It removes the selected nodes of the layers panel,
layers and groups alike; the safeguards apply to every layer under those
nodes, nested groups included, each layer once. In that order, it:

1. refuses to remove a layer that is not flagged ``QgsMapLayer.Removable``
   (a "required" layer, see Project Properties > Data Sources), with a
   "Required Layers" warning listing every such layer: one required layer
   keeps a whole group;
2. for each layer in edit mode, calls ``QgisApp::toggleEditing(layer, true)``:
   when the layer (or its transaction group) holds unsaved changes, the user
   is asked "Save", "Discard" or "Cancel"; "Cancel" (or a failed commit or
   rollback) stops the removal. Without changes, edit mode is simply left;
3. refuses to remove a layer used by a task of the task manager, with an
   "Active Tasks" warning listing the tasks;
4. asks "Remove N legend entries?" (OK / Cancel, N = number of removed
   nodes) when the ``qgis/askToDeleteLayers`` setting is true (its
   default), unless the Shift key is held down or the only removed node is
   an empty group; the hidden layers among the direct children of the
   removed nodes are named in the question;
5. removes the group layer of each removed group, then the nodes; the
   project then removes the layers left without any node in the tree.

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

from collections.abc import Sequence
from typing import Optional, cast

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateTransform,
    QgsLayerTree,
    QgsLayerTreeGroup,
    QgsLayerTreeLayer,
    QgsLayerTreeNode,
    QgsMapLayer,
    QgsMeshLayer,
    QgsProject,
    QgsSettings,
    QgsTaskManager,
    QgsVectorLayer,
    QgsVectorLayerEditBufferGroup,
)
from qgis.gui import QgisInterface
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QCoreApplication, QModelIndex, Qt
from qgis.PyQt.QtWidgets import QApplication, QMessageBox, QWidget
from qgis.utils import iface as _qgis_iface

try:
    # Point cloud layers exist since QGIS 3.18 and are always built in the
    # official packages, but a custom build may lack them: the import is
    # guarded so that the plugin keeps working without them.
    from qgis.core import QgsPointCloudLayer
except ImportError:  # pragma: no cover - depends on how QGIS was built
    QgsPointCloudLayer = None  # type: ignore[assignment,misc]

# qgis.utils.iface is None until QGIS has started, which is also how the
# qgis-stubs package types it (plain "None"). The plugin only runs inside a
# started QGIS, so it is the QgisInterface there: the cast tells mypy so,
# under a new name since mypy refuses to change the type of an imported
# name. The module-level name "iface" is kept, the rest of the module uses it.
iface: QgisInterface = cast(QgisInterface, _qgis_iface)

# Translation context of QgisApp, the class of the native "Remove Layer"
# command. Using it lets QCoreApplication.translate() find the translations
# that QGIS itself installed for these exact strings.
QGIS_APP_CONTEXT = "QgisApp"

# Settings key read by QgisApp::removeLayer() to know whether to ask before
# removing (Settings > Options > General > "Prompt for confirmation when a
# layer is to be removed"). QGIS defaults it to true.
ASK_TO_DELETE_LAYERS_KEY = "qgis/askToDeleteLayers"

# QgisApp::removeLayer() lists at most this number of hidden layers in its
# confirmation, followed by "(N more hidden layer(s))".
MAX_LISTED_HIDDEN_LAYERS = 10

# Shortcuts to the scoped enums. The scoped names (QMessageBox.StandardButton.Ok,
# Qt.KeyboardModifier.ShiftModifier...) work with PyQt5 (QGIS 3) and are the
# only ones available with PyQt6 (QGIS 4).
_Button = QMessageBox.StandardButton


def _project() -> QgsProject:
    """Return the current project, typed as never None.

    ``QgsProject.instance()`` always returns the project in a running QGIS,
    but the qgis-stubs package (used by mypy, see CONTRIBUTING.md) marks
    every pointer returned by the C++ API as Optional. This helper keeps that
    knowledge in one place instead of an assertion at every call.
    """
    return cast(QgsProject, QgsProject.instance())


def _layer_tree_root() -> QgsLayerTree:
    """Return the root of the layer tree of the current project, never None.

    Same reason as :func:`_project`: ``QgsProject.layerTreeRoot()`` always
    returns the root of the project, the stubs type it as Optional.
    """
    return cast(QgsLayerTree, _project().layerTreeRoot())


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
        # messageBar() is typed Optional by the stubs; a missing bar raises
        # AttributeError, which the except clause below ignores on purpose.
        iface.messageBar().pushMessage(title, text, level)  # type: ignore[union-attr]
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


def check_layers_are_removable(
    layers: Sequence[QgsMapLayer], parent: Optional[QWidget] = None
) -> bool:
    """Refuse the removal when one of ``layers`` is required by the project.

    Same test and same warning as QgisApp::removeLayer(): a layer without the
    ``QgsMapLayer.Removable`` flag (set off by the "Required" check box of
    Project Properties > Data Sources) cannot be removed. When a group is
    removed, every layer of the group (nested groups included) is checked,
    and a single required layer refuses the whole removal: QGIS lists all
    the required layers, one name per line, in one warning.

    :param layers: the layers about to be removed, in the order of the tree.
    :param parent: parent widget of the warning.
    :return: True when every layer may be removed, False when the removal was
        refused (the user has been warned).
    """
    required_names = [
        layer.name()
        for layer in layers
        if not layer.flags() & QgsMapLayer.LayerFlag.Removable
    ]
    if not required_names:
        return True

    QMessageBox.warning(
        parent,
        tr_qgis("Required Layers"),
        tr_qgis(
            "The following layers are marked as required by the project:\n\n%1\n\n"
            "Please deselect them (or unmark as required) and retry."
        ).replace("%1", "\n".join(required_names)),
    )
    return False


def check_layer_is_removable(
    layer: QgsMapLayer, parent: Optional[QWidget] = None
) -> bool:
    """Refuse a single layer that the project marks as required.

    Shortcut for :func:`check_layers_are_removable` with one layer.

    :return: True when the layer may be removed, False when it was refused
        (the user has been warned).
    """
    return check_layers_are_removable([layer], parent)


# ---------------------------------------------------------------------------
# Safeguard 2: layers in edit mode (QgisApp::toggleEditing(layer, true))
# ---------------------------------------------------------------------------


def _modified_layers_of_automatic_group(
    vlayer: QgsVectorLayer, project: QgsProject
) -> list[QgsVectorLayer]:
    """Modified layers at stake for ``vlayer`` in the AutomaticGroups mode.

    Part of :func:`_modified_layers_of_vector_layer`, split out to keep each
    function simple: ``vlayer`` first when modified, then the other modified
    layers of its transaction group.
    """
    candidates: list[QgsVectorLayer] = []
    # QgisApp looks the group up by (provider key, connection string),
    # the connection string being
    # QgsTransaction::connectionString(vlayer->source()). That static
    # C++ method is not available in Python: it is marked SIP_SKIP in
    # src/core/qgstransaction.h (release-3_34 and master), so
    # QgsTransaction.connectionString is the instance method only, and
    # calling it with a layer source raised TypeError ("first argument
    # of unbound method must have type 'QgsTransaction'", checked in the
    # qgis/qgis:3.34 and 4.2 images). mypy, with the qgis-stubs package,
    # reported this call.
    #
    # The same string is read from the transaction of the layer instead:
    # QgsTransactionGroup creates its transaction with its own
    # connection string (QgsTransaction::create(mConnString, ...) in
    # QgsTransactionGroup::onEditingStarted()), the transaction keeps it
    # as given (QgsTransaction::connectionString() returns mConnString)
    # and QgsTransaction::addLayer() gives it to the provider of every
    # layer of the group (setTransaction()); src/core/qgstransaction*.cpp
    # of master.
    #
    # A layer without transaction (or whose group is not found) is in no
    # active transaction group: a memory layer, a shapefile... QgisApp
    # then finds no group, lists no modified layer and leaves edit mode
    # silently, which discards the unsaved changes of such a layer. This
    # module never loses edits (see the module docstring): the layer is
    # then handled as in the Disabled mode, asked about when modified.
    provider = vlayer.dataProvider()
    transaction = provider.transaction() if provider is not None else None
    group = None
    if transaction is not None:
        connection_string = transaction.connectionString()
        group = project.transactionGroup(vlayer.providerType(), connection_string)
    if group is None:
        if vlayer.isModified():
            candidates.append(vlayer)
    elif group.modified():
        group_layer_ids = {layer.id() for layer in group.layers()}
        if vlayer.id() in group_layer_ids:
            if vlayer.isModified():
                candidates.append(vlayer)
            candidates.extend(
                layer
                for layer in group.layers()
                if layer.id() != vlayer.id() and layer.isModified()
            )
    return candidates


def _modified_layers_of_vector_layer(vlayer: QgsVectorLayer) -> list[QgsVectorLayer]:
    """List the layers whose unsaved changes are at stake for ``vlayer``.

    Port of the beginning of QgisApp::toggleEditingVectorLayer(). Which
    layers count depends on the transaction mode of the project (Project
    Properties > Data Sources > Transaction mode):

    * ``Disabled``: only ``vlayer`` itself, if it is modified;
    * ``AutomaticGroups``: when ``vlayer`` belongs to a modified transaction
      group (same provider and same database connection), every modified
      layer of that group, since they are committed or rolled back together;
      a layer in no active group: only itself, if modified (see
      :func:`_modified_layers_of_automatic_group`);
    * ``BufferedGroups``: every modified layer of the project's edit buffer
      group, for the same reason.

    The layers are returned in a stable order, ``vlayer`` first, with no
    duplicate (compared by id, since several Python wrappers may exist for
    the same C++ layer).
    """
    project = _project()
    candidates: list[QgsVectorLayer] = []
    mode = project.transactionMode()

    if mode == Qgis.TransactionMode.Disabled:
        if vlayer.isModified():
            candidates.append(vlayer)

    elif mode == Qgis.TransactionMode.AutomaticGroups:
        candidates.extend(_modified_layers_of_automatic_group(vlayer, project))

    elif mode == Qgis.TransactionMode.BufferedGroups:
        # editBufferGroup() returns a member of the project, never None
        # (typed Optional by the stubs, see _project()).
        edit_buffer_group = cast(
            QgsVectorLayerEditBufferGroup, project.editBufferGroup()
        )
        modified = list(edit_buffer_group.modifiedLayers())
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


def _ask_save_discard_cancel(
    question: str, parent: Optional[QWidget]
) -> QMessageBox.StandardButton:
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
    project = _project()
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

    Checked against the QGIS sources (December 2026):

    * ``src/app/qgisapp.cpp``, branches ``master`` and ``release-4_2``:
      https://raw.githubusercontent.com/qgis/QGIS/master/src/app/qgisapp.cpp
      https://raw.githubusercontent.com/qgis/QGIS/release-4_2/src/app/qgisapp.cpp
      ``QgisApp::removeLayer()`` calls ``toggleEditing(layer, true)`` for
      every editable layer on master, for vector layers only on 4.2
      (``if ( vlayer && vlayer->isEditable() && ... )``); the dispatch of
      ``toggleEditing()`` sends a ``Qgis::LayerType::Mesh`` layer to
      ``toggleEditingMeshLayer()``. For a layer in edit mode the latter:
      asks "Stop Editing" (no parent widget) only when ``isModified()``;
      Save calls ``commitFrameEditing(transform, false)`` and, on failure,
      pushes the "Mesh editing" / "Unable to save editing for layer" warning;
      Discard calls ``rollBackFrameEditing(transform, false)`` and, on
      failure, pushes "Error" / "Problems during roll back" (critical); an
      unmodified layer is rolled back silently. The layer is repainted after
      each of them. This function does the same, step for step.
    * Return value: master initialises ``res`` to true, so a successful
      Save, Discard or silent rollback returns true and the removal goes on.
      On release-3_34, release-3_44 and release-4_2 ``res`` starts at false
      and is never set to true when leaving edit mode, but those branches
      never call this code on removal (vector layers only). The master
      behaviour is the one ported here: True on success.
    * ``QgsCanvasRefreshBlocker``, used by QGIS around the commit and the
      rollback, is a helper of the QGIS application (a friend class of
      QgisApp, ``src/app/qgisapp.h``), not part of PyQGIS: it is not
      reproduced. It only avoids intermediate redraws of the canvas.
    * API: ``commitFrameEditing(transform, continueEditing=True)``,
      ``rollBackFrameEditing(transform, continueEditing=True)`` and
      ``isModified()`` exist in the QgsMeshLayer bindings since QGIS 3.22
      (``.. versionadded:: 3.22``), with the same signatures in
      ``python/core/auto_generated/mesh/qgsmeshlayer.sip.in`` (release-3_34,
      release-3_44) and ``python/PyQt6/core/auto_generated/mesh/
      qgsmeshlayer.sip.in`` (release-4_2, master): available in every
      supported version (3.34 and later).
    """
    transform = QgsCoordinateTransform(
        mlayer.crs(),
        # The map canvas of QGIS always exists in the application (typed
        # Optional by the stubs, as every returned pointer).
        iface.mapCanvas().mapSettings().destinationCrs(),  # type: ignore[union-attr]
        _project(),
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
    pclayer: QgsPointCloudLayer, parent: Optional[QWidget]
) -> bool:
    """Leave edit mode on a point cloud layer, asking about unsaved changes.

    Port of QgisApp::toggleEditingPointCloudLayer(pclayer, allowCancel=true)
    for a layer already in edit mode. Point cloud editing only exists since
    QGIS 3.42: with an older QGIS a point cloud layer is never editable and
    this function is never called.

    Checked against the QGIS sources (December 2026):

    * ``src/app/qgisapp.cpp``, branches ``master`` and ``release-4_2`` (same
      URLs as in :func:`_stop_editing_mesh_layer`): the dispatch of
      ``toggleEditing()`` sends a ``Qgis::LayerType::PointCloud`` layer to
      ``toggleEditingPointCloudLayer()``. For a layer in edit mode it asks
      "Stop Editing" only when ``isModified()``; Save calls
      ``commitChanges(true)`` and, on failure, pushes the "Stop editing" /
      "Unable to save editing for layer" warning; Discard calls
      ``rollBack()`` and, on failure, pushes "Error" / "Problems during roll
      back" (critical); an unmodified layer is rolled back silently. Unlike
      the mesh case, QGIS does not call ``triggerRepaint()`` here, and
      neither does this function.
    * Return value: as for mesh layers, ``res`` starts at true on master
      only (false on release-3_44 and release-4_2, where removal never
      reaches this code); the master behaviour is ported: True on success.
      ``QgsCanvasRefreshBlocker`` is not reproduced (QGIS application only).
    * API: ``commitChanges(stopEditing=True)`` and ``rollBack()`` were added
      to the QgsPointCloudLayer bindings in QGIS 3.42 (``.. versionadded::
      3.42`` in ``python/core/auto_generated/pointcloud/
      qgspointcloudlayer.sip.in`` of release-3_44; absent from release-3_34),
      with the same signatures in ``python/PyQt6/core/auto_generated/
      pointcloud/qgspointcloudlayer.sip.in`` of release-4_2 and master, which
      also override ``isModified()`` and ``supportsEditing()``. Before 3.42,
      QgsPointCloudLayer does not override ``isEditable()``, whose base
      version (``QgsMapLayer::isEditable()``, ``src/core/qgsmaplayer.cpp``
      of release-3_34) returns false, so this function is never reached.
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


def check_no_active_tasks(
    layers: Sequence[QgsMapLayer], parent: Optional[QWidget] = None
) -> bool:
    """Refuse the removal when a task of the QGIS task manager uses a layer.

    Same test and same warning as QgisApp::removeLayer(): removing a layer
    while a background task (an export, a processing algorithm...) reads it
    could crash QGIS or corrupt the result. The tasks of every layer are
    gathered in a single warning, one " • description" line per task, in the
    order of the layers.

    :param layers: the layers about to be removed, in the order of the tree.
    :param parent: parent widget of the warning.
    :return: True when no task depends on any layer, False otherwise (the
        user has been warned).
    """
    # The task manager of the application is never None in a running QGIS
    # (typed Optional by the stubs, see _project()).
    task_manager = cast(QgsTaskManager, QgsApplication.taskManager())
    descriptions = [
        tr_qgis(" • %1").replace("%1", task.description())
        for layer in layers
        for task in task_manager.tasksDependentOnLayer(layer)
    ]
    if not descriptions:
        return True

    QMessageBox.warning(
        parent,
        tr_qgis("Active Tasks"),
        tr_qgis(
            "The following tasks are currently running which depend on this layer:\n\n%1\n\n"
            "Please cancel these tasks and retry."
        ).replace("%1", "\n".join(descriptions)),
    )
    return False


def check_no_active_task(layer: QgsMapLayer, parent: Optional[QWidget] = None) -> bool:
    """Refuse a single layer used by a task of the QGIS task manager.

    Shortcut for :func:`check_no_active_tasks` with one layer.

    :return: True when no task depends on the layer, False otherwise (the
        user has been warned).
    """
    return check_no_active_tasks([layer], parent)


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


def hidden_layer_names(nodes: Sequence[QgsLayerTreeNode]) -> list[str]:
    """Names of the hidden layers that the confirmation must announce.

    Port of the ``harvest`` lambda of QgisApp::removeLayer(): for each removed
    node, the layer nodes that are its **direct** children and whose layer is
    flagged ``QgsMapLayer.Private`` (a layer hidden from the layers panel by
    a plugin or a script). QGIS does not look deeper than the direct
    children, so neither does this function: a hidden layer of a nested
    group is removed without being announced, exactly as with the native
    command. A layer node has no child, so a removed layer gives no name.

    :param nodes: the nodes about to be removed.
    :return: the layer names, in the order of the tree (duplicates kept, as
        QGIS does).
    """
    names: list[str] = []
    for node in nodes:
        for child in node.children():
            if not QgsLayerTree.isLayer(child):
                continue
            layer = cast(QgsLayerTreeLayer, child).layer()
            if layer is not None and layer.flags() & QgsMapLayer.LayerFlag.Private:
                names.append(layer.name())
    return names


def confirm_removal(
    entry_count: int = 1,
    parent: Optional[QWidget] = None,
    hidden_names: Optional[Sequence[str]] = None,
) -> bool:
    """Ask "Remove N legend entries?" when QGIS is set to ask.

    Same rule and same text as QgisApp::removeLayer(): the question is asked
    when the ``qgis/askToDeleteLayers`` setting is true (default: true) and
    Shift is not held down. ``N`` counts the removed tree nodes, not the
    layers: removing one group of ten layers asks "Remove 1 legend entries?"
    (translated with the plural forms of QGIS), as the native command does.

    When hidden layers are removed with a group, QGIS appends their names to
    the question, at most ten of them followed by "(N more hidden layer(s))".
    QGIS appends that text without any separator after the question mark:
    the same concatenation is kept here, so that the dialog is word for word
    the native one.

    :param entry_count: number of removed tree nodes.
    :param parent: parent widget of the question.
    :param hidden_names: names of the hidden layers removed with the nodes
        (see :func:`hidden_layer_names`).
    :return: True when the removal may go on, False when the user chose
        Cancel.
    """
    ask = QgsSettings().value(ASK_TO_DELETE_LAYERS_KEY, True, bool)
    if not ask or is_shift_held():
        return True

    message = tr_qgis(
        "Remove %n legend entries?", "number of legend items to remove", entry_count
    )
    names = list(hidden_names or [])
    if names:
        if len(names) > MAX_LISTED_HIDDEN_LAYERS:
            not_listed = len(names) - MAX_LISTED_HIDDEN_LAYERS
            names = names[:MAX_LISTED_HIDDEN_LAYERS]
            names.append(
                tr_qgis(
                    "(%n more hidden layer(s))",
                    "number of hidden layers not shown",
                    not_listed,
                )
            )
        message += tr_qgis("The following hidden layers will be removed:\n%1").replace(
            "%1", "\n".join(names)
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


def collect_layers(nodes: Sequence[QgsLayerTreeNode]) -> list[QgsMapLayer]:
    """Every map layer under ``nodes``, nested groups included, without duplicate.

    QgisApp::removeLayer() collects them with
    QgsLayerTreeUtils::collectMapLayersRecursive(), which fills a QSet: each
    layer comes once, even when it has several nodes under the removed
    groups, but in no particular order. This function returns the same set
    of layers in the order of the tree (depth first, top to bottom), so that
    the safeguard dialogs come in a predictable order, the one the user sees
    in the layers panel. Layer nodes whose layer is missing (invalid project
    entry) are skipped, as in QGIS.

    :param nodes: the nodes about to be removed (layer or group nodes).
    :return: the layers, compared by id (several Python wrappers can exist
        for the same C++ layer).
    """
    layers: list[QgsMapLayer] = []
    seen_ids: set[str] = set()

    def visit(node: QgsLayerTreeNode) -> None:
        if QgsLayerTree.isLayer(node):
            layer = cast(QgsLayerTreeLayer, node).layer()
            if layer is not None and layer.id() not in seen_ids:
                seen_ids.add(layer.id())
                layers.append(layer)
        elif QgsLayerTree.isGroup(node):
            for child in node.children():
                visit(child)

    for node in nodes:
        visit(node)
    return layers


def _collect_layer_ids(nodes: Sequence[QgsLayerTreeNode]) -> list[str]:
    """Ids of every layer node under ``nodes``, as the registry bridge collects them.

    Port of ``_collectLayerIdsInGroup()`` of QgsLayerTreeRegistryBridge: the
    ids are read from the layer nodes, even when their layer is missing.
    """
    ids: list[str] = []
    for node in nodes:
        if QgsLayerTree.isLayer(node):
            ids.append(cast(QgsLayerTreeLayer, node).layerId())
        elif QgsLayerTree.isGroup(node):
            ids.extend(_collect_layer_ids(node.children()))
    return ids


def _is_in_project_tree(node: QgsLayerTreeNode) -> bool:
    """Tell whether ``node`` is still alive and attached to the project tree.

    The safeguard dialogs give control back to the event loop: meanwhile
    another plugin, a script or an undo may have deleted the node, or taken
    it out of the tree. A deleted node must not be touched at all (its C++
    object is gone), hence the ``sip.isdeleted()`` test before anything
    else; a living node is attached when its chain of parents leads to the
    root of the project tree.
    """
    if sip.isdeleted(node):
        return False
    root = _layer_tree_root()
    root_address = sip.unwrapinstance(root)
    current: Optional[QgsLayerTreeNode] = node
    while current is not None:
        if sip.unwrapinstance(current) == root_address:
            return True
        current = current.parent()
    return False


def _remove_nodes(nodes: Sequence[QgsLayerTreeNode]) -> None:
    """Take ``nodes`` out of the tree and remove the layers left without node.

    Last step of QgisApp::removeLayer():

    * a group that has a group layer (a QgsGroupLayer, "Group > Set group
      layer" in QGIS, rendered as one layer) has that layer removed from
      the project first: it has no node of its own in the tree, so nothing
      else would remove it;
    * each node is removed from its parent group.

    QGIS then relies on its layer tree registry bridge: once the nodes are
    gone, the bridge removes from the project the layers that have **no
    node left anywhere in the tree**. A layer that also has a node outside
    the removed nodes (the same layer added twice, in two groups) stays in
    the project, as with the native command. The bridge does that later,
    through a queued call; this function removes the same set of layers
    right away, so that the result is known when the click returns (the
    queued call of the bridge then finds nothing left to remove: removing
    an unknown id does nothing).
    """
    project = _project()
    root = _layer_tree_root()
    layer_ids = _collect_layer_ids(nodes)

    for node in nodes:
        if isinstance(node, QgsLayerTreeGroup):
            group_layer = node.groupLayer()
            if group_layer is not None:
                project.removeMapLayer(group_layer.id())
        parent_group = node.parent()
        if isinstance(parent_group, QgsLayerTreeGroup):
            parent_group.removeChildNode(node)

    orphan_ids: list[str] = []
    for layer_id in layer_ids:
        if layer_id in orphan_ids or root.findLayer(layer_id) is not None:
            continue
        if project.mapLayer(layer_id) is not None:
            orphan_ids.append(layer_id)
    if orphan_ids:
        project.removeMapLayers(orphan_ids)


def remove_nodes_with_safeguards(nodes: Sequence[QgsLayerTreeNode]) -> bool:
    """Remove layer tree nodes (layers or groups) the way QGIS' "Remove Layer" does.

    Port of QgisApp::removeLayer() for a given list of nodes instead of the
    selection of the layers panel. The nodes must not contain each other
    (QGIS calls ``selectedNodes(skipInternal=true)`` for that). The steps
    and their order are those of QGIS:

    1. the layers under the nodes are collected (nested groups included,
       each layer once, see :func:`collect_layers`);
    2. a required layer among them refuses the whole removal;
    3. each layer in edit mode is taken out of edit mode, asking to save or
       discard its changes; Cancel (or a failed save / discard) stops the
       removal. As in QGIS, the layers already handled stay as the user
       chose (saved or discarded): only the removal is cancelled;
    4. a task running on one of the layers refuses the whole removal;
    5. the "Remove N legend entries?" confirmation is asked (N = number of
       nodes), unless QGIS is set not to ask, Shift is held down, or the
       only node is an empty group (QGIS never asks for that);
    6. the nodes are removed, then the layers left without node.

    :param nodes: the nodes to remove.
    :return: True when the nodes were removed, False when they were kept.
    """
    nodes = [node for node in nodes if _is_in_project_tree(node)]
    if not nodes:
        return False

    parent = _parent_widget()
    layers = collect_layers(nodes)

    if not check_layers_are_removable(layers, parent):
        return False
    for layer in layers:
        if not stop_editing_before_removal(layer, parent):
            return False
    if not check_no_active_tasks(layers, parent):
        return False

    # "Don't show prompt to remove a empty group." (qgisapp.cpp): a single
    # group without any child is removed without question.
    only_an_empty_group = (
        len(nodes) == 1
        and isinstance(nodes[0], QgsLayerTreeGroup)
        and not nodes[0].children()
    )
    if not only_an_empty_group and not confirm_removal(
        len(nodes), parent, hidden_layer_names(nodes)
    ):
        return False

    # The dialogs above give control back to the event loop: a node may have
    # been removed meanwhile (by another plugin, a script...). Only the nodes
    # still in the tree are removed.
    nodes = [node for node in nodes if _is_in_project_tree(node)]
    if not nodes:
        return False

    _remove_nodes(nodes)

    try:
        # Both are typed Optional by the stubs; a missing one raises
        # AttributeError, ignored by the except clause (informative only).
        iface.statusBarIface().showMessage(  # type: ignore[union-attr]
            tr_qgis(
                "%n legend entries removed.",
                "number of removed legend entries",
                len(nodes),
            )
        )
        iface.mapCanvas().refresh()  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 - informative only
        pass

    return True


def node_at_index(index: Optional[QModelIndex]) -> Optional[QgsLayerTreeNode]:
    """Return the layer tree node of a row of the layers panel, if any.

    ``index`` is the one sent by ``QgsLayerTreeViewIndicator.clicked``: an
    index of the view (QGIS 4 puts a proxy model between the view and the
    layer tree model), which ``QgsLayerTreeView.index2node()`` maps back to
    the node in every supported version.
    """
    if index is None or not index.isValid():
        return None
    try:
        # Typed Optional by the stubs; a missing view raises AttributeError,
        # handled by the except clause below.
        return iface.layerTreeView().index2node(index)  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 - no usable view
        return None


def _layer_tree_node(
    layer_id: str, index: Optional[QModelIndex]
) -> Optional[QgsLayerTreeLayer]:
    """Find the layer tree node to remove.

    The node of the clicked row is preferred (``index``, given by the
    indicator's ``clicked`` signal); when the index is missing or does not
    point to this layer, the first node of the layer in the project tree is
    used.
    """
    node = node_at_index(index)
    if isinstance(node, QgsLayerTreeLayer) and node.layerId() == layer_id:
        return node
    return _layer_tree_root().findLayer(layer_id)


def remove_layer_with_safeguards(
    layer_id: str, index: Optional[QModelIndex] = None
) -> bool:
    """Remove a layer the way the native "Remove Layer" command does.

    The node of the layer (the clicked row, or else its first node in the
    tree) goes through :func:`remove_nodes_with_safeguards`. As in QGIS, only
    that node is removed: when the same layer has another node elsewhere in
    the tree, the layer stays in the project, shown by its other node.

    :param layer_id: id of the layer to remove.
    :param index: index of the clicked row in the layer tree view, if known.
    :return: True when the layer node was removed, False otherwise.
    """
    project = _project()
    layer = project.mapLayer(layer_id)
    if layer is None:
        # Already gone (removed by something else meanwhile): nothing to do.
        return False

    node = _layer_tree_node(layer_id, index)
    if node is not None:
        return remove_nodes_with_safeguards([node])

    # A layer of the project without any node (unusual: added with
    # addMapLayer(layer, False) and never put in the tree). There is no node
    # to remove: the same safeguards run, then the layer itself is removed.
    parent = _parent_widget()
    if not check_layers_are_removable([layer], parent):
        return False
    if not stop_editing_before_removal(layer, parent):
        return False
    if not check_no_active_tasks([layer], parent):
        return False
    if not confirm_removal(1, parent):
        return False
    if project.mapLayer(layer_id) is None:
        return False
    project.removeMapLayer(layer_id)
    return True


def remove_group_with_safeguards(index: Optional[QModelIndex]) -> bool:
    """Remove the group of a clicked row, the way "Remove Layer" does in QGIS.

    Called by the group indicator: the group is found from the index of the
    clicked row, then goes through :func:`remove_nodes_with_safeguards`
    with every layer of the group (nested groups included).

    :param index: index of the clicked row in the layer tree view.
    :return: True when the group was removed, False otherwise.
    """
    node = node_at_index(index)
    if not isinstance(node, QgsLayerTreeGroup):
        return False
    return remove_nodes_with_safeguards([node])
