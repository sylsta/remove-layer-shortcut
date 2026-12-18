# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixtures shared by the QGIS tests.

pytest-qgis (https://pypi.org/project/pytest-qgis) provides:

* ``qgis_app``: a fully initialised QgsApplication, started once per session;
* ``qgis_iface``: a stub QgisInterface. pytest-qgis also patches
  ``qgis.utils.iface`` with it before the tests are collected, so the
  module-level ``from qgis.utils import iface`` of the plugin gets the stub;
* ``qgis_new_project``: clears QgsProject.instance() before the test.

The stub iface has no layer tree view: the ``layer_tree_view`` fixture below
gives it a real QgsLayerTreeView bound to the project's layer tree, so that
the indicators the plugin adds can be inspected exactly as in QGIS.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from qgis.core import QgsLayerTreeModel, QgsProject, QgsVectorLayer
from qgis.gui import QgsLayerTreeView


@pytest.fixture(autouse=True, scope="session")
def layer_tree_view(qgis_app, qgis_iface) -> QgsLayerTreeView:
    """Give the stub iface a real layer tree view (one for the session).

    The model is parented to the view so that Qt keeps it alive as long as
    the view; the root of QgsProject.instance() never changes, clearing the
    project only removes its children.
    """
    view = QgsLayerTreeView()
    model = QgsLayerTreeModel(QgsProject.instance().layerTreeRoot(), view)
    view.setModel(model)
    # pytest-qgis' stub answers any unknown method with a MagicMock: replace
    # layerTreeView() so that it returns the real view instead.
    qgis_iface.layerTreeView = lambda: view
    return view


@pytest.fixture
def plugin_class(qgis_app):
    """Import the plugin class lazily.

    The plugin module calls QgsApplication.getThemeIcon() at import time,
    which needs the QgsApplication created by pytest-qgis: importing it at the
    top of a test module would run before the application exists.
    """
    from remove_layer_shortcut.plugin_main import RemoveLayerShortcutPlugin

    return RemoveLayerShortcutPlugin


@pytest.fixture
def plugin(plugin_class, qgis_iface, qgis_new_project) -> Iterator:
    """A plugin started like QGIS does (initGui), unloaded after the test.

    QGIS gives its interface to the plugin (classFactory(iface)): the stub
    iface of pytest-qgis plays that part here.
    """
    instance = plugin_class(qgis_iface)
    instance.initGui()
    yield instance
    instance.unload()


@pytest.fixture
def memory_layer() -> QgsVectorLayer:
    """A small in-memory point layer: no file, no network, valid everywhere."""
    layer = QgsVectorLayer("Point?crs=EPSG:4326&field=name:string", "points", "memory")
    assert layer.isValid()
    return layer
