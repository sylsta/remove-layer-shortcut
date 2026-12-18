# SPDX-License-Identifier: GPL-3.0-or-later
# Marks "tests" as a package. This is required, not cosmetic: without it,
# pytest would import "tests/qgis" as a top-level package named "qgis",
# which would shadow the real PyQGIS package in the QGIS test job.
