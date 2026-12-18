"""QGIS tests of the Remove Layer Shortcut plugin.

They run in the qgis/qgis Docker images (QGIS 3 / Qt5 and QGIS 4 / Qt6), with
pytest-qgis (see conftest.py). Run from the repository root::

    QT_QPA_PLATFORM=offscreen python3 -m pytest tests/qgis

What is checked: the plugin puts one indicator on each layer of the layer tree
(present at start-up, added later, moved in the tree), removes them when a
layer goes away or the plugin is unloaded, and a click on the indicator
removes the layer from the project.

What is documented as not done yet (xfail): the click bypasses the safeguards
that QGIS applies in QgisApp::removeLayer() (src/app/qgisapp.cpp, identical in
the 3.34, 3.44 and 4.2 sources): required layers, layers in edit mode, layers
used by a running task and the "qgis/askToDeleteLayers" confirmation.
"""

from __future__ import annotations

import pytest
from qgis.core import (
    QgsFeature,
    QgsLayerTreeLayer,
    QgsMapLayer,
    QgsProject,
    QgsSettings,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QModelIndex
from qgis.PyQt.QtWidgets import QMessageBox


def plugin_indicators(view, layer_id: str) -> list:
    """Indicators of this plugin on the tree node of ``layer_id``.

    Other indicators (QGIS' own: embedded, filter, editing...) are ignored:
    only the ones created by the plugin are counted.
    """
    from remove_layer_shortcut.remove_layer_shortcut import RemoveLayerShortcutIndicator

    node = QgsProject.instance().layerTreeRoot().findLayer(layer_id)
    assert node is not None, f"no layer tree node for {layer_id}"
    return [ind for ind in view.indicators(node) if isinstance(ind, RemoveLayerShortcutIndicator)]


def click(indicator) -> None:
    """Simulate a click on an indicator.

    QgsLayerTreeView emits QgsLayerTreeViewIndicator::clicked(QModelIndex)
    when the user clicks the icon; the plugin does not use the index.
    """
    indicator.clicked.emit(QModelIndex())


# ---------------------------------------------------------------------------
# Plugin life cycle
# ---------------------------------------------------------------------------


def test_class_factory_returns_plugin(qgis_iface, plugin_class) -> None:
    """classFactory(iface), the entry point QGIS calls, builds the plugin."""
    import remove_layer_shortcut

    instance = remove_layer_shortcut.classFactory(qgis_iface)
    assert isinstance(instance, plugin_class)


def test_init_gui_and_unload_on_empty_project(plugin_class, qgis_new_project) -> None:
    """Start and stop without any layer: no error, no indicator left."""
    instance = plugin_class()
    instance.initGui()
    assert instance.indicators == {}
    instance.unload()
    assert instance.indicators == {}


def test_indicator_added_to_existing_layers(
    plugin_class, memory_layer, layer_tree_view, qgis_new_project
) -> None:
    """Layers already in the project when QGIS starts the plugin get one."""
    QgsProject.instance().addMapLayer(memory_layer)

    instance = plugin_class()
    instance.initGui()
    try:
        assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1
    finally:
        instance.unload()


def test_indicator_added_to_layer_added_later(plugin, memory_layer, layer_tree_view) -> None:
    """A layer added while the plugin runs gets exactly one indicator."""
    QgsProject.instance().addMapLayer(memory_layer)

    assert list(plugin.indicators) == [memory_layer.id()]
    assert len(plugin_indicators(layer_tree_view, memory_layer.id())) == 1


def test_indicator_has_icon_and_tooltip(plugin, memory_layer) -> None:
    """The indicator shows the QGIS "remove layer" icon and a tooltip."""
    QgsProject.instance().addMapLayer(memory_layer)

    indicator = plugin.indicators[memory_layer.id()]
    assert not indicator.icon().isNull()
    assert indicator.toolTip()


def test_indicator_follows_layer_moved_in_tree(plugin, memory_layer, layer_tree_view) -> None:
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
    plugin_class, memory_layer, layer_tree_view, qgis_new_project
) -> None:
    """After unload, no indicator remains and new layers get none."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    instance = plugin_class()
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


def test_click_removes_layer(plugin, memory_layer) -> None:
    """A click on the indicator removes the layer from the project."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    assert project.mapLayer(layer_id) is None
    assert plugin.indicators == {}


def test_click_removes_only_its_layer(plugin, memory_layer) -> None:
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


def test_click_on_indicator_of_removed_layer_does_nothing(plugin_class, qgis_new_project) -> None:
    """An indicator whose layer is gone must not raise when clicked."""
    from remove_layer_shortcut.remove_layer_shortcut import RemoveLayerShortcutIndicator

    indicator = RemoveLayerShortcutIndicator("no_such_layer_id")
    click(indicator)  # no exception expected


# ---------------------------------------------------------------------------
# Native safeguards of QGIS (known bug, not fixed yet)
# ---------------------------------------------------------------------------


@pytest.fixture
def answer_no_to_dialogs(monkeypatch):
    """Make every static QMessageBox answer "No" / "Cancel" immediately.

    The safeguards of QGIS ask or warn with modal dialogs; in a test they
    would block forever. Whatever dialog a future fix shows, it is answered
    with the refusal, so the layer must still be in the project afterwards.
    """
    buttons = QMessageBox.StandardButton
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: buttons.No)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args, **kwargs: buttons.Ok)
    monkeypatch.setattr(QMessageBox, "exec", lambda *args, **kwargs: buttons.Cancel)
    # exec_() only exists with PyQt5 (QGIS 3): do not fail when it is absent.
    monkeypatch.setattr(QMessageBox, "exec_", lambda *args, **kwargs: buttons.Cancel, raising=False)


@pytest.mark.xfail(
    strict=True,
    reason="Known bug: the indicator removes required layers. QGIS refuses "
    "(QgisApp::removeLayer, 'Required Layers' warning).",
)
def test_click_keeps_required_layer(plugin, memory_layer, answer_no_to_dialogs) -> None:
    """A layer marked as required (not Removable) stays in the project."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    # Scoped enum name: valid with PyQt5 (QGIS 3) and required by PyQt6 (QGIS 4).
    memory_layer.setFlags(memory_layer.flags() & ~QgsMapLayer.LayerFlag.Removable)
    assert not memory_layer.flags() & QgsMapLayer.LayerFlag.Removable

    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    # Compare ids: with the bug, the layer object is already deleted.
    assert project.mapLayer(layer_id) is not None


@pytest.mark.xfail(
    strict=True,
    reason="Known bug: the indicator removes the layer without the "
    "confirmation QGIS asks when qgis/askToDeleteLayers is true.",
)
def test_click_asks_confirmation(plugin, memory_layer, answer_no_to_dialogs) -> None:
    """With the QGIS confirmation enabled, answering "No" keeps the layer."""
    settings = QgsSettings()
    previous = settings.value("qgis/askToDeleteLayers", True, bool)
    settings.setValue("qgis/askToDeleteLayers", True)
    try:
        project = QgsProject.instance()
        project.addMapLayer(memory_layer)

        layer_id = memory_layer.id()

        click(plugin.indicators[layer_id])

        assert project.mapLayer(layer_id) is not None
    finally:
        settings.setValue("qgis/askToDeleteLayers", previous)


@pytest.mark.xfail(
    strict=True,
    reason="Known bug: the indicator removes a layer in edit mode and loses "
    "its unsaved changes; QGIS first asks to save or discard them.",
)
def test_click_keeps_layer_with_unsaved_edits(plugin, memory_layer, answer_no_to_dialogs) -> None:
    """A layer with pending edits stays when the user cancels."""
    project = QgsProject.instance()
    project.addMapLayer(memory_layer)
    assert memory_layer.startEditing()
    assert memory_layer.addFeature(QgsFeature(memory_layer.fields()))
    assert memory_layer.isModified()

    layer_id = memory_layer.id()

    click(plugin.indicators[layer_id])

    # Compare ids: with the bug, the layer object is already deleted.
    assert project.mapLayer(layer_id) is not None
    assert memory_layer.isModified()
