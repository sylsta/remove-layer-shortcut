# SPDX-License-Identifier: GPL-3.0-or-later
"""QGIS tests of the Remove Layer Shortcut plugin.

They run in the qgis/qgis Docker images (QGIS 3 / Qt5 and QGIS 4 / Qt6), with
pytest-qgis (see conftest.py). Run from the repository root::

    QT_QPA_PLATFORM=offscreen python3 -m pytest tests/qgis

What is checked: the plugin puts one indicator on each layer of the layer tree
(present at start-up, added later, moved in the tree), removes them when a
layer goes away or the plugin is unloaded, and a click on the indicator
removes the layer from the project with the safeguards of the native QGIS
command, QgisApp::removeLayer() (src/app/qgisapp.cpp, same logic in the
3.34, 3.44, 4.2 and master sources): required layers are refused, unsaved
edits are saved or discarded on request (Cancel keeps everything), for
vector, mesh and point cloud layers (point clouds can only be edited since
QGIS 3.42: those tests are skipped with an older QGIS), layers
used by a running task are refused, and the "qgis/askToDeleteLayers"
confirmation is asked unless Shift is held down.

Every dialog is answered by the ``dialogs`` fixture (autouse): a modal dialog
would otherwise block the test run forever.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateTransform,
    QgsFeature,
    QgsLayerTreeLayer,
    QgsMapLayer,
    QgsMeshLayer,
    QgsPointCloudLayer,
    QgsProject,
    QgsSettings,
    QgsTask,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QModelIndex, Qt
from qgis.PyQt.QtWidgets import QApplication, QMessageBox

Button = QMessageBox.StandardButton
ASK_KEY = "qgis/askToDeleteLayers"


def plugin_indicators(view, layer_id: str) -> list:
    """Indicators of this plugin on the tree node of ``layer_id``.

    Other indicators (QGIS' own: embedded, filter, editing...) are ignored:
    only the ones created by the plugin are counted.
    """
    from remove_layer_shortcut.gui.layer_tree_indicator import (
        RemoveLayerShortcutIndicator,
    )

    node = QgsProject.instance().layerTreeRoot().findLayer(layer_id)
    assert node is not None, f"no layer tree node for {layer_id}"
    return [
        ind
        for ind in view.indicators(node)
        if isinstance(ind, RemoveLayerShortcutIndicator)
    ]


def click(indicator, index: QModelIndex | None = None) -> None:
    """Simulate a click on an indicator.

    QgsLayerTreeView emits QgsLayerTreeViewIndicator::clicked(QModelIndex)
    with the index of the clicked row. Without ``index``, an invalid index
    is sent: the plugin then finds the layer node by itself.
    """
    indicator.clicked.emit(index if index is not None else QModelIndex())


# ---------------------------------------------------------------------------
# Fixtures: dialogs and settings
# ---------------------------------------------------------------------------


class FakeDialogs:
    """Stand-in for the static QMessageBox functions.

    Each call is recorded as ``(kind, title, text)`` in ``calls``. Answers:

    * ``question`` (the "Stop Editing" Save / Discard / Cancel question):
      ``question_answer``, Cancel by default;
    * ``warning`` with a Cancel button (the "Remove legend entries?"
      confirmation): ``confirm_answer``, Cancel by default;
    * ``warning`` without Cancel button (information only: required layer,
      active tasks): Ok.

    The defaults refuse everything, so a test that forgets to answer can
    only keep the layer, never lose it.
    """

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.question_answer = Button.Cancel
        self.confirm_answer = Button.Cancel

    @staticmethod
    def _buttons(args, kwargs):
        """The ``buttons`` argument of a static QMessageBox call, if any."""
        if "buttons" in kwargs:
            return kwargs["buttons"]
        return args[3] if len(args) > 3 else None

    def question(self, *args, **kwargs):
        self.calls.append(("question", args[1], args[2]))
        return self.question_answer

    def warning(self, *args, **kwargs):
        self.calls.append(("warning", args[1], args[2]))
        buttons = self._buttons(args, kwargs)
        if buttons is not None and bool(buttons & Button.Cancel):
            return self.confirm_answer
        return Button.Ok

    def titles(self) -> list[str]:
        return [title for _kind, title, _text in self.calls]


@pytest.fixture(autouse=True)
def dialogs(monkeypatch) -> FakeDialogs:
    """Answer every dialog of QMessageBox without showing it."""
    fake = FakeDialogs()
    monkeypatch.setattr(QMessageBox, "question", fake.question)
    monkeypatch.setattr(QMessageBox, "warning", fake.warning)
    # Any other dialog would block: fail loudly instead.
    for name in ("information", "critical", "exec", "exec_"):
        monkeypatch.setattr(
            QMessageBox,
            name,
            lambda *args, _name=name, **kwargs: pytest.fail(
                f"unexpected QMessageBox.{_name}"
            ),
            raising=False,
        )
    return fake


@pytest.fixture(autouse=True)
def shift_key(monkeypatch) -> dict:
    """Control the Shift key seen by the plugin (released by default).

    The plugin reads QApplication.queryKeyboardModifiers(), the real state
    of the keyboard; set ``shift_key["held"] = True`` to simulate Shift.
    """
    state = {"held": False}

    def modifiers():
        if state["held"]:
            return Qt.KeyboardModifier.ShiftModifier
        return Qt.KeyboardModifier.NoModifier

    monkeypatch.setattr(QApplication, "queryKeyboardModifiers", staticmethod(modifiers))
    return state


@pytest.fixture
def ask_to_delete():
    """Set qgis/askToDeleteLayers for a test, restored afterwards.

    Usage: ``ask_to_delete(False)``. Default of QGIS when unset: true.
    """
    settings = QgsSettings()
    had_value = settings.contains(ASK_KEY)
    previous = settings.value(ASK_KEY, True, bool)

    def set_value(value: bool) -> None:
        settings.setValue(ASK_KEY, value)

    yield set_value

    if had_value:
        settings.setValue(ASK_KEY, previous)
    else:
        settings.remove(ASK_KEY)


@pytest.fixture
def no_confirmation(ask_to_delete) -> None:
    """Disable the confirmation, for tests about something else."""
    ask_to_delete(False)


def make_required(layer: QgsMapLayer) -> None:
    """Mark a layer as required by the project (clear its Removable flag).

    That is what the "Required" check box of Project Properties > Data
    Sources does. The new value is computed on ints and converted back to
    the enum: with PyQt6 (QGIS 4), ``&``, ``^`` and ``~`` on this flag give a
    plain int, which setFlags() rejects. The scoped enum name is valid with
    PyQt5 (QGIS 3) and required by PyQt6.
    """
    removable = QgsMapLayer.LayerFlag.Removable
    assert layer.flags() & removable, "layers are removable by default"
    layer.setFlags(QgsMapLayer.LayerFlag(int(layer.flags()) & ~int(removable)))
    assert not layer.flags() & removable


def add_feature(layer: QgsVectorLayer) -> None:
    """Start editing ``layer`` and add one feature, left unsaved."""
    assert layer.startEditing()
    assert layer.addFeature(QgsFeature(layer.fields()))
    assert layer.isModified()


# ---------------------------------------------------------------------------
# Plugin life cycle
# ---------------------------------------------------------------------------


def test_class_factory_returns_plugin(qgis_iface, plugin_class) -> None:
    """classFactory(iface), the entry point QGIS calls, builds the plugin."""
    import remove_layer_shortcut

    instance = remove_layer_shortcut.classFactory(qgis_iface)
    assert isinstance(instance, plugin_class)


def test_no_translator_without_translation(
    plugin_class, qgis_iface, qgis_new_project, monkeypatch
) -> None:
    """Without a .qm file for the language of QGIS, no translator is installed.

    The plugin's own translation files
    (resources/i18n/remove_layer_shortcut_<lang>.qm) only exist for some
    languages: a missing one must neither fail nor install an empty
    translator, and the English source strings are then shown.
    """
    from qgis.core import QgsSettings

    # A language for which the plugin will never ship a translation.
    monkeypatch.setattr(
        QgsSettings,
        "value",
        lambda self, key, *args, **kwargs: "xx_XX",
    )
    instance = plugin_class(qgis_iface)
    assert instance.translator is None


@pytest.mark.parametrize("locale", ["fr_FR", "fr_CA", "fr"])
def test_french_translation(
    plugin_class, qgis_iface, qgis_new_project, monkeypatch, locale
) -> None:
    """With QGIS in French, the plugin's own strings are shown in French.

    The translator is chosen from the first two letters of the QGIS locale
    (locale/userLocale), so every French locale gets the French .qm file.
    The tooltip is translated when the indicator is built, after the
    translator is installed: a module-level translation would stay English.
    """
    from qgis.core import QgsSettings
    from qgis.PyQt.QtCore import QCoreApplication

    from remove_layer_shortcut.gui.layer_tree_indicator import (
        RemoveLayerShortcutIndicator,
    )

    real_value = QgsSettings.value

    def fake_value(self, key, *args, **kwargs):
        # Only the language of QGIS is faked; every other setting is read.
        if key == "locale/userLocale":
            return locale
        return real_value(self, key, *args, **kwargs)

    monkeypatch.setattr(QgsSettings, "value", fake_value)
    instance = plugin_class(qgis_iface)
    try:
        assert instance.translator is not None
        assert RemoveLayerShortcutIndicator("any id").toolTip() == (
            "Supprimer la couche"
        )
        message = QCoreApplication.translate(
            "RemoveLayerShortcut",
            "The layer {} has unsaved changes. Save or discard them, then retry.",
        )
        assert message.format("roads") == (
            "La couche roads contient des modifications non enregistrées. "
            "Enregistrez-les ou abandonnez-les, puis réessayez."
        )
    finally:
        # Uninstall the translator, as unload() does (initGui() was not
        # called, so unload() itself would find no signal to disconnect):
        # the next tests must see the English strings.
        QCoreApplication.removeTranslator(instance.translator)
    assert RemoveLayerShortcutIndicator("any id").toolTip() == "Remove layer"


def test_unload_removes_translator(
    plugin_class, qgis_iface, qgis_new_project, monkeypatch
) -> None:
    """A disabled plugin leaves no translator behind in QGIS."""
    from qgis.core import QgsSettings

    from remove_layer_shortcut.gui.layer_tree_indicator import (
        RemoveLayerShortcutIndicator,
    )

    real_value = QgsSettings.value
    monkeypatch.setattr(
        QgsSettings,
        "value",
        lambda self, key, *args, **kwargs: (
            "fr_FR"
            if key == "locale/userLocale"
            else real_value(self, key, *args, **kwargs)
        ),
    )
    instance = plugin_class(qgis_iface)
    instance.initGui()
    assert instance.translator is not None
    instance.unload()
    assert instance.translator is None
    assert RemoveLayerShortcutIndicator("any id").toolTip() == "Remove layer"


def test_init_gui_and_unload_on_empty_project(
    plugin_class, qgis_iface, qgis_new_project
) -> None:
    """Start and stop without any layer: no error, no indicator left."""
    instance = plugin_class(qgis_iface)
    instance.initGui()
    assert instance.indicators == {}
    instance.unload()
    assert instance.indicators == {}


def test_indicator_added_to_existing_layers(
    plugin_class, qgis_iface, memory_layer, layer_tree_view, qgis_new_project
) -> None:
    """Layers already in the project when QGIS starts the plugin get one."""
    QgsProject.instance().addMapLayer(memory_layer)

    instance = plugin_class(qgis_iface)
    instance.initGui()
    try:
        assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1
    finally:
        instance.unload()


def test_indicator_added_to_layer_added_later(
    plugin, memory_layer, layer_tree_view
) -> None:
    """A layer added while the plugin runs gets exactly one indicator."""
    QgsProject.instance().addMapLayer(memory_layer)

    assert list(plugin.indicators) == [memory_layer.id()]
    assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1


def test_indicator_has_icon_and_tooltip(plugin, memory_layer) -> None:
    """The indicator shows the QGIS "remove layer" icon and a tooltip."""
    QgsProject.instance().addMapLayer(memory_layer)

    indicator = plugin.indicators[memory_layer.id()]
    assert not indicator.icon().isNull()
    # English source string: the tests run without the French translator.
    assert indicator.toolTip() == "Remove layer"


def test_indicator_follows_layer_moved_in_tree(
    plugin, memory_layer, layer_tree_view
) -> None:
    """Moving a layer into a group keeps its indicator.

    A move in the layer tree is a clone inserted at the new place followed by
    the removal of the old node (what QgsLayerTreeModel does on drag and
    drop); the plugin listens to addedChildren / willRemoveChildren, which
    the child nodes forward to the root.
    """
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    root = project.layerTreeRoot()
    group = root.addGroup("group")

    old_node = root.findLayer(memory_layer.id())
    group.addChildNode(old_node.clone())
    root.removeChildNode(old_node)

    new_node = root.findLayer(memory_layer.id())
    assert isinstance(new_node, QgsLayerTreeLayer)
    assert new_node.parent() is group
    assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1


def test_indicator_removed_with_layer(plugin, memory_layer) -> None:
    """Removing the layer from the project forgets its indicator."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()

    project.removeMapLayer(layer_id)

    assert plugin.indicators == {}


def test_unload_removes_indicators_and_signals(
    plugin_class, qgis_iface, memory_layer, layer_tree_view, qgis_new_project
) -> None:
    """After unload, no indicator remains and new layers get none."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    instance = plugin_class(qgis_iface)
    instance.initGui()

    instance.unload()

    assert instance.indicators == {}
    assert plugin_indicators(layer_tree_view, memory_layer.id()) == []

    # The signals are disconnected: a layer added now is ignored.
    other = QgsVectorLayer("Point?crs=EPSG:4326", "other", "memory")
    project.addMapLayer(other)
    assert instance.indicators == {}
    assert plugin_indicators(layer_tree_view, other.id()) == []


# ---------------------------------------------------------------------------
# Click on the indicator
# ---------------------------------------------------------------------------


def test_click_removes_layer(plugin, memory_layer, no_confirmation, dialogs) -> None:
    """A click on the indicator removes the layer from the project."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert project.mapLayer(layer_id) is None
    assert project.layerTreeRoot().findLayer(layer_id) is None
    assert plugin.indicators == {}
    assert dialogs.calls == []


def test_click_removes_only_its_layer(plugin, memory_layer, no_confirmation) -> None:
    """The other layers of the project are left untouched."""
    project = QgsProject.instance()
    other = QgsVectorLayer("Point?crs=EPSG:4326", "other", "memory")
    project.addMapLayers([memory_layer, other])
    # Keep the id: once removed, the layer is deleted by the project and any
    # call on the Python wrapper raises RuntimeError.
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert project.mapLayer(layer_id) is None
    assert project.mapLayer(other.id()) is other
    assert list(plugin.indicators) == [other.id()]


def test_click_with_index_of_clicked_row(
    plugin, memory_layer, layer_tree_view, no_confirmation
) -> None:
    """The index sent by the layers panel designates the node to remove."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()
    node = project.layerTreeRoot().findLayer(layer_id)
    index = layer_tree_view.node2index(node)
    assert index.isValid()

    click(plugin.indicators[layer_id], index)

    assert project.mapLayer(layer_id) is None


def test_click_on_indicator_of_removed_layer_does_nothing(
    plugin_class, qgis_new_project, dialogs
) -> None:
    """An indicator whose layer is gone must not raise when clicked."""
    from remove_layer_shortcut.gui.layer_tree_indicator import (
        RemoveLayerShortcutIndicator,
    )

    indicator = RemoveLayerShortcutIndicator("no_such_layer_id")
    click(indicator)  # no exception expected
    assert dialogs.calls == []


# ---------------------------------------------------------------------------
# Safeguard 1: required layers
# ---------------------------------------------------------------------------


def test_click_keeps_required_layer(plugin, memory_layer, dialogs) -> None:
    """A layer marked as required (not Removable) stays in the project.

    QGIS shows the "Required Layers" warning and stops there: no
    confirmation is asked.
    """
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    make_required(memory_layer)
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert project.mapLayer(layer_id) is not None
    assert dialogs.titles() == ["Required Layers"]
    assert memory_layer.name() in dialogs.calls[0][2]


def test_shift_does_not_bypass_required_layer(plugin, memory_layer, shift_key) -> None:
    """Shift only skips the confirmation, never the other safeguards."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    make_required(memory_layer)
    shift_key["held"] = True

    click(plugin.indicators[memory_layer.id()])

    assert project.mapLayer(memory_layer.id()) is not None


# ---------------------------------------------------------------------------
# Safeguard 2: layers in edit mode
# ---------------------------------------------------------------------------


def test_click_keeps_layer_with_unsaved_edits(plugin, memory_layer, dialogs) -> None:
    """A layer with pending edits stays, edits included, when the user cancels."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    add_feature(memory_layer)
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert project.mapLayer(layer_id) is not None
    assert memory_layer.isEditable()
    assert memory_layer.isModified()
    # The Save / Discard / Cancel question was asked, then nothing else.
    assert dialogs.titles() == ["Stop Editing"]
    assert memory_layer.name() in dialogs.calls[0][2]


def test_click_saves_edits_then_removes(
    plugin, memory_layer, dialogs, no_confirmation
) -> None:
    """Answering "Save" commits the edits, then removes the layer."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    add_feature(memory_layer)
    layer_id = memory_layer.id()
    committed = []
    memory_layer.afterCommitChanges.connect(lambda: committed.append(True))
    dialogs.question_answer = Button.Save

    click(plugin.indicators[layer_id])

    assert committed == [True]
    assert project.mapLayer(layer_id) is None


def test_click_discards_edits_then_removes(
    plugin, memory_layer, dialogs, no_confirmation
) -> None:
    """Answering "Discard" rolls the edits back, then removes the layer."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    add_feature(memory_layer)
    layer_id = memory_layer.id()
    rolled_back = []
    memory_layer.afterRollBack.connect(lambda: rolled_back.append(True))
    dialogs.question_answer = Button.Discard

    click(plugin.indicators[layer_id])

    assert rolled_back == [True]
    assert project.mapLayer(layer_id) is None


def test_click_on_unmodified_layer_in_edit_mode(
    plugin, memory_layer, dialogs, no_confirmation
) -> None:
    """In edit mode without change, QGIS leaves edit mode without asking."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    assert memory_layer.startEditing()
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert dialogs.calls == []
    assert project.mapLayer(layer_id) is None


def test_cancel_confirmation_after_save_keeps_layer(
    plugin, memory_layer, dialogs
) -> None:
    """The order is QGIS': edits are handled before the confirmation.

    Saving, then cancelling the confirmation, keeps the layer with its
    changes saved and edit mode closed, as in QGIS.
    """
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    add_feature(memory_layer)
    layer_id = memory_layer.id()
    dialogs.question_answer = Button.Save
    dialogs.confirm_answer = Button.Cancel

    click(plugin.indicators[layer_id])

    assert dialogs.titles() == ["Stop Editing", "Remove layers and groups"]
    assert project.mapLayer(layer_id) is not None
    assert not memory_layer.isEditable()
    assert memory_layer.featureCount() == 1


def test_buffered_transaction_group_names_all_modified_layers(
    plugin, memory_layer, dialogs
) -> None:
    """With buffered transaction groups, edits are saved / discarded together.

    QGIS then asks about every modified layer of the project ("A and B"),
    and Cancel keeps both layers with their edits.
    """
    project = QgsProject.instance()
    project.setTransactionMode(Qgis.TransactionMode.BufferedGroups)
    try:
        other = QgsVectorLayer(
            "Point?crs=EPSG:4326&field=name:string", "other", "memory"
        )
        project.addMapLayers([memory_layer, other])
        assert project.startEditing(memory_layer)
        assert memory_layer.addFeature(QgsFeature(memory_layer.fields()))
        assert other.addFeature(QgsFeature(other.fields()))
        assert memory_layer.isModified() and other.isModified()

        click(plugin.indicators[memory_layer.id()])

        assert dialogs.titles() == ["Stop Editing"]
        question = dialogs.calls[0][2]
        assert "points" in question and "other" in question
        assert project.mapLayer(memory_layer.id()) is not None
        assert memory_layer.isModified() and other.isModified()
    finally:
        project.rollBack(True, None)
        project.setTransactionMode(Qgis.TransactionMode.Disabled)


# ---------------------------------------------------------------------------
# Safeguard 2 (continued): mesh and point cloud layers in edit mode
# ---------------------------------------------------------------------------
#
# The plugin ports QgisApp::toggleEditingMeshLayer() and
# QgisApp::toggleEditingPointCloudLayer() (see core/layer_removal.py). These
# tests use the tiny data sets of tests/fixtures/ (copied into the temporary
# folder of each test by the mesh_layer / point_cloud_layer fixtures), so
# that saving really writes a file and discarding really leaves it as it was.

# Z value of the first vertex of tests/fixtures/mesh/tiny_mesh.2dm, and the
# value that the mesh tests give it while editing.
MESH_FIRST_Z = 100.0
MESH_EDITED_Z = 150.0

# Point cloud editing exists since QGIS 3.42 (QgsPointCloudLayer.startEditing,
# commitChanges, rollBack). With QGIS 3.34 a point cloud layer can never be
# in edit mode, so the editing tests are skipped: only the removal of a
# point cloud layer that is not in edit mode is tested there.
requires_point_cloud_editing = pytest.mark.skipif(
    not hasattr(QgsPointCloudLayer, "startEditing"),
    reason="point cloud editing exists since QGIS 3.42",
)


def canvas_transform(iface, layer: QgsMapLayer) -> QgsCoordinateTransform:
    """The transform that QGIS (and the plugin) use for mesh frame editing.

    QgisApp builds it from the layer CRS to the CRS of the map canvas; the
    plugin builds the same one when it saves or discards the edits.
    """
    return QgsCoordinateTransform(
        layer.crs(),
        iface.mapCanvas().mapSettings().destinationCrs(),
        QgsProject.instance(),
    )


def start_mesh_editing(iface, layer: QgsMeshLayer) -> None:
    """Start frame editing on ``layer``, as the "Toggle Editing" button does.

    Since QGIS 3.28, startFrameEditing(transform, fixErrors) returns
    ``(ok, QgsMeshEditingError)`` in Python (the error is an output
    argument in C++).
    """
    started, _error = layer.startFrameEditing(canvas_transform(iface, layer), False)
    assert started
    assert layer.isEditable()
    assert not layer.isModified()


def edit_mesh(layer: QgsMeshLayer) -> None:
    """Change the Z value of the first vertex: an unsaved mesh edit."""
    layer.meshEditor().changeZValues([0], [MESH_EDITED_Z])
    assert layer.isModified()


def first_vertex_z(path: Path) -> float:
    """Read the Z value of vertex 1 in a 2DM file ("ND 1 x y z" line).

    Reading the file itself, rather than a new layer, shows exactly what is
    on disk after the plugin saved or discarded the edits.
    """
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if fields[:2] == ["ND", "1"]:
            return float(fields[4])
    raise AssertionError(f"no vertex 1 in {path}")


def all_messages(iface) -> list[str]:
    """Every message pushed to the message bar of the stub iface.

    pytest-qgis' message bar files messages by level, and decides the level
    from the type of the arguments, which differs between PyQt5 and PyQt6:
    all levels are gathered so that the tests do not depend on it.
    """
    bar = iface.messageBar()
    return [message for messages in bar.messages.values() for message in messages]


def test_mesh_not_in_edit_mode_is_removed(
    plugin, mesh_layer, dialogs, no_confirmation
) -> None:
    """A mesh layer that is not being edited is removed without question."""
    project = QgsProject.instance()
    project.addMapLayer(mesh_layer)
    layer_id = mesh_layer.id()

    click(plugin.indicators[layer_id])

    assert dialogs.calls == []
    assert project.mapLayer(layer_id) is None


def test_mesh_unmodified_in_edit_mode_is_removed_silently(
    plugin, mesh_layer, dialogs, no_confirmation, qgis_iface
) -> None:
    """In frame edit mode without change, edit mode is left without asking."""
    project = QgsProject.instance()
    project.addMapLayer(mesh_layer)
    start_mesh_editing(qgis_iface, mesh_layer)
    stopped = []
    mesh_layer.editingStopped.connect(lambda: stopped.append(True))
    layer_id = mesh_layer.id()

    click(plugin.indicators[layer_id])

    assert dialogs.calls == []
    assert stopped == [True]
    assert project.mapLayer(layer_id) is None


def test_mesh_with_unsaved_edits_kept_on_cancel(
    plugin, mesh_layer, dialogs, qgis_iface, tmp_path
) -> None:
    """Cancel keeps the mesh layer, in edit mode, with its edits unsaved."""
    project = QgsProject.instance()
    project.addMapLayer(mesh_layer)
    start_mesh_editing(qgis_iface, mesh_layer)
    edit_mesh(mesh_layer)
    layer_id = mesh_layer.id()
    dialogs.question_answer = Button.Cancel

    click(plugin.indicators[layer_id])

    # Only the Save / Discard / Cancel question, naming the layer.
    assert dialogs.titles() == ["Stop Editing"]
    assert mesh_layer.name() in dialogs.calls[0][2]
    assert project.mapLayer(layer_id) is mesh_layer
    assert mesh_layer.isEditable()
    assert mesh_layer.isModified()
    assert first_vertex_z(tmp_path / "tiny_mesh.2dm") == MESH_FIRST_Z


def test_mesh_save_writes_the_file_then_removes(
    plugin, mesh_layer, dialogs, no_confirmation, qgis_iface, tmp_path
) -> None:
    """Save commits the mesh frame to the 2DM file, then removes the layer."""
    project = QgsProject.instance()
    project.addMapLayer(mesh_layer)
    start_mesh_editing(qgis_iface, mesh_layer)
    edit_mesh(mesh_layer)
    layer_id = mesh_layer.id()
    dialogs.question_answer = Button.Save

    click(plugin.indicators[layer_id])

    assert dialogs.titles() == ["Stop Editing"]
    assert project.mapLayer(layer_id) is None
    assert first_vertex_z(tmp_path / "tiny_mesh.2dm") == MESH_EDITED_Z


def test_mesh_discard_leaves_the_file_then_removes(
    plugin, mesh_layer, dialogs, no_confirmation, qgis_iface, tmp_path
) -> None:
    """Discard rolls the mesh edits back, file untouched, then removes."""
    project = QgsProject.instance()
    project.addMapLayer(mesh_layer)
    start_mesh_editing(qgis_iface, mesh_layer)
    edit_mesh(mesh_layer)
    stopped = []
    mesh_layer.editingStopped.connect(lambda: stopped.append(True))
    layer_id = mesh_layer.id()
    dialogs.question_answer = Button.Discard

    click(plugin.indicators[layer_id])

    assert dialogs.titles() == ["Stop Editing"]
    assert stopped == [True]
    assert project.mapLayer(layer_id) is None
    assert first_vertex_z(tmp_path / "tiny_mesh.2dm") == MESH_FIRST_Z


def test_mesh_failed_save_keeps_layer_and_edits(
    plugin, mesh_layer, dialogs, qgis_iface, monkeypatch, tmp_path
) -> None:
    """When saving fails, the layer stays with its edits and a warning shows.

    A real write error cannot be provoked reliably (the tests may run as
    root, which ignores file permissions): commitFrameEditing() is replaced
    on this layer by one that fails without doing anything, as a failed
    commit leaves the edits in QGIS.
    """
    project = QgsProject.instance()
    project.addMapLayer(mesh_layer)
    start_mesh_editing(qgis_iface, mesh_layer)
    edit_mesh(mesh_layer)
    layer_id = mesh_layer.id()
    monkeypatch.setattr(mesh_layer, "commitFrameEditing", lambda *args: False)
    qgis_iface.messageBar().clear_messages()
    dialogs.question_answer = Button.Save

    click(plugin.indicators[layer_id])

    # No confirmation is asked: the removal stopped at the failed save.
    assert dialogs.titles() == ["Stop Editing"]
    assert project.mapLayer(layer_id) is mesh_layer
    assert mesh_layer.isEditable()
    assert mesh_layer.isModified()
    assert first_vertex_z(tmp_path / "tiny_mesh.2dm") == MESH_FIRST_Z
    assert any(mesh_layer.name() in message for message in all_messages(qgis_iface))


def test_point_cloud_not_in_edit_mode_is_removed(
    plugin, point_cloud_layer, dialogs, no_confirmation
) -> None:
    """A point cloud layer that is not being edited is removed without question.

    This is the only point cloud case with QGIS 3.34 to 3.40, where point
    clouds cannot be edited.
    """
    project = QgsProject.instance()
    project.addMapLayer(point_cloud_layer)
    layer_id = point_cloud_layer.id()
    assert not point_cloud_layer.isEditable()

    click(plugin.indicators[layer_id])

    assert dialogs.calls == []
    assert project.mapLayer(layer_id) is None


@requires_point_cloud_editing
def test_point_cloud_unmodified_in_edit_mode_is_removed_silently(
    plugin, point_cloud_layer, dialogs, no_confirmation
) -> None:
    """In edit mode without change, edit mode is left without asking."""
    project = QgsProject.instance()
    project.addMapLayer(point_cloud_layer)
    assert point_cloud_layer.startEditing()
    assert not point_cloud_layer.isModified()
    stopped = []
    point_cloud_layer.editingStopped.connect(lambda: stopped.append(True))
    layer_id = point_cloud_layer.id()

    click(plugin.indicators[layer_id])

    assert dialogs.calls == []
    assert stopped == [True]
    assert project.mapLayer(layer_id) is None


@pytest.fixture
def modified_point_cloud(point_cloud_layer, monkeypatch) -> QgsPointCloudLayer:
    """The point cloud layer, added to the project, in edit mode, "modified".

    PyQGIS cannot modify a point cloud: QgsPointCloudLayer.changeAttributeValue()
    and the point cloud undo commands are not exposed to Python (SIP_SKIP /
    SIP_NO_FILE in the 3.44 and 4.2 sources). The edit session is real
    (startEditing()), and only isModified() is replaced on this layer, so
    that the plugin sees unsaved changes. Saving or discarding then really
    calls QgsPointCloudLayer.commitChanges() / rollBack(), whose calls are
    recorded in ``layer.calls``.
    """
    QgsProject.instance().addMapLayer(point_cloud_layer)
    assert point_cloud_layer.startEditing()
    monkeypatch.setattr(point_cloud_layer, "isModified", lambda: True)

    calls: list[str] = []
    real_commit = point_cloud_layer.commitChanges
    real_rollback = point_cloud_layer.rollBack

    def commit_changes(stop_editing: bool = True) -> bool:
        calls.append("commitChanges")
        return real_commit(stop_editing)

    def roll_back() -> bool:
        calls.append("rollBack")
        return real_rollback()

    monkeypatch.setattr(point_cloud_layer, "commitChanges", commit_changes)
    monkeypatch.setattr(point_cloud_layer, "rollBack", roll_back)
    point_cloud_layer.calls = calls
    return point_cloud_layer


@requires_point_cloud_editing
def test_point_cloud_with_unsaved_edits_kept_on_cancel(
    plugin, modified_point_cloud, dialogs
) -> None:
    """Cancel keeps the point cloud layer in edit mode, edits untouched."""
    layer = modified_point_cloud
    dialogs.question_answer = Button.Cancel

    click(plugin.indicators[layer.id()])

    assert dialogs.titles() == ["Stop Editing"]
    assert layer.name() in dialogs.calls[0][2]
    assert layer.calls == []
    assert QgsProject.instance().mapLayer(layer.id()) is layer
    assert layer.isEditable()


@requires_point_cloud_editing
def test_point_cloud_save_commits_then_removes(
    plugin, modified_point_cloud, dialogs, no_confirmation
) -> None:
    """Save commits the point cloud edits, then removes the layer."""
    layer = modified_point_cloud
    layer_id = layer.id()
    stopped = []
    layer.editingStopped.connect(lambda: stopped.append(True))
    dialogs.question_answer = Button.Save

    click(plugin.indicators[layer_id])

    assert dialogs.titles() == ["Stop Editing"]
    assert layer.calls == ["commitChanges"]
    assert stopped == [True]
    assert QgsProject.instance().mapLayer(layer_id) is None


@requires_point_cloud_editing
def test_point_cloud_discard_rolls_back_then_removes(
    plugin, modified_point_cloud, dialogs, no_confirmation
) -> None:
    """Discard rolls the point cloud edits back, then removes the layer."""
    layer = modified_point_cloud
    layer_id = layer.id()
    stopped = []
    layer.editingStopped.connect(lambda: stopped.append(True))
    dialogs.question_answer = Button.Discard

    click(plugin.indicators[layer_id])

    assert dialogs.titles() == ["Stop Editing"]
    assert layer.calls == ["rollBack"]
    assert stopped == [True]
    assert QgsProject.instance().mapLayer(layer_id) is None


@requires_point_cloud_editing
def test_point_cloud_failed_save_keeps_layer(
    plugin, modified_point_cloud, dialogs, qgis_iface, monkeypatch
) -> None:
    """When saving fails, the layer stays in edit mode and a warning shows."""
    layer = modified_point_cloud
    monkeypatch.setattr(layer, "commitChanges", lambda *args: False)
    qgis_iface.messageBar().clear_messages()
    dialogs.question_answer = Button.Save

    click(plugin.indicators[layer.id()])

    assert dialogs.titles() == ["Stop Editing"]
    assert QgsProject.instance().mapLayer(layer.id()) is layer
    assert layer.isEditable()
    assert any(layer.name() in message for message in all_messages(qgis_iface))


# ---------------------------------------------------------------------------
# Safeguard 3: running tasks
# ---------------------------------------------------------------------------


class WaitUntilCanceledTask(QgsTask):
    """A task that keeps running until it is canceled."""

    def run(self) -> bool:
        while not self.isCanceled():
            time.sleep(0.01)
        return False


def wait_for(predicate, timeout: float = 10.0) -> None:
    """Process Qt events until ``predicate()`` is true (or fail)."""
    deadline = time.monotonic() + timeout
    while not predicate():
        assert time.monotonic() < deadline, "timeout"
        QApplication.processEvents()
        time.sleep(0.01)


def test_click_keeps_layer_used_by_task(
    plugin, memory_layer, dialogs, no_confirmation
) -> None:
    """A layer used by a task of the task manager is refused, like in QGIS."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()
    manager = QgsApplication.taskManager()
    task = WaitUntilCanceledTask("plugin test task", QgsTask.Flag.CanCancel)
    task.setDependentLayers([memory_layer])
    manager.addTask(task)
    try:
        click(plugin.indicators[layer_id])

        assert project.mapLayer(layer_id) is not None
        assert dialogs.titles() == ["Active Tasks"]
        assert "plugin test task" in dialogs.calls[0][2]
    finally:
        manager.cancelAll()
        wait_for(lambda: manager.countActiveTasks() == 0)

    # Once the task is over, the layer can be removed.
    wait_for(lambda: not manager.tasksDependentOnLayer(memory_layer))
    click(plugin.indicators[layer_id])
    assert project.mapLayer(layer_id) is None


# ---------------------------------------------------------------------------
# Safeguard 4: confirmation (qgis/askToDeleteLayers, Shift)
# ---------------------------------------------------------------------------


def test_click_asks_confirmation(plugin, memory_layer, ask_to_delete, dialogs) -> None:
    """With the QGIS confirmation enabled, answering "Cancel" keeps the layer."""
    ask_to_delete(True)
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert project.mapLayer(layer_id) is not None
    assert dialogs.titles() == ["Remove layers and groups"]


def test_confirmation_is_asked_by_default(
    plugin, memory_layer, ask_to_delete, dialogs
) -> None:
    """QGIS asks when the setting was never set (its default is true)."""
    QgsSettings().remove(ASK_KEY)
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)

    click(plugin.indicators[memory_layer.id()])

    assert project.mapLayer(memory_layer.id()) is not None
    assert dialogs.titles() == ["Remove layers and groups"]


def test_click_removes_after_ok(plugin, memory_layer, ask_to_delete, dialogs) -> None:
    """Answering "OK" to the confirmation removes the layer."""
    ask_to_delete(True)
    dialogs.confirm_answer = Button.Ok
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert project.mapLayer(layer_id) is None


def test_shift_skips_confirmation(
    plugin, memory_layer, ask_to_delete, dialogs, shift_key
) -> None:
    """Holding Shift removes without asking, as in QGIS."""
    ask_to_delete(True)
    shift_key["held"] = True
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert dialogs.calls == []
    assert project.mapLayer(layer_id) is None


def test_shift_does_not_skip_unsaved_edits(
    plugin, memory_layer, ask_to_delete, dialogs, shift_key
) -> None:
    """Shift skips the confirmation but still protects unsaved edits."""
    ask_to_delete(True)
    shift_key["held"] = True
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    add_feature(memory_layer)

    click(plugin.indicators[memory_layer.id()])

    assert dialogs.titles() == ["Stop Editing"]
    assert project.mapLayer(memory_layer.id()) is not None
    assert memory_layer.isModified()


def test_confirmation_message_counts_one_entry(
    plugin, memory_layer, ask_to_delete, dialogs
) -> None:
    """The text is QGIS' own "Remove %n legend entries?" with n = 1."""
    ask_to_delete(True)
    QgsProject.instance().addMapLayer(memory_layer)

    click(plugin.indicators[memory_layer.id()])

    text = dialogs.calls[0][2]
    assert "%n" not in text
    assert "1" in text
