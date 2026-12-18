# Test data

Very small data sets used by the QGIS tests (`tests/qgis/`). They are read
only: every test copies the file it needs into a temporary folder first,
since saving the edits of a layer writes into its file.

pytest does not look for tests in this folder (`norecursedirs` in
`setup.cfg`), and the pre-commit hooks leave it alone (`exclude` in
`.pre-commit-config.yaml`): the files must stay byte for byte as they are.

| File | Content | Used for |
|------|---------|----------|
| `mesh/tiny_mesh.2dm` | 4 vertices, 2 triangles (a 10 m square), with Z values, in the 2DM text format of the MDAL `mdal` provider. The format has no CRS: the tests set EPSG:2154. | Mesh layer in frame edit mode (QGIS 3.22 and later): the MDAL 2DM driver can write the mesh back, so QGIS allows editing it. |
| `point_cloud/tiny_point_cloud.copc.laz` | 9 points (3 x 3 grid, 1 m apart, EPSG:2154), LAS 1.4 point format 6, COPC (Cloud Optimized Point Cloud), 1.7 KB. | Point cloud layer of the `copc` provider, the one that can be edited (QGIS 3.42 and later). |
| `point_cloud/tiny_point_cloud.csv` | The 9 points of the COPC file, as text. | Source of the COPC file. |
| `point_cloud/tiny_point_cloud.pdal.json` | [PDAL](https://pdal.io) pipeline that builds the COPC file from the CSV file. | Rebuilding the COPC file. |

## Rebuilding the point cloud

The COPC file is a binary file: it is rebuilt from the CSV file with PDAL
(2.6 or later, for instance from conda-forge), run in this folder:

```sh
cd tests/fixtures/point_cloud
pdal pipeline tiny_point_cloud.pdal.json
```

With PDAL 2.10 the result is identical, byte for byte, to the committed file.

## Rebuilding the mesh

`tiny_mesh.2dm` is a text file written by hand: one `ND id x y z` line per
vertex and one `E3T id v1 v2 v3 material` line per triangle, the vertices of
each triangle given counter-clockwise.
