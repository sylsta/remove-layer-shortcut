# SPDX-License-Identifier: GPL-3.0-or-later
"""QGIS tests of the Remove Layer Shortcut plugin.

They run in the qgis/qgis Docker images (QGIS 3 / Qt5 and QGIS 4 / Qt6), with
pytest-qgis (see conftest.py). Run from the repository root::

    QT_QPA_PLATFORM=offscreen python3 -m pytest tests/qgis

What is checked: the plugin puts one indicator on each layer and on each
group of the layer tree (present at start-up, added later, moved in the
tree, nested groups included), removes them when a node goes away or the
plugin is unloaded, and a click on the indicator removes the layer, or the
group with all its layers, with the safeguards of the native QGIS
command, QgisApp::removeLayer() (src/app/qgisapp.cpp, same logic in the
3.34, 3.44, 4.2 and master sources): required layers are refused, unsaved
edits are saved or discarded on request (Cancel keeps everything), for
vector, mesh and point cloud layers (point clouds can only be edited since
QGIS 3.42: those tests are skipped with an older QGIS), layers
used by a running task are refused, and the "qgis/askToDeleteLayers"
confirmation is asked unless Shift is held down.

Also checked: the settings (buttons on layers and/or groups, excluded layer
types, applied at once) and the removal of the whole selection when the
clicked entry belongs to it, with real mouse clicks on the layers panel.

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
    QgsGroupLayer,
    QgsLayerTreeGroup,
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
      the next answer of ``question_answers`` while that list is not empty
      (one answer per question, for the layers of a group), then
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
        self.question_answers: list = []
        self.confirm_answer = Button.Cancel

    @staticmethod
    def _buttons(args, kwargs):
        """The ``buttons`` argument of a static QMessageBox call, if any."""
        if "buttons" in kwargs:
            return kwargs["buttons"]
        return args[3] if len(args) > 3 else None

    def question(self, *args, **kwargs):
        self.calls.append(("question", args[1], args[2]))
        if self.question_answers:
            return self.question_answers.pop(0)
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


@pytest.fixture(autouse=True)
def plugin_settings():
    """Start every test with the default settings of the plugin.

    Yields a function that stores new settings, given as keyword arguments
    (``plugin_settings(buttons_on="layers")``), before the plugin is started
    or before ``apply_settings()``. The stored settings are removed after
    the test, so that no test depends on another one.
    """
    from remove_layer_shortcut.toolbelt.preferences import PlgOptionsManager

    PlgOptionsManager.reset()

    def store(**values) -> None:
        settings = PlgOptionsManager.get_plg_settings()
        for key, value in values.items():
            setattr(settings, key, value)
        PlgOptionsManager.save_from_object(settings)

    yield store

    PlgOptionsManager.reset()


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
        RemoveGroupShortcutIndicator,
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
        assert RemoveGroupShortcutIndicator().toolTip() == "Supprimer le groupe"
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
    assert RemoveGroupShortcutIndicator().toolTip() == "Remove group"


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


def _geopackage_with_two_layers(folder: Path) -> str:
    """Write a GeoPackage holding two point layers, "first" and "second".

    Both layers share the GeoPackage connection, so that QGIS puts them in
    one transaction group in the AutomaticGroups transaction mode.
    """
    from qgis.core import QgsVectorFileWriter

    path = str(folder / "two_layers.gpkg")
    for index, name in enumerate(["first", "second"]):
        source = QgsVectorLayer("Point?crs=EPSG:4326&field=name:string", name, "memory")
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = name
        if index:
            options.actionOnExistingFile = (
                QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
            )
        result = QgsVectorFileWriter.writeAsVectorFormatV3(
            source, path, QgsProject.instance().transformContext(), options
        )
        assert result[0] == QgsVectorFileWriter.WriterError.NoError, result
    return path


def test_automatic_transaction_group_lists_the_modified_layers_of_the_group(
    tmp_path,
) -> None:
    """In the AutomaticGroups mode, the modified layers of the group are listed.

    Regression test: the group used to be looked up with
    QgsTransaction.connectionString(source), a static C++ method that PyQGIS
    does not expose (SIP_SKIP), which raised TypeError.
    """
    from remove_layer_shortcut.core.layer_removal import (
        _modified_layers_of_vector_layer,
    )

    project = QgsProject.instance()
    project.setTransactionMode(Qgis.TransactionMode.AutomaticGroups)
    path = _geopackage_with_two_layers(tmp_path)
    first = QgsVectorLayer(f"{path}|layername=first", "first", "ogr")
    second = QgsVectorLayer(f"{path}|layername=second", "second", "ogr")
    assert first.isValid() and second.isValid()
    try:
        project.addMapLayers([first, second])
        assert project.startEditing(first)
        assert first.isEditable() and second.isEditable()
        assert first.addFeature(QgsFeature(first.fields()))
        assert second.addFeature(QgsFeature(second.fields()))

        names = [layer.name() for layer in _modified_layers_of_vector_layer(first)]
        assert names == ["first", "second"]
        names = [layer.name() for layer in _modified_layers_of_vector_layer(second)]
        assert names == ["second", "first"]
    finally:
        project.rollBack(True, None)
        project.removeAllMapLayers()
        project.setTransactionMode(Qgis.TransactionMode.Disabled)


def test_automatic_transaction_mode_keeps_edits_of_a_layer_outside_groups(
    memory_layer,
) -> None:
    """A modified layer that is in no transaction group is still asked about.

    A memory layer has no transaction: QgisApp finds no group and would leave
    edit mode silently; the plugin lists the layer, so that its edits are
    saved, discarded or kept, never lost.
    """
    from remove_layer_shortcut.core.layer_removal import (
        _modified_layers_of_vector_layer,
    )

    project = QgsProject.instance()
    project.setTransactionMode(Qgis.TransactionMode.AutomaticGroups)
    try:
        project.addMapLayer(memory_layer)
        assert memory_layer.startEditing()
        assert memory_layer.addFeature(QgsFeature(memory_layer.fields()))
        assert _modified_layers_of_vector_layer(memory_layer) == [memory_layer]
    finally:
        memory_layer.rollBack()
        project.removeAllMapLayers()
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


# ---------------------------------------------------------------------------
# Groups: indicators
# ---------------------------------------------------------------------------
#
# Every group of the tree carries the single group indicator of the plugin
# (plugin.group_indicator). The tests below check that it follows the
# groups (start-up, new groups, nested groups, drag and drop, removal), and
# that the layers of a group moved as a whole keep their own indicator.


def new_layer(name: str) -> QgsVectorLayer:
    """A small in-memory point layer named ``name``."""
    layer = QgsVectorLayer("Point?crs=EPSG:4326&field=name:string", name, "memory")
    assert layer.isValid()
    return layer


def add_layer_to_group(layer: QgsMapLayer, group: QgsLayerTreeGroup) -> None:
    """Add ``layer`` to the project and give it a node in ``group`` only.

    ``addMapLayer(layer, False)`` adds the layer without node: the node is
    then created where the test wants it, as QGIS does when a layer is
    loaded into the selected group.
    """
    QgsProject.instance().addMapLayer(layer, False)
    group.addLayer(layer)


def group_indicators(plugin, view, node) -> list:
    """The group indicators of the plugin attached to ``node``."""
    return [ind for ind in view.indicators(node) if ind is plugin.group_indicator]


def click_group(plugin, view, group: QgsLayerTreeGroup) -> None:
    """Click the group indicator on the row of ``group``.

    The group indicator is shared by all groups: the clicked row, sent by
    the view as a QModelIndex, tells which group to remove.
    """
    index = view.node2index(group)
    assert index.isValid()
    plugin.group_indicator.clicked.emit(index)


@pytest.fixture
def nested_groups():
    """A tree "outer" > ("layer a", "inner" > "layer b"), in a new project.

    Returns a dict with the two groups and the two layer ids (a removed
    layer is deleted by the project: its Python wrapper must not be used
    afterwards, its id can).
    """
    root = QgsProject.instance().layerTreeRoot()
    outer = root.addGroup("outer")
    layer_a = new_layer("layer a")
    add_layer_to_group(layer_a, outer)
    inner = outer.addGroup("inner")
    layer_b = new_layer("layer b")
    add_layer_to_group(layer_b, inner)
    return {
        "outer": outer,
        "inner": inner,
        "layer_a": layer_a,
        "layer_b": layer_b,
        "a": layer_a.id(),
        "b": layer_b.id(),
    }


def test_group_indicator_added_to_existing_groups(
    plugin_class, qgis_iface, layer_tree_view, qgis_new_project
) -> None:
    """Groups already in the tree when QGIS starts the plugin get the indicator."""
    root = QgsProject.instance().layerTreeRoot()
    outer = root.addGroup("outer")
    inner = outer.addGroup("inner")
    instance = plugin_class(qgis_iface)
    instance.initGui()
    try:
        assert len(group_indicators(instance, layer_tree_view, outer)) == 1
        assert len(group_indicators(instance, layer_tree_view, inner)) == 1
    finally:
        instance.unload()


def test_group_indicator_added_to_new_groups(plugin, layer_tree_view) -> None:
    """A group created while the plugin runs, at any depth, gets the indicator."""
    root = QgsProject.instance().layerTreeRoot()
    outer = root.addGroup("outer")
    inner = outer.addGroup("inner")

    assert len(group_indicators(plugin, layer_tree_view, outer)) == 1
    assert len(group_indicators(plugin, layer_tree_view, inner)) == 1


def test_group_indicator_has_icon_and_tooltip(plugin) -> None:
    """The group indicator shows the QGIS "remove" icon and its own tooltip."""
    assert not plugin.group_indicator.icon().isNull()
    # English source string: the tests run without the French translator.
    assert plugin.group_indicator.toolTip() == "Remove group"


def test_layer_node_has_no_group_indicator(
    plugin, memory_layer, layer_tree_view
) -> None:
    """A layer node carries the layer indicator only, never the group one."""
    QgsProject.instance().addMapLayer(memory_layer)
    node = QgsProject.instance().layerTreeRoot().findLayer(memory_layer.id())

    assert group_indicators(plugin, layer_tree_view, node) == []


def test_indicators_follow_group_moved_in_tree(
    plugin, nested_groups, layer_tree_view
) -> None:
    """Moving a group keeps the indicators of the group and of its content.

    QgsLayerTreeModel moves a node by drag and drop by inserting a copy of
    it at the new place, then removing the original. When the copy of a
    group is inserted, QGIS re-inserts its children one by one
    (QgsLayerTreeNode::insertChildrenPrivate), so every node of the copy is
    signalled and gets its indicator back.
    """
    root = QgsProject.instance().layerTreeRoot()
    outer = nested_groups["outer"]
    target = root.addGroup("target")

    target.addChildNode(outer.clone())
    root.removeChildNode(outer)

    moved_outer = target.findGroup("outer")
    moved_inner = moved_outer.findGroup("inner")
    assert len(group_indicators(plugin, layer_tree_view, moved_outer)) == 1
    assert len(group_indicators(plugin, layer_tree_view, moved_inner)) == 1
    # The layers moved with the group still have their indicator.
    assert len(plugin_indicators(layer_tree_view, nested_groups["a"])) == 1
    assert len(plugin_indicators(layer_tree_view, nested_groups["b"])) == 1
    # They stayed in the project: moving is not removing.
    assert set(plugin.indicators) == {nested_groups["a"], nested_groups["b"]}


def test_indicators_detached_from_nested_nodes(
    plugin, nested_groups, layer_tree_view, monkeypatch
) -> None:
    """Removing a group detaches the indicators of every node below it.

    QgsLayerTreeView keeps its indicators in a table keyed by node address
    and never cleans it by itself: the plugin must detach the indicators of
    the removed group and of all its children before they are deleted (QGIS
    signals the children first, see QgsLayerTreeNode::removeChildrenPrivate).
    The calls to removeIndicator() are recorded by node name.
    """
    detached: list[str] = []
    real_remove = layer_tree_view.removeIndicator

    def record(node, indicator):
        detached.append(node.name())
        real_remove(node, indicator)

    monkeypatch.setattr(layer_tree_view, "removeIndicator", record)

    QgsProject.instance().layerTreeRoot().removeChildNode(nested_groups["outer"])

    assert {"outer", "inner", "layer a", "layer b"} <= set(detached)


def test_unload_removes_group_indicator(
    plugin_class, qgis_iface, layer_tree_view, qgis_new_project
) -> None:
    """After unload, no group carries the indicator and new groups get none."""
    root = QgsProject.instance().layerTreeRoot()
    group = root.addGroup("group")
    instance = plugin_class(qgis_iface)
    instance.initGui()
    indicator = instance.group_indicator
    assert indicator in layer_tree_view.indicators(group)

    instance.unload()

    assert instance.group_indicator is None
    assert indicator not in layer_tree_view.indicators(group)
    other = root.addGroup("other")
    assert indicator not in layer_tree_view.indicators(other)


# ---------------------------------------------------------------------------
# Groups: click on the group indicator
# ---------------------------------------------------------------------------


def test_click_removes_group_and_its_layers(
    plugin, nested_groups, layer_tree_view, no_confirmation, dialogs
) -> None:
    """The group, its sub-groups and all their layers leave the project."""
    project = QgsProject.instance()
    root = project.layerTreeRoot()

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert root.findGroup("outer") is None
    assert root.findGroup("inner") is None
    assert project.mapLayer(nested_groups["a"]) is None
    assert project.mapLayer(nested_groups["b"]) is None
    assert plugin.indicators == {}
    assert dialogs.calls == []


def test_click_removes_only_the_clicked_group(
    plugin, nested_groups, layer_tree_view, no_confirmation
) -> None:
    """A click on a sub-group leaves its parent group and siblings in place."""
    project = QgsProject.instance()

    click_group(plugin, layer_tree_view, nested_groups["inner"])

    assert project.layerTreeRoot().findGroup("outer") is not None
    assert project.layerTreeRoot().findGroup("inner") is None
    assert project.mapLayer(nested_groups["a"]) is not None
    assert project.mapLayer(nested_groups["b"]) is None


def test_click_on_group_without_index_does_nothing(
    plugin, nested_groups, no_confirmation, dialogs
) -> None:
    """Without the clicked row, nothing tells which group to remove."""
    plugin.group_indicator.clicked.emit(QModelIndex())

    assert QgsProject.instance().layerTreeRoot().findGroup("outer") is not None
    assert QgsProject.instance().mapLayer(nested_groups["a"]) is not None
    assert dialogs.calls == []


def test_required_layer_in_sub_group_keeps_whole_group(
    plugin, nested_groups, layer_tree_view, dialogs
) -> None:
    """One required layer, even deep in a sub-group, refuses the whole removal.

    QGIS lists the required layers in a single "Required Layers" warning and
    removes nothing.
    """
    make_required(nested_groups["layer_b"])
    project = QgsProject.instance()

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert dialogs.titles() == ["Required Layers"]
    assert "layer b" in dialogs.calls[0][2]
    assert "layer a" not in dialogs.calls[0][2]
    assert project.layerTreeRoot().findGroup("outer") is not None
    assert project.mapLayer(nested_groups["a"]) is not None
    assert project.mapLayer(nested_groups["b"]) is not None


def test_required_layers_listed_together(
    plugin, nested_groups, layer_tree_view, dialogs
) -> None:
    """Several required layers are named in the same warning, one per line."""
    make_required(nested_groups["layer_a"])
    make_required(nested_groups["layer_b"])

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert dialogs.titles() == ["Required Layers"]
    assert "layer a\nlayer b" in dialogs.calls[0][2]


def test_unsaved_edits_asked_in_tree_order_and_cancel_keeps_group(
    plugin, nested_groups, layer_tree_view, dialogs
) -> None:
    """Each modified layer is asked about, in the order of the tree.

    "Save" for the first layer then "Cancel" for the second stops the
    removal: the group and both layers stay. As in QGIS, the choice already
    made for the first layer is kept (its edits are saved).
    """
    layer_a = nested_groups["layer_a"]
    layer_b = nested_groups["layer_b"]
    add_feature(layer_a)
    add_feature(layer_b)
    dialogs.question_answers = [Button.Save, Button.Cancel]

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert dialogs.titles() == ["Stop Editing", "Stop Editing"]
    assert "layer a" in dialogs.calls[0][2]
    assert "layer b" in dialogs.calls[1][2]
    assert QgsProject.instance().layerTreeRoot().findGroup("outer") is not None
    assert not layer_a.isEditable() and layer_a.featureCount() == 1
    assert layer_b.isModified()


def test_unsaved_edits_discarded_then_group_removed(
    plugin, nested_groups, layer_tree_view, dialogs, no_confirmation
) -> None:
    """Answering "Discard" for every modified layer removes the whole group."""
    add_feature(nested_groups["layer_a"])
    add_feature(nested_groups["layer_b"])
    dialogs.question_answer = Button.Discard

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert dialogs.titles() == ["Stop Editing", "Stop Editing"]
    assert QgsProject.instance().mapLayer(nested_groups["a"]) is None
    assert QgsProject.instance().mapLayer(nested_groups["b"]) is None


def test_task_on_layer_of_group_keeps_group(
    plugin, nested_groups, layer_tree_view, dialogs, no_confirmation
) -> None:
    """A task running on one layer of a sub-group refuses the whole removal."""
    manager = QgsApplication.taskManager()
    task = WaitUntilCanceledTask("group test task", QgsTask.Flag.CanCancel)
    task.setDependentLayers([nested_groups["layer_b"]])
    manager.addTask(task)
    try:
        click_group(plugin, layer_tree_view, nested_groups["outer"])

        assert dialogs.titles() == ["Active Tasks"]
        assert "group test task" in dialogs.calls[0][2]
        assert QgsProject.instance().layerTreeRoot().findGroup("outer") is not None
        assert QgsProject.instance().mapLayer(nested_groups["b"]) is not None
    finally:
        manager.cancelAll()
        wait_for(lambda: manager.countActiveTasks() == 0)


def test_group_confirmation_counts_one_entry(
    plugin, nested_groups, layer_tree_view, ask_to_delete, dialogs
) -> None:
    """The confirmation counts the removed node, not its layers, as in QGIS.

    "Remove %n legend entries?" with n = 1 for a group of two layers; Cancel
    keeps everything.
    """
    ask_to_delete(True)

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert dialogs.titles() == ["Remove layers and groups"]
    text = dialogs.calls[0][2]
    assert "%n" not in text and "1" in text and "2" not in text
    assert QgsProject.instance().layerTreeRoot().findGroup("outer") is not None


def test_group_removed_after_ok(
    plugin, nested_groups, layer_tree_view, ask_to_delete, dialogs
) -> None:
    """Answering "OK" to the confirmation removes the group."""
    ask_to_delete(True)
    dialogs.confirm_answer = Button.Ok

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert QgsProject.instance().layerTreeRoot().findGroup("outer") is None


def test_shift_skips_group_confirmation(
    plugin, nested_groups, layer_tree_view, ask_to_delete, dialogs, shift_key
) -> None:
    """Holding Shift removes the group without asking, as in QGIS."""
    ask_to_delete(True)
    shift_key["held"] = True

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert dialogs.calls == []
    assert QgsProject.instance().layerTreeRoot().findGroup("outer") is None


def test_empty_group_removed_without_confirmation(
    plugin, layer_tree_view, ask_to_delete, dialogs
) -> None:
    """QGIS never asks before removing a single empty group."""
    ask_to_delete(True)
    root = QgsProject.instance().layerTreeRoot()
    group = root.addGroup("empty")

    click_group(plugin, layer_tree_view, group)

    assert dialogs.calls == []
    assert root.findGroup("empty") is None


def test_group_with_only_empty_sub_group_asks_confirmation(
    plugin, layer_tree_view, ask_to_delete, dialogs
) -> None:
    """A group holding an empty sub-group is not empty: QGIS asks."""
    ask_to_delete(True)
    root = QgsProject.instance().layerTreeRoot()
    group = root.addGroup("outer")
    group.addGroup("inner")

    click_group(plugin, layer_tree_view, group)

    assert dialogs.titles() == ["Remove layers and groups"]
    assert root.findGroup("outer") is not None


def make_private(layer: QgsMapLayer) -> None:
    """Flag a layer as private (hidden from the layers panel)."""
    private = QgsMapLayer.LayerFlag.Private
    layer.setFlags(QgsMapLayer.LayerFlag(int(layer.flags()) | int(private)))
    assert layer.flags() & private


def test_confirmation_lists_hidden_direct_children(
    plugin, nested_groups, layer_tree_view, ask_to_delete, dialogs
) -> None:
    """Hidden layers among the direct children of the group are announced.

    QGIS only looks at the direct children of the removed nodes: a hidden
    layer of a sub-group is removed without being named.
    """
    ask_to_delete(True)
    make_private(nested_groups["layer_a"])
    make_private(nested_groups["layer_b"])

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    text = dialogs.calls[0][2]
    assert "The following hidden layers will be removed:\nlayer a" in text
    assert "layer b" not in text


def test_confirmation_lists_at_most_ten_hidden_layers(
    plugin, layer_tree_view, ask_to_delete, dialogs
) -> None:
    """Past ten hidden layers, QGIS adds "(N more hidden layer(s))"."""
    ask_to_delete(True)
    group = QgsProject.instance().layerTreeRoot().addGroup("hidden")
    for number in range(12):
        layer = new_layer(f"hidden {number:02d}")
        make_private(layer)
        add_layer_to_group(layer, group)

    click_group(plugin, layer_tree_view, group)

    text = dialogs.calls[0][2]
    assert "hidden 09" in text
    assert "hidden 10" not in text
    assert text.endswith("(2 more hidden layer(s))")


def test_layer_also_outside_group_stays_in_project(
    plugin, nested_groups, layer_tree_view, no_confirmation
) -> None:
    """A layer with another node outside the removed group stays loaded.

    QGIS removes from the project only the layers left without any node in
    the tree; the other node keeps its indicator.
    """
    project = QgsProject.instance()
    root = project.layerTreeRoot()
    root.addLayer(nested_groups["layer_b"])

    click_group(plugin, layer_tree_view, nested_groups["outer"])

    assert project.mapLayer(nested_groups["a"]) is None
    assert project.mapLayer(nested_groups["b"]) is not None
    assert len(plugin_indicators(layer_tree_view, nested_groups["b"])) == 1


def test_layer_twice_in_group_asked_once(
    plugin, layer_tree_view, dialogs, no_confirmation
) -> None:
    """A layer with two nodes in the group goes through the safeguards once."""
    group = QgsProject.instance().layerTreeRoot().addGroup("group")
    layer = new_layer("twice")
    add_layer_to_group(layer, group)
    group.addLayer(layer)
    layer_id = layer.id()
    add_feature(layer)
    dialogs.question_answer = Button.Discard

    click_group(plugin, layer_tree_view, group)

    assert dialogs.titles() == ["Stop Editing"]
    assert QgsProject.instance().mapLayer(layer_id) is None


def test_click_on_layer_with_two_nodes_removes_that_node_only(
    plugin, memory_layer, layer_tree_view, no_confirmation
) -> None:
    """The layer button removes its own row: the layer stays if shown elsewhere.

    Same as the native command, which removes the selected node and lets
    the project keep a layer that still has a node in the tree.
    """
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    root = project.layerTreeRoot()
    group = root.addGroup("group")
    group.addLayer(memory_layer)
    node = group.findLayer(memory_layer.id())

    click(plugin.indicators[memory_layer.id()], layer_tree_view.node2index(node))

    assert project.mapLayer(memory_layer.id()) is not None
    assert group.findLayer(memory_layer.id()) is None
    assert root.findLayer(memory_layer.id()) is not None


def test_group_layer_removed_with_group(
    plugin, nested_groups, layer_tree_view, no_confirmation
) -> None:
    """The group layer of a group ("Set group layer") goes away with it."""
    project = QgsProject.instance()
    outer = nested_groups["outer"]
    options = QgsGroupLayer.LayerOptions(project.transformContext())
    group_layer = outer.convertToGroupLayer(options)
    assert group_layer is not None
    project.addMapLayer(group_layer, False)
    group_layer_id = group_layer.id()

    click_group(plugin, layer_tree_view, outer)

    assert project.mapLayer(group_layer_id) is None
    assert project.mapLayer(nested_groups["a"]) is None


# ---------------------------------------------------------------------------
# Settings: which rows get a button (Settings > Options > Remove Layer
# Shortcut). Defaults: layers and groups, no excluded layer type.
# ---------------------------------------------------------------------------


def test_default_settings() -> None:
    """Without stored settings, every layer and every group get a button."""
    from remove_layer_shortcut.toolbelt.preferences import (
        BUTTONS_ON_BOTH,
        PlgOptionsManager,
    )

    settings = PlgOptionsManager.get_plg_settings()
    assert settings.buttons_on == BUTTONS_ON_BOTH
    assert settings.excluded_layer_type_names == set()
    assert settings.layers_have_button and settings.groups_have_button


def test_settings_round_trip(plugin_settings) -> None:
    """Stored settings are read back as stored, in a canonical order."""
    from remove_layer_shortcut.toolbelt.preferences import PlgOptionsManager

    plugin_settings(buttons_on="layers", excluded_layer_types="Mesh,Raster")
    settings = PlgOptionsManager.get_plg_settings()
    assert settings.buttons_on == "layers"
    assert settings.excluded_layer_types == "Raster,Mesh"
    assert settings.excluded_layer_type_names == {"Raster", "Mesh"}
    assert settings.layers_have_button and not settings.groups_have_button


def test_invalid_stored_settings_fall_back_on_defaults(plugin_settings) -> None:
    """A value written by hand or by a later version never breaks the plugin."""
    from remove_layer_shortcut.toolbelt.preferences import PlgOptionsManager

    plugin_settings(buttons_on="nowhere", excluded_layer_types="Raster,Hologram")
    settings = PlgOptionsManager.get_plg_settings()
    assert settings.buttons_on == "both"
    assert settings.excluded_layer_types == "Raster"


def test_layer_type_names(memory_layer, mesh_layer) -> None:
    """Layer types are named after the members of Qgis.LayerType (Qt5 and Qt6)."""
    from remove_layer_shortcut.toolbelt.preferences import (
        EXCLUDABLE_LAYER_TYPES,
        layer_type_name,
    )

    assert layer_type_name(memory_layer) == "Vector"
    assert layer_type_name(mesh_layer) == "Mesh"
    # Every excludable name exists in this version of QGIS (3.34 and later).
    for name in EXCLUDABLE_LAYER_TYPES:
        assert getattr(Qgis.LayerType, name, None) is not None, name


def test_buttons_on_groups_only(
    plugin_settings, plugin_class, qgis_iface, layer_tree_view, qgis_new_project
) -> None:
    """With "On groups only", layers get no button and groups keep theirs."""
    plugin_settings(buttons_on="groups")
    project = QgsProject.instance()
    layer = new_layer("layer")
    project.addMapLayer(layer)
    group = project.layerTreeRoot().addGroup("group")
    instance = plugin_class(qgis_iface)
    instance.initGui()
    try:
        assert plugin_indicators(layer_tree_view, layer.id()) == []
        assert len(group_indicators(instance, layer_tree_view, group)) == 1
        # A layer added later gets no button either.
        later = new_layer("later")
        project.addMapLayer(later)
        assert plugin_indicators(layer_tree_view, later.id()) == []
    finally:
        instance.unload()


def test_buttons_on_layers_only(
    plugin_settings, plugin_class, qgis_iface, layer_tree_view, qgis_new_project
) -> None:
    """With "On layers only", groups get no button and layers keep theirs."""
    plugin_settings(buttons_on="layers")
    project = QgsProject.instance()
    layer = new_layer("layer")
    project.addMapLayer(layer)
    group = project.layerTreeRoot().addGroup("group")
    instance = plugin_class(qgis_iface)
    instance.initGui()
    try:
        assert len(plugin_indicators(layer_tree_view, layer.id())) == 1
        assert group_indicators(instance, layer_tree_view, group) == []
        # A group created later gets no button either.
        later = project.layerTreeRoot().addGroup("later")
        assert group_indicators(instance, layer_tree_view, later) == []
    finally:
        instance.unload()


def test_excluded_layer_type_has_no_button(
    plugin_settings,
    plugin_class,
    qgis_iface,
    layer_tree_view,
    qgis_new_project,
    mesh_layer,
) -> None:
    """A layer of an excluded type gets no button; other types keep theirs."""
    plugin_settings(excluded_layer_types="Vector")
    project = QgsProject.instance()
    instance = plugin_class(qgis_iface)
    instance.initGui()
    try:
        vector = new_layer("vector")
        project.addMapLayer(vector)
        project.addMapLayer(mesh_layer)
        assert plugin_indicators(layer_tree_view, vector.id()) == []
        assert len(plugin_indicators(layer_tree_view, mesh_layer.id())) == 1
    finally:
        instance.unload()


def test_excluded_layer_still_removed_with_its_group(
    plugin_settings,
    plugin_class,
    qgis_iface,
    layer_tree_view,
    qgis_new_project,
    nested_groups,
    no_confirmation,
) -> None:
    """Excluding a type only hides its button: the group still removes it."""
    plugin_settings(excluded_layer_types="Vector")
    instance = plugin_class(qgis_iface)
    instance.initGui()
    try:
        assert plugin_indicators(layer_tree_view, nested_groups["a"]) == []
        click_group(instance, layer_tree_view, nested_groups["outer"])
        assert QgsProject.instance().mapLayer(nested_groups["a"]) is None
        assert QgsProject.instance().mapLayer(nested_groups["b"]) is None
    finally:
        instance.unload()


def test_apply_settings_updates_the_panel_at_once(
    plugin, plugin_settings, layer_tree_view, memory_layer
) -> None:
    """New settings add or remove the buttons without restarting the plugin."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    group = project.layerTreeRoot().addGroup("group")
    assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1
    assert len(group_indicators(plugin, layer_tree_view, group)) == 1

    plugin_settings(buttons_on="groups")
    plugin.apply_settings()
    assert plugin_indicators(layer_tree_view, memory_layer.id()) == []
    assert len(group_indicators(plugin, layer_tree_view, group)) == 1

    plugin_settings(buttons_on="layers")
    plugin.apply_settings()
    assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1
    assert group_indicators(plugin, layer_tree_view, group) == []

    plugin_settings(buttons_on="both", excluded_layer_types="Vector")
    plugin.apply_settings()
    assert plugin_indicators(layer_tree_view, memory_layer.id()) == []
    assert len(group_indicators(plugin, layer_tree_view, group)) == 1

    plugin_settings(excluded_layer_types="")
    plugin.apply_settings()
    # Exactly one indicator again: never attached twice.
    assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1


def test_settings_page_saves_on_apply(plugin_settings) -> None:
    """The page shows the stored settings and saves the form on OK (apply)."""
    from remove_layer_shortcut.gui.dlg_settings import (
        OPTIONS_PAGE_NAME,
        ConfigOptionsPage,
    )
    from remove_layer_shortcut.toolbelt.preferences import (
        EXCLUDABLE_LAYER_TYPES,
        PlgOptionsManager,
    )

    plugin_settings(buttons_on="layers", excluded_layer_types="Raster")
    applied: list[bool] = []
    page = ConfigOptionsPage(None, on_applied=lambda: applied.append(True))
    try:
        assert page.objectName() == OPTIONS_PAGE_NAME
        assert set(page.layer_type_boxes) == set(EXCLUDABLE_LAYER_TYPES)
        assert page.opt_buttons_layers.isChecked()
        assert page.layer_type_boxes["Raster"].isChecked()
        assert not page.layer_type_boxes["Mesh"].isChecked()

        page.opt_buttons_groups.setChecked(True)
        # The layer types do not matter without buttons on layers.
        assert not page.grp_layer_types.isEnabled()
        page.layer_type_boxes["Mesh"].setChecked(True)
        page.apply()

        settings = PlgOptionsManager.get_plg_settings()
        assert settings.buttons_on == "groups"
        assert settings.excluded_layer_type_names == {"Raster", "Mesh"}
        assert applied == [True]
    finally:
        page.deleteLater()


def test_settings_page_reset_waits_for_ok(plugin_settings) -> None:
    """ "Reset" shows the defaults; they are saved only by apply (OK)."""
    from remove_layer_shortcut.gui.dlg_settings import ConfigOptionsPage
    from remove_layer_shortcut.toolbelt.preferences import PlgOptionsManager

    plugin_settings(buttons_on="groups", excluded_layer_types="Raster")
    page = ConfigOptionsPage(None)
    try:
        page.btn_reset.click()
        assert page.opt_buttons_both.isChecked()
        assert not any(box.isChecked() for box in page.layer_type_boxes.values())
        # Not saved yet: Cancel would keep the stored settings.
        assert PlgOptionsManager.get_plg_settings().buttons_on == "groups"
        page.apply()
        assert PlgOptionsManager.get_plg_settings().buttons_on == "both"
    finally:
        page.deleteLater()


def test_options_factory_and_menu_registered_and_removed(
    plugin_class, qgis_iface, monkeypatch, qgis_new_project
) -> None:
    """The settings page and the menu entries exist while the plugin runs."""
    from remove_layer_shortcut.gui.dlg_settings import (
        ConfigOptionsPage,
        PlgOptionsFactory,
    )

    calls: list[tuple] = []
    monkeypatch.setattr(
        qgis_iface,
        "registerOptionsWidgetFactory",
        lambda factory: calls.append(("register", factory)),
        raising=False,
    )
    monkeypatch.setattr(
        qgis_iface,
        "unregisterOptionsWidgetFactory",
        lambda factory: calls.append(("unregister", factory)),
        raising=False,
    )
    monkeypatch.setattr(
        qgis_iface,
        "addPluginToMenu",
        lambda menu, action: calls.append(("add", menu, action.text())),
        raising=False,
    )
    monkeypatch.setattr(
        qgis_iface,
        "removePluginMenu",
        lambda menu, action: calls.append(("remove", menu, action.text())),
        raising=False,
    )

    instance = plugin_class(qgis_iface)
    instance.initGui()
    factory = instance.options_factory
    assert isinstance(factory, PlgOptionsFactory)
    assert factory.title() == "Remove Layer Shortcut"
    assert not factory.icon().isNull()
    page = factory.createWidget(None)
    assert isinstance(page, ConfigOptionsPage)
    page.deleteLater()
    instance.unload()

    assert calls == [
        ("register", factory),
        ("add", "Remove Layer Shortcut", "Settings"),
        ("add", "Remove Layer Shortcut", "Help"),
        ("unregister", factory),
        ("remove", "Remove Layer Shortcut", "Settings"),
        ("remove", "Remove Layer Shortcut", "Help"),
    ]
    assert instance.options_factory is None
    assert instance.menu_actions == []


@pytest.mark.parametrize(
    ("locale", "expected"),
    [
        ("en_US", "https://remove-layer-shortcut.readthedocs.io/en/latest/settings/"),
        (
            "fr_FR",
            "https://remove-layer-shortcut.readthedocs.io/en/latest/fr/settings/",
        ),
    ],
)
def test_documentation_url_follows_the_language(locale: str, expected: str) -> None:
    """The help opens the documentation in the language of QGIS."""
    from remove_layer_shortcut.gui.dlg_settings import documentation_url

    settings = QgsSettings()
    had_value = settings.contains("locale/userLocale")
    previous = settings.value("locale/userLocale")
    settings.setValue("locale/userLocale", locale)
    try:
        assert documentation_url("settings/") == expected
    finally:
        if had_value:
            settings.setValue("locale/userLocale", previous)
        else:
            settings.remove("locale/userLocale")


# ---------------------------------------------------------------------------
# Selection: a click on the button of an entry that belongs to a selection
# of several entries removes the whole selection (setting on by default).
#
# The clicks go through the real view (QTest): the press records the
# selection, the release reduces it to the clicked row, as Qt does before
# the button learns that it was clicked; then the button's clicked signal is
# emitted, as QgsLayerTreeViewItemDelegate does when the release happened
# over the button.
# ---------------------------------------------------------------------------


@pytest.fixture
def shown_view(layer_tree_view):
    """Show the layers panel, so that its rows have a position to click."""
    layer_tree_view.resize(400, 300)
    layer_tree_view.show()
    QApplication.processEvents()
    yield layer_tree_view
    layer_tree_view.selectionModel().clear()
    layer_tree_view.hide()


def select_nodes(view, nodes) -> None:
    """Select ``nodes`` in the layers panel, as a Ctrl+click on each would."""
    from qgis.PyQt.QtCore import QItemSelection, QItemSelectionModel

    selection = QItemSelection()
    for node in nodes:
        index = view.node2index(node)
        assert index.isValid()
        selection.select(index, index)
    view.selectionModel().select(
        selection,
        QItemSelectionModel.SelectionFlag.ClearAndSelect
        | QItemSelectionModel.SelectionFlag.Rows,
    )


def click_button_of(view, indicator, node) -> None:
    """Click the row of ``node``, then its button, as QGIS sequences them."""
    from qgis.PyQt.QtTest import QTest

    index = view.node2index(node)
    view.scrollTo(index)
    QApplication.processEvents()
    position = view.visualRect(index).center()
    QTest.mouseClick(
        view.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        position,
    )
    indicator.clicked.emit(view.node2index(node))


def three_layers() -> list[QgsVectorLayer]:
    """Three layers at the root of the project, "one", "two" and "three"."""
    layers = [new_layer(name) for name in ("one", "two", "three")]
    for layer in layers:
        QgsProject.instance().addMapLayer(layer)
    return layers


def layer_nodes(layers) -> list:
    """The tree nodes of ``layers``."""
    root = QgsProject.instance().layerTreeRoot()
    return [root.findLayer(layer.id()) for layer in layers]


def test_qt_reduces_the_selection_before_the_click(plugin, shown_view) -> None:
    """Why the plugin records the selection at the press (Qt 5 and Qt 6).

    A plain click on a selected row leaves only that row selected by the
    time clicked() is emitted; the tracker kept the selection of the press.
    """
    layers = three_layers()
    nodes = layer_nodes(layers)
    select_nodes(shown_view, nodes)
    assert len(shown_view.selectedNodes()) == 3

    from qgis.PyQt.QtTest import QTest

    index = shown_view.node2index(nodes[1])
    QTest.mouseClick(
        shown_view.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        shown_view.visualRect(index).center(),
    )

    assert [n.name() for n in shown_view.selectedNodes()] == ["two"]
    snapshot = plugin.selection_tracker.take()
    assert snapshot is not None
    assert sorted(n.name() for n in snapshot.nodes) == ["one", "three", "two"]
    # One click, one use.
    assert plugin.selection_tracker.take() is None


def test_real_click_on_the_button_removes_the_selection(
    plugin, shown_view, no_confirmation
) -> None:
    """End to end: a real mouse click on the button of a selected layer.

    Nothing is simulated here: QTest clicks the viewport, and the view's
    delegate emits the indicator's clicked signal when the release happens
    over the button. The buttons are drawn at the right end of the row; the
    exact position depends on the style, so the rightmost pixels of the row
    are tried from right to left until the button answers.
    """
    from qgis.PyQt.QtCore import QPoint
    from qgis.PyQt.QtTest import QTest

    layers = three_layers()
    ids = [layer.id() for layer in layers]
    nodes = layer_nodes(layers)
    indicator = plugin.indicators[ids[1]]
    clicks: list[bool] = []
    indicator.clicked.connect(lambda _index: clicks.append(True))
    rect = shown_view.visualRect(shown_view.node2index(nodes[1]))

    for x in range(rect.right(), rect.right() - 60, -2):
        select_nodes(shown_view, nodes)
        QTest.mouseClick(
            shown_view.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(x, rect.center().y()),
        )
        if clicks:
            break
        # Two clicks too close in time would make a double click.
        QTest.qWait(QApplication.doubleClickInterval() + 50)

    assert clicks, "the button of the row was not found"
    project = QgsProject.instance()
    assert all(project.mapLayer(layer_id) is None for layer_id in ids)


def test_click_in_selection_removes_the_selection(
    plugin, shown_view, no_confirmation
) -> None:
    """The button of a selected layer removes every selected layer."""
    layers = three_layers()
    ids = [layer.id() for layer in layers]
    nodes = layer_nodes(layers)
    select_nodes(shown_view, nodes)

    click_button_of(shown_view, plugin.indicators[ids[1]], nodes[1])

    project = QgsProject.instance()
    assert all(project.mapLayer(layer_id) is None for layer_id in ids)


def test_click_outside_selection_removes_its_entry_only(
    plugin, shown_view, no_confirmation
) -> None:
    """The button of a layer outside the selection leaves the selection alone."""
    layers = three_layers()
    ids = [layer.id() for layer in layers]
    nodes = layer_nodes(layers)
    select_nodes(shown_view, nodes[:2])

    click_button_of(shown_view, plugin.indicators[ids[2]], nodes[2])

    project = QgsProject.instance()
    assert project.mapLayer(ids[2]) is None
    assert project.mapLayer(ids[0]) is not None
    assert project.mapLayer(ids[1]) is not None


def test_click_on_single_selected_entry_removes_it_only(
    plugin, shown_view, no_confirmation
) -> None:
    """A selection of one entry is just the clicked entry."""
    layers = three_layers()
    ids = [layer.id() for layer in layers]
    nodes = layer_nodes(layers)
    select_nodes(shown_view, nodes[:1])

    click_button_of(shown_view, plugin.indicators[ids[0]], nodes[0])

    project = QgsProject.instance()
    assert project.mapLayer(ids[0]) is None
    assert project.mapLayer(ids[1]) is not None


def test_selection_setting_off_removes_the_clicked_entry_only(
    plugin, plugin_settings, shown_view, no_confirmation
) -> None:
    """With the setting off, the button ignores the selection."""
    plugin_settings(remove_selection=False)
    plugin.apply_settings()
    layers = three_layers()
    ids = [layer.id() for layer in layers]
    nodes = layer_nodes(layers)
    select_nodes(shown_view, nodes)

    click_button_of(shown_view, plugin.indicators[ids[1]], nodes[1])

    project = QgsProject.instance()
    assert project.mapLayer(ids[1]) is None
    assert project.mapLayer(ids[0]) is not None
    assert project.mapLayer(ids[2]) is not None


def test_selection_confirmation_counts_entries_and_cancel_restores(
    plugin, shown_view, ask_to_delete, dialogs
) -> None:
    """One confirmation for the selection; Cancel keeps it, selected again."""
    ask_to_delete(True)
    layers = three_layers()
    ids = [layer.id() for layer in layers]
    nodes = layer_nodes(layers)
    select_nodes(shown_view, nodes)

    click_button_of(shown_view, plugin.indicators[ids[0]], nodes[0])

    assert len(dialogs.calls) == 1
    text = dialogs.calls[0][2]
    assert "3" in text and "%n" not in text
    project = QgsProject.instance()
    assert all(project.mapLayer(layer_id) is not None for layer_id in ids)
    # The click had reduced the selection to one row: it is back.
    assert sorted(n.name() for n in shown_view.selectedNodes()) == [
        "one",
        "three",
        "two",
    ]


def test_selection_with_required_layer_is_kept_whole(
    plugin, shown_view, no_confirmation, dialogs
) -> None:
    """One required layer in the selection keeps every selected entry."""
    layers = three_layers()
    ids = [layer.id() for layer in layers]
    make_required(layers[2])
    nodes = layer_nodes(layers)
    select_nodes(shown_view, nodes)

    click_button_of(shown_view, plugin.indicators[ids[0]], nodes[0])

    project = QgsProject.instance()
    assert all(project.mapLayer(layer_id) is not None for layer_id in ids)
    assert len(dialogs.calls) == 1


def test_group_button_in_selection_removes_the_selection(
    plugin, shown_view, nested_groups, no_confirmation
) -> None:
    """The group button removes the selection when the group is part of it."""
    other = new_layer("other")
    other_id = other.id()
    QgsProject.instance().addMapLayer(other)
    root = QgsProject.instance().layerTreeRoot()
    outer = nested_groups["outer"]
    select_nodes(shown_view, [outer, root.findLayer(other_id)])

    click_button_of(shown_view, plugin.group_indicator, outer)

    project = QgsProject.instance()
    assert project.mapLayer(other_id) is None
    assert project.mapLayer(nested_groups["a"]) is None
    assert project.mapLayer(nested_groups["b"]) is None


def test_layer_selected_with_its_group_removes_the_group(
    plugin, shown_view, nested_groups, no_confirmation, dialogs
) -> None:
    """A group and one of its layers selected: the group goes, as in QGIS."""
    from remove_layer_shortcut.gui.selection_tracker import (
        SelectionSnapshot,
        selection_to_remove,
    )

    outer = nested_groups["outer"]
    layer_node = outer.findLayer(nested_groups["a"])
    snapshot = SelectionSnapshot(nodes=[outer, layer_node], top_nodes=[outer])
    nodes = selection_to_remove(layer_node, snapshot)
    assert nodes is not None and len(nodes) == 1 and nodes[0] is outer

    select_nodes(shown_view, [outer, layer_node])
    click_button_of(shown_view, plugin.indicators[nested_groups["a"]], layer_node)

    project = QgsProject.instance()
    assert project.mapLayer(nested_groups["a"]) is None
    assert project.mapLayer(nested_groups["b"]) is None
    assert root_children_names() == []


def root_children_names() -> list[str]:
    """Names of the entries at the root of the layers panel."""
    return [child.name() for child in QgsProject.instance().layerTreeRoot().children()]


def test_click_without_mouse_press_removes_its_entry_only(
    plugin, layer_tree_view, no_confirmation
) -> None:
    """A click that did not come through the mouse ignores the selection."""
    layers = three_layers()
    ids = [layer.id() for layer in layers]
    select_nodes(layer_tree_view, layer_nodes(layers))

    click(plugin.indicators[ids[1]])

    project = QgsProject.instance()
    assert project.mapLayer(ids[1]) is None
    assert project.mapLayer(ids[0]) is not None


def test_settings_page_saves_the_selection_setting(plugin_settings) -> None:
    """The "whole selection" check box is shown and saved by the page."""
    from remove_layer_shortcut.gui.dlg_settings import ConfigOptionsPage
    from remove_layer_shortcut.toolbelt.preferences import PlgOptionsManager

    page = ConfigOptionsPage(None)
    try:
        assert page.opt_remove_selection.isChecked()
        page.opt_remove_selection.setChecked(False)
        page.apply()
        assert PlgOptionsManager.get_plg_settings().remove_selection is False
    finally:
        page.deleteLater()


def test_unload_removes_the_selection_tracker(
    plugin_class, qgis_iface, layer_tree_view, qgis_new_project
) -> None:
    """Once the plugin is unloaded, the presses are no longer recorded."""
    instance = plugin_class(qgis_iface)
    instance.initGui()
    tracker = instance.selection_tracker
    instance.unload()
    assert instance.selection_tracker is None
    assert tracker.take() is None


# ---------------------------------------------------------------------------
# Language of QGIS (toolbelt/i18n.py) and event filter of the selection
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("locale", "expected"), [("fr_FR", "fr"), ("fr_CA", "fr"), ("en_US", "en")]
)
def test_qgis_language_reads_the_real_settings(locale: str, expected: str) -> None:
    """qgis_language() reads locale/userLocale from the real QgsSettings."""
    from remove_layer_shortcut.toolbelt.i18n import qgis_language, qgis_locale

    settings = QgsSettings()
    had_value = settings.contains("locale/userLocale")
    previous = settings.value("locale/userLocale")
    settings.setValue("locale/userLocale", locale)
    try:
        assert qgis_locale() == locale
        assert qgis_language() == expected
    finally:
        if had_value:
            settings.setValue("locale/userLocale", previous)
        else:
            settings.remove("locale/userLocale")


def test_selection_tracker_ignores_a_plain_press_event(plugin, shown_view) -> None:
    """A plain QEvent of type MouseButtonPress is ignored, without error.

    It has no button(): the isinstance(event, QMouseEvent) check of
    SelectionTracker.eventFilter() must skip it rather than raise.
    """
    from qgis.PyQt.QtCore import QEvent

    tracker = plugin.selection_tracker
    tracker.take()
    event = QEvent(QEvent.Type.MouseButtonPress)
    assert tracker.eventFilter(shown_view.viewport(), event) is False
    assert tracker.take() is None


def test_selection_tracker_records_a_left_mouse_press(plugin, shown_view) -> None:
    """A real left-button QMouseEvent records a snapshot; a right one does not."""
    from qgis.PyQt.QtCore import QEvent, QPointF
    from qgis.PyQt.QtGui import QMouseEvent

    def press(button) -> QMouseEvent:
        # (type, localPos, globalPos, button, buttons, modifiers): the same
        # constructor exists in Qt 5 and Qt 6.
        return QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(1, 1),
            QPointF(1, 1),
            button,
            button,
            Qt.KeyboardModifier.NoModifier,
        )

    tracker = plugin.selection_tracker
    tracker.take()
    viewport = shown_view.viewport()
    assert tracker.eventFilter(viewport, press(Qt.MouseButton.RightButton)) is False
    assert tracker.take() is None
    assert tracker.eventFilter(viewport, press(Qt.MouseButton.LeftButton)) is False
    assert tracker.take() is not None
