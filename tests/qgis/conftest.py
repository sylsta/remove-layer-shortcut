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

The ``mesh_layer`` and ``point_cloud_layer`` fixtures load the tiny data sets
of ``tests/fixtures/`` (see the README.md there), copied first into the
temporary folder of the test: saving the edits of these layers writes into
their file, and the committed files must never change.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsLayerTreeModel,
    QgsMeshLayer,
    QgsPointCloudLayer,
    QgsProject,
    QgsVectorLayer,
)
from qgis.gui import QgsLayerTreeView

# Folder of the test data sets (tests/fixtures/), next to this "qgis" folder.
FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"

# CRS of the test data sets (RGF93 v1 / Lambert-93). The 2DM format of the
# mesh cannot store a CRS, so the mesh fixture sets it explicitly.
FIXTURES_CRS = "EPSG:2154"


def copy_fixture(relative_path: str, destination: Path) -> Path:
    """Copy a file of tests/fixtures/ into ``destination`` and return the copy.

    :param relative_path: path of the file, relative to tests/fixtures/.
    :param destination: folder of the copy (the ``tmp_path`` of a test).
    """
    source = FIXTURES_DIR / relative_path
    assert source.is_file(), f"missing test data: {source}"
    copy = destination / source.name
    shutil.copyfile(source, copy)
    return copy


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
    from remove_layer_shortcut.remove_layer_shortcut_main import (
        RemoveLayerShortcutPlugin,
    )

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


@pytest.fixture
def mesh_layer(tmp_path) -> QgsMeshLayer:
    """A tiny editable mesh layer (2 triangles), on a copy of its 2DM file.

    The MDAL driver of the 2DM format can write the mesh back
    (QgsMeshDriverMetadata.CanWriteMeshData), which is what
    QgsMeshLayer.supportsEditing() requires: frame editing can be started
    on this layer with every supported QGIS version (3.34 and later).
    """
    path = copy_fixture("mesh/tiny_mesh.2dm", tmp_path)
    layer = QgsMeshLayer(str(path), "mesh", "mdal")
    assert layer.isValid(), f"invalid mesh layer: {path}"
    layer.setCrs(QgsCoordinateReferenceSystem(FIXTURES_CRS))
    assert layer.supportsEditing()
    return layer


@pytest.fixture
def point_cloud_layer(tmp_path) -> QgsPointCloudLayer:
    """A tiny COPC point cloud layer (9 points), on a copy of its file.

    The ``copc`` provider is the one that can edit point clouds, since QGIS
    3.42 (QgsPointCloudLayer.startEditing()). With an older QGIS the layer
    loads but cannot enter edit mode.
    """
    path = copy_fixture("point_cloud/tiny_point_cloud.copc.laz", tmp_path)
    layer = QgsPointCloudLayer(str(path), "point cloud", "copc")
    assert layer.isValid(), f"invalid point cloud layer: {path}"
    assert layer.pointCount() == 9
    return layer
