#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Remember the selection of the layers panel when a mouse button is pressed.

Why this module exists
======================

A click on the button of an entry that belongs to a selection of several
entries removes the whole selection, as the native "Remove Layer/Group"
command does with the selected entries (``QgisApp::removeLayer()`` removes
``selectedNodes(skipInternal=true)``).

But by the time the button learns that it was clicked, the selection is
gone. The layers panel is a ``QTreeView`` in ``ExtendedSelection`` mode,
with dragging enabled (``QgsLayerTreeView`` constructor, release-3_34 and
release-4_2). A plain click on a row that is already selected goes like
this in ``QAbstractItemView`` (Qt 5.15 and Qt 6.8 sources,
``qabstractitemview.cpp``):

1. mouse press: ``extendedSelectionCommand()`` answers ``NoUpdate`` for a
   press without modifier on a selected row (the press may start a drag of
   the whole selection): the selection is kept for now;
2. mouse release: the same function answers ``ClearAndSelect`` for "a
   press on a selected item", so the selection is reduced to the clicked
   row; only **then** does ``mouseReleaseEvent()`` emit ``clicked()``;
3. ``QgsLayerTreeViewItemDelegate`` receives ``clicked()`` and emits
   ``QgsLayerTreeViewIndicator.clicked()`` when the release happened over
   an indicator (``qgslayertreeviewitemdelegate.cpp``, release-3_34 and
   release-4_2).

A press on a row that is *not* selected changes the selection at once
(step 1 selects the clicked row), so in every case the indicator sees a
selection that no longer is the one the user made.

:class:`SelectionTracker` therefore watches the mouse presses of the panel
with an event filter on its viewport, and records the selected entries
*before* the view handles the press. Event filters run in the reverse
order of their installation: this one is installed after the one that
``QAbstractScrollArea`` puts on its viewport at construction, so it sees
the press first. The indicator then asks the tracker what was selected
(:meth:`SelectionTracker.take`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from qgis.core import QgsLayerTreeNode
from qgis.gui import QgsLayerTreeView
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QItemSelection, QItemSelectionModel, QObject, Qt
from qgis.PyQt.QtGui import QMouseEvent


@dataclass
class SelectionSnapshot:
    """The entries of the layers panel that were selected at a mouse press.

    Only layer and group entries are kept (``QgsLayerTreeView.selectedNodes``
    ignores the legend items of a layer, its symbology classes, as the native
    command does).
    """

    # Every selected entry, children of selected groups included
    # (selectedNodes(skipInternal=False)): used to tell whether the clicked
    # entry was part of the selection, and to restore it.
    nodes: list[QgsLayerTreeNode] = field(default_factory=list)
    # The selected entries that are not inside another selected group
    # (selectedNodes(skipInternal=True)): the entries to remove, as in
    # QgisApp::removeLayer().
    top_nodes: list[QgsLayerTreeNode] = field(default_factory=list)


def _same_node(first: QgsLayerTreeNode, second: QgsLayerTreeNode) -> bool:
    """Tell whether two Python wrappers stand for the same tree node.

    The C++ addresses are compared: PyQt usually gives the same wrapper for
    the same C++ object, but nothing guarantees it, and a deleted node must
    not be touched.
    """
    if sip.isdeleted(first) or sip.isdeleted(second):
        return False
    return sip.unwrapinstance(first) == sip.unwrapinstance(second)


def selection_to_remove(
    clicked: Optional[QgsLayerTreeNode], snapshot: Optional[SelectionSnapshot]
) -> Optional[list[QgsLayerTreeNode]]:
    """Decide whether a click on a button removes the whole selection.

    The rule: the selection is removed when the clicked entry was one of the
    selected entries and the selection held more than one entry. Otherwise
    only the clicked entry is removed (the behaviour of the plugin up to
    version 1.3), in particular when the clicked entry was not selected:
    clicking the button of an entry outside the selection never touches the
    selection.

    A layer selected together with its own group counts as two selected
    entries; the group is what gets removed (it holds the layer), as with
    the native command.

    :param clicked: the entry whose button was clicked.
    :param snapshot: the selection at the mouse press, or None when unknown
        (the setting is off, or the click did not come from the mouse).
    :return: the entries to remove when it is the selection (the selected
        entries not inside another selected group, still alive), or None
        when only the clicked entry is to be removed.
    """
    if clicked is None or snapshot is None or len(snapshot.nodes) < 2:
        return None
    if not any(_same_node(clicked, node) for node in snapshot.nodes):
        return None
    nodes = [node for node in snapshot.top_nodes if not sip.isdeleted(node)]
    return nodes or None


class SelectionTracker(QObject):
    """Record the selection of the layers panel at each left mouse press.

    One tracker is created by the plugin for the layers panel of QGIS
    (``iface.layerTreeView()``) and given to every indicator; it is removed
    when the plugin is unloaded (:meth:`uninstall`).
    """

    def __init__(self, view: QgsLayerTreeView, enabled: bool = True) -> None:
        """Start watching the mouse presses of ``view``.

        :param view: the layers panel.
        :param enabled: the "remove the whole selection" setting; when it is
            off, :meth:`take` always answers None.
        """
        super().__init__()
        self.view = view
        self.enabled = enabled
        self._snapshot: Optional[SelectionSnapshot] = None
        view.viewport().installEventFilter(self)

    def uninstall(self) -> None:
        """Stop watching the layers panel (the plugin is unloaded)."""
        if not sip.isdeleted(self.view):
            self.view.viewport().removeEventFilter(self)
        self._snapshot = None

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        """Record the selection before the view handles a left mouse press.

        The event is never consumed (False): the view handles it as usual.

        The event is checked with ``isinstance(event, QMouseEvent)`` before
        ``button()`` is read, for two reasons:

        * the type alone is not a guarantee: Python code (another plugin, a
          test) can send a plain ``QEvent(QEvent.Type.MouseButtonPress)``;
          sip hands the filter the Python object that was created, a plain
          QEvent without ``button()``, and reading it would raise
          AttributeError inside an event filter of the layers panel. Such an
          event is simply ignored: no snapshot is recorded;
        * it tells the type checkers (mypy) that ``event`` is a QMouseEvent
          in the rest of the condition.
        """
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and isinstance(event, QMouseEvent)
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self._snapshot = SelectionSnapshot(
                nodes=list(self.view.selectedNodes(False)),
                top_nodes=list(self.view.selectedNodes(True)),
            )
        return False

    def take(self) -> Optional[SelectionSnapshot]:
        """Return the selection recorded at the last press, and forget it.

        Forgetting it makes sure that a snapshot is used by one click only.

        :return: the snapshot, or None when the setting is off or no press
            was recorded since the last call.
        """
        snapshot, self._snapshot = self._snapshot, None
        return snapshot if self.enabled else None

    def restore(self, snapshot: SelectionSnapshot) -> None:
        """Select again the entries of ``snapshot`` that are still in the panel.

        Called when the removal of the selection was cancelled: the click
        reduced the selection to the clicked entry (see the module's
        documentation), the user gets back the selection they made.
        """
        selection_model = self.view.selectionModel()
        if selection_model is None:
            return
        selection = QItemSelection()
        for node in snapshot.nodes:
            if sip.isdeleted(node):
                continue
            index = self.view.node2index(node)
            if index.isValid():
                selection.select(index, index)
        selection_model.select(
            selection,
            QItemSelectionModel.SelectionFlag.ClearAndSelect
            | QItemSelectionModel.SelectionFlag.Rows,
        )
