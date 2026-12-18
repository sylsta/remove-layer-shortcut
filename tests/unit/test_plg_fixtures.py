# SPDX-License-Identifier: GPL-3.0-or-later
"""Unit tests of the test data sets (tests/fixtures/).

The QGIS tests of the mesh and point cloud safeguards load tiny data sets
(see tests/fixtures/README.md). These tests check, without QGIS, that the
files are there, stay tiny and still hold what the QGIS tests expect, so
that a damaged or replaced file is reported here, with a clear message,
rather than as a puzzling failure inside QGIS.

Run from the repository root::

    python -m pytest -p no:qgis tests/unit
"""

from __future__ import annotations

import csv
import json
import struct
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_DIR / "tests" / "fixtures"
MESH_FILE = FIXTURES_DIR / "mesh" / "tiny_mesh.2dm"
POINT_CLOUD_DIR = FIXTURES_DIR / "point_cloud"
COPC_FILE = POINT_CLOUD_DIR / "tiny_point_cloud.copc.laz"
CSV_FILE = POINT_CLOUD_DIR / "tiny_point_cloud.csv"
PIPELINE_FILE = POINT_CLOUD_DIR / "tiny_point_cloud.pdal.json"

# Test data must stay "very small": no data set may grow past this size.
MAX_FIXTURE_SIZE = 16 * 1024

# Z value of the first vertex of the mesh, relied upon by the QGIS tests
# (MESH_FIRST_Z in tests/qgis/test_plg_remove_layer_shortcut.py).
MESH_FIRST_Z = 100.0


def read_2dm(path: Path) -> tuple[dict[int, tuple[float, float, float]], list]:
    """Read the vertices and triangles of a 2DM file.

    :return: ``(vertices, triangles)``: vertices by id as ``(x, y, z)``, and
        triangles as lists of 3 vertex ids. Other cards are ignored.
    """
    vertices: dict[int, tuple[float, float, float]] = {}
    triangles: list[list[int]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "ND":
            vertices[int(fields[1])] = (
                float(fields[2]),
                float(fields[3]),
                float(fields[4]),
            )
        elif fields[0] == "E3T":
            triangles.append([int(value) for value in fields[2:5]])
    return vertices, triangles


@pytest.mark.parametrize(
    "path",
    [MESH_FILE, COPC_FILE, CSV_FILE, PIPELINE_FILE, FIXTURES_DIR / "README.md"],
    ids=lambda path: path.name,
)
def test_fixture_exists_and_is_tiny(path: Path) -> None:
    """Every data set file is present and stays very small."""
    assert path.is_file(), f"missing test data: {path}"
    assert 0 < path.stat().st_size <= MAX_FIXTURE_SIZE


def test_mesh_is_a_valid_2dm_mesh() -> None:
    """The mesh has 4 vertices and 2 counter-clockwise triangles.

    QGIS expects the faces of a mesh to be given counter-clockwise; a
    triangle with a negative (or null) signed area would be clockwise (or
    flat).
    """
    lines = MESH_FILE.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "MESH2D"

    vertices, triangles = read_2dm(MESH_FILE)
    assert sorted(vertices) == [1, 2, 3, 4]
    assert len(triangles) == 2

    for triangle in triangles:
        assert all(vertex in vertices for vertex in triangle)
        (x1, y1, _), (x2, y2, _), (x3, y3, _) = (vertices[v] for v in triangle)
        signed_area = ((x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)) / 2
        assert signed_area > 0, f"triangle {triangle} is not counter-clockwise"


def test_mesh_first_vertex_z() -> None:
    """The QGIS tests edit the Z value of vertex 1, starting from 100."""
    vertices, _triangles = read_2dm(MESH_FILE)
    assert vertices[1][2] == MESH_FIRST_Z


def test_copc_file_header() -> None:
    """The point cloud is a compressed LAS 1.4 file with a COPC info VLR.

    Offsets from the LAS 1.4 specification (R15) and the COPC 1.0
    specification: the COPC info VLR must be the first VLR, right after the
    375 bytes header, so its user id ("copc") starts at byte 377.
    """
    data = COPC_FILE.read_bytes()
    assert data[0:4] == b"LASF"
    assert (data[24], data[25]) == (1, 4), "LAS version must be 1.4"
    header_size = struct.unpack_from("<H", data, 94)[0]
    assert header_size == 375
    # Point data record format 6, with bit 7 set: LAZ-compressed points.
    assert data[104] == 6 | 0x80
    assert data[header_size + 2 : header_size + 6] == b"copc"


def test_copc_file_matches_its_csv_source() -> None:
    """The COPC file holds the points of the CSV file it is built from."""
    with CSV_FILE.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    data = COPC_FILE.read_bytes()

    # LAS 1.4 64-bit "number of point records" (offset 247).
    point_count = struct.unpack_from("<Q", data, 247)[0]
    assert point_count == len(rows) == 9

    # Bounds of the header (offset 179): max X, min X, max Y, min Y, max Z,
    # min Z.
    max_x, min_x, max_y, min_y, max_z, min_z = struct.unpack_from("<6d", data, 179)
    for axis, low, high in (
        ("X", min_x, max_x),
        ("Y", min_y, max_y),
        ("Z", min_z, max_z),
    ):
        values = [float(row[axis]) for row in rows]
        assert (min(values), max(values)) == (low, high), f"{axis} bounds differ"


def test_pdal_pipeline_builds_the_copc_file_from_the_csv() -> None:
    """The PDAL pipeline reads the CSV file and writes the COPC file."""
    stages = json.loads(PIPELINE_FILE.read_text(encoding="utf-8"))
    assert [stage["type"] for stage in stages] == ["readers.text", "writers.copc"]
    assert stages[0]["filename"] == CSV_FILE.name
    assert stages[1]["filename"] == COPC_FILE.name
