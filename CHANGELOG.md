# CHANGELOG

All notable changes to this plugin are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and
this project adheres to [Semantic Versioning](https://semver.org/).

<!--
How to write this file (see also PUBLISHING.md):

* one "## X.Y.Z - YYYY-MM-DD" heading per release, newest first, followed
  by a flat list of "- " items: qgis-plugin-ci reads these sections to fill
  the "changelog" key of metadata.txt in the zip (3 latest releases) and the
  release notes. A "###" sub-heading would cut a section short, so the kind
  of change is written at the start of the item instead ("Fixed:", "Added:",
  "Changed:", "Removed:");
* pending changes go under "## Unreleased", renamed to the version when the
  release is prepared;
* the first releases had two-part versions (1.0 to 1.3):
  qgis-plugin-ci only recognises X.Y.Z headings, so they are kept for the
  history but never copied into metadata.txt.
-->

## 1.4.0 - 2026-12-19

- Fixed: removing a vector layer in edit mode raised a TypeError when the project uses the "Automatically create transaction groups where possible" transaction mode (QgsTransaction.connectionString(source) is not available in PyQGIS); the transaction group is now found from the layer's transaction. A modified layer that belongs to no transaction group (memory layer, shapefile...) is asked about instead of losing its edits: a deliberate difference with the native QGIS command, which removes such a layer without asking in this mode; documented in the safeguards page and the FAQ (EN/FR).
- Added: type checking of core/ and toolbelt/ with mypy and the qgis-stubs PyQGIS stubs (pre-commit hook in the manual stage, GitLab job lint:mypy, allowed to fail at first); see CONTRIBUTING.md.
- Changed: the language of QGIS (locale/userLocale) is read by a single function (toolbelt/i18n.py), shared by the loading of the plugin's translation and by the Help menu, so that both always agree; the tracker of the layers panel selection ignores a mouse press event that is not a QMouseEvent instead of failing on it.
- Changed: the code that leaves edit mode on mesh and point cloud layers before a removal was checked again against QGIS (qgisapp.cpp of master and 4.2, QgsMeshLayer and QgsPointCloudLayer bindings of 3.34 to master); no change of behaviour, the comments now cite those sources.
- Added: a GitLab CI job (test:translations) that compiles every .ts file again with lrelease (Qt 5) and fails when the committed .qm file is not up to date; it must pass before the mirror to GitHub.
- Added: documentation of the settings (new "Settings" page) and of the removal of the selection (usage, FAQ, home page), in English and French.
- Added: a click on the button of an entry (layer or group) that belongs to a selection of several entries of the layers panel removes the whole selection, as the native "Remove Layer/Group" command removes the selected entries: one confirmation for all the entries ("Remove 3 legend entries?"), and one required layer, one Cancel on unsaved edits or one running task keeps every entry; the selection is then selected again. The button of an entry outside the selection still removes that entry only. Can be turned off in the settings ("A click on the button of a selected entry removes the whole selection").
- Added: a settings page in Settings > Options > Remove Layer Shortcut, reached also from Plugins > Remove Layer Shortcut > Settings: buttons on layers and groups, on layers only or on groups only, and the layer types whose layers get no button (vector, raster, mesh, vector tile, point cloud, tiled scene, annotation, plugin layers). The settings apply at once when the Options dialog is closed with OK; an excluded layer is still removed with its group. Stored in the QGIS user profile (QgsSettings), as in the Oslandia QGIS plugin template (toolbelt/preferences.py, gui/dlg_settings.py and .ui). French translation of the page.
- Added: Plugins > Remove Layer Shortcut > Help opens the user documentation, in French when QGIS runs in French.
- Changed: the links of metadata.txt, shown on plugins.qgis.org and in the QGIS plugin manager, point to the user documentation on Read the Docs (homepage), to the GitHub repository (repository) and to its issue tracker (tracker), instead of the GitLab Huma-Num repository. Bugs and feature requests are now reported in the GitHub issue tracker (README, CONTRIBUTING, documentation, bug report template); the code is still developed on GitLab Huma-Num.
- Changed: the version has three numbers (1.4.0), like the release tags.
- Added: a "Remove group" button on every group of the layers panel (one indicator shared by all groups). It removes the group with all its layers and sub-groups through the safeguards of the native QGIS command (QgisApp::removeLayer with a group selected, QGIS 3.34 to 4.x): every layer of the group, each once, is checked in the order of the tree; one required layer, one Cancel on unsaved edits or one running task keeps the whole group; the confirmation counts the removed entries ("Remove 1 legend entries?" for a group), lists the hidden layers among the group's direct children, and is not asked for an empty group; the group layer of a group rendered as a group is removed with it; layers that still have another entry in the tree stay in the project. French tooltip: "Supprimer le groupe".
- Changed: the layer button removes the clicked entry only, as the native command does: a layer that has another entry in the layer tree stays in the project (it was removed from the project with all its entries).
- Changed: the "Required Layers" and "Active Tasks" warnings list every layer or task concerned in a single dialog, as in QGIS.
- Added: French translation of the plugin's own strings (resources/i18n/remove_layer_shortcut_fr.ts and .qm), loaded for every French locale of QGIS; French tags in metadata.txt.
- Fixed: the tooltip of the button was never translated: it was borrowed from a QGIS string that does not exist in the QGIS translations, and looked up before the plugin's translator was installed. It is now a string of the plugin ("Remove layer" / "Supprimer la couche"), translated when the button is created.
- Changed: the plugin is distributed under the GNU GPL version 3 or later (GPL-3.0-or-later), stated in every source file, metadata.txt, the README and the documentation; the source headers said "version 2 or later" while LICENSE held the GPL version 3, and Attribute Table Shortcut, on which the plugin is based, is GPL version 3.
- Fixed: the remove button now applies the same safeguards as the native QGIS "Remove Layer" command (QgisApp::removeLayer, QGIS 3.34 to 4.x): a layer marked as required by the project is refused; a layer in edit mode with unsaved changes asks to save or discard them, and Cancel keeps the layer and its edits (mesh and point cloud layers included); a layer used by a running task is refused; the "Remove legend entries?" confirmation is asked when QGIS is set to ask (qgis/askToDeleteLayers), unless Shift is held down.
- Changed: the dialogs reuse the QGIS texts and their translations.
- Changed: qgisMinimumVersion raised to 3.34, the oldest version tested by the CI (the safeguards use APIs added in QGIS 3.26).
- Changed: the repository follows the structure of the [Oslandia QGIS plugin template](https://gitlab.com/Oslandia/qgis/template-qgis-plugin) (package layout, tooling, CI, packaging with qgis-plugin-ci).
- Added: English/French user documentation (MkDocs) on Read the Docs: installation, usage, safeguards with the dialogs of each check, FAQ, changelog and contributing; built with "mkdocs build --strict" by Read the Docs and by a "docs" job in the GitLab CI.
- Added: unit tests, and QGIS tests run in QGIS 3.34, 3.44 (Qt5) and 4.2 (Qt6) by the GitLab CI.

## 1.3 - 2026-04-23

- Fix code according to flake8

## 1.2 - 2026-03-05

- Typo

## 1.1 - 2025-11-06

- Code cleaning and refactoring
- Add metadata in French

## 1.0 - 2025-11-03

- First public release
