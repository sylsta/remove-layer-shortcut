Change Log
==========
* __Unreleased__:
  * Fix: the remove button now applies the same safeguards as the native
    QGIS "Remove Layer" command (QgisApp::removeLayer, QGIS 3.34 to 4.x):
    * a layer marked as required by the project is refused;
    * a layer in edit mode with unsaved changes asks to save or discard
      them, and Cancel keeps the layer and its edits (mesh and point cloud
      layers included);
    * a layer used by a running task is refused;
    * the "Remove legend entries?" confirmation is asked when QGIS is set to
      ask (qgis/askToDeleteLayers), unless Shift is held down.
  * The dialogs reuse the QGIS texts and their translations.
  * qgisMinimumVersion raised to 3.34, the oldest version tested by the CI
    (the safeguards use APIs added in QGIS 3.26).
  * Docs: English/French user documentation skeleton (MkDocs), built on
    Read the Docs and checked by a strict "docs" job in the GitLab CI.
* __1.0__ (2025-11-03):
  * First public release

